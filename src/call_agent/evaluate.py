"""Scores the extractor against known answers in data/eval/expected.json.

Usage:
    python -m call_agent.evaluate                 # all cases, 1 run each
    python -m call_agent.evaluate --runs 3        # repeat each case 3 times
    python -m call_agent.evaluate --only 04 08    # only cases whose id contains 04 or 08
"""

import argparse
import json
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import anthropic

from .extractor import ExtractionError, extract_lead
from .models import Lead, Urgency

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
EXPECTED_PATH = DATA_DIR / "eval" / "expected.json"

# Data fields should hold facts, not notes like "not specified".
COMMENTARY_FIELDS = (
    "prospect_name", "company", "phone", "email", "location",
    "product_interest", "budget", "timeline",
)
COMMENTARY_PHRASES = (
    "not stated", "not specified", "not discussed", "not mentioned",
    "not provided", "not given", "unspecified", "no specific",
)


@dataclass(frozen=True)
class Check:
    field: str
    status: str  # pass, wrong, invented, missing, commentary
    detail: str = ""

    @property
    def ok(self) -> bool:
        return self.status == "pass"


@dataclass
class CaseResult:
    case_id: str
    tests: str
    runs: int
    runs_passed: int = 0
    total_checks: int = 0
    passed_checks: int = 0
    problems: Counter = field(default_factory=Counter)


def _as_text(value) -> str | None:
    if value is None:
        return None
    if isinstance(value, Urgency):
        return value.value
    return str(value)


def _check_questions(rule, value) -> Check:
    name = "unanswered_questions"
    questions = [q.lower() for q in (value or [])]

    if rule == []:
        if questions:
            return Check(name, "invented",
                         f"expected none, got {len(questions)}")
        return Check(name, "pass")

    if isinstance(rule, dict) and "each" in rule:
        for group in rule["each"]:
            found = any(
                keyword.lower() in question
                for question in questions
                for keyword in group
            )
            if not found:
                return Check(name, "missing",
                             f"no question mentioning any of {group}")
        return Check(name, "pass")

    raise ValueError(f"Unsupported rule for {name}: {rule!r}")


def check_field(field_name: str, rule, value) -> Check:
    """Compare one field's value with its expected rule."""
    if field_name == "unanswered_questions":
        return _check_questions(rule, value)

    text = _as_text(value)

    if rule is None:
        if text is None:
            return Check(field_name, "pass")
        return Check(field_name, "invented", f"expected empty, got {text!r}")

    if isinstance(rule, str):
        if text is None:
            return Check(field_name, "missing", f"expected {rule!r}")
        if text.strip().lower() == rule.strip().lower():
            return Check(field_name, "pass")
        return Check(field_name, "wrong", f"expected {rule!r}, got {text!r}")

    if isinstance(rule, dict):
        needs_value = any(key in rule for key in ("any", "all", "one_of"))
        if text is None:
            if needs_value:
                return Check(field_name, "missing", f"expected a value ({rule})")
            return Check(field_name, "pass")

        low = text.lower()
        if "one_of" in rule and low not in [o.lower() for o in rule["one_of"]]:
            return Check(field_name, "wrong",
                         f"expected one of {rule['one_of']}, got {text!r}")
        if "any" in rule and not any(k.lower() in low for k in rule["any"]):
            return Check(field_name, "wrong",
                         f"expected one of {rule['any']} in {text!r}")
        for keyword in rule.get("all", []):
            options = [keyword] if isinstance(keyword, str) else keyword
            if not any(option.lower() in low for option in options):
                return Check(field_name, "wrong",
                             f"expected one of {options} in {text!r}")
        for keyword in rule.get("none", []):
            if keyword.lower() in low:
                return Check(field_name, "wrong",
                             f"contains forbidden {keyword!r}: {text!r}")
        return Check(field_name, "pass")

    raise ValueError(f"Unsupported rule for {field_name}: {rule!r}")


def check_commentary(lead: Lead) -> list[Check]:
    """Flag data fields that contain notes instead of facts."""
    flagged = []
    for name in COMMENTARY_FIELDS:
        text = _as_text(getattr(lead, name))
        if text and any(p in text.lower() for p in COMMENTARY_PHRASES):
            flagged.append(Check(name, "commentary", f"note instead of data: {text!r}"))
    return flagged


def evaluate_lead(lead: Lead, expect: dict) -> list[Check]:
    checks = []
    for name, rule in expect.items():
        if name not in Lead.model_fields:
            raise ValueError(f"expected.json mentions unknown field: {name}")
        checks.append(check_field(name, rule, getattr(lead, name)))
    return checks + check_commentary(lead)


def run_case(case: dict, runs: int, extract, data_dir: Path) -> CaseResult:
    result = CaseResult(case["id"], case.get("tests", ""), runs)
    transcript = (data_dir / case["file"]).read_text(encoding="utf-8")

    for _ in range(runs):
        try:
            lead = extract(transcript)
        except (ExtractionError, ValueError, anthropic.APIError) as error:
            message = " ".join(f"{type(error).__name__}: {error}".split())[:200]
            result.problems[("(whole call)", "error", message)] += 1
            continue

        checks = evaluate_lead(lead, case["expect"])
        failures = [c for c in checks if not c.ok]
        result.total_checks += len(checks)
        result.passed_checks += len(checks) - len(failures)
        for c in failures:
            result.problems[(c.field, c.status, c.detail)] += 1
        if not failures:
            result.runs_passed += 1
    return result


def run_evaluation(cases, runs=1, extract=extract_lead,
                   data_dir: Path = DATA_DIR) -> list[CaseResult]:
    return [run_case(case, runs, extract, data_dir) for case in cases]


def print_report(results: list[CaseResult]) -> None:
    print()
    for r in results:
        label = "PASS" if r.runs_passed == r.runs else "FAIL"
        print(f"{label}  {r.case_id}  ({r.runs_passed}/{r.runs} runs)  - {r.tests}")
        for (name, kind, detail), count in sorted(r.problems.items()):
            print(f"        {name}: {kind} - {detail}  [{count} of {r.runs} runs]")

    def count_kind(kind: str) -> int:
        return sum(n for r in results for (_, k, _), n in r.problems.items() if k == kind)

    passed_cases = sum(r.runs_passed == r.runs for r in results)
    total_checks = sum(r.total_checks for r in results)
    passed_checks = sum(r.passed_checks for r in results)

    print()
    print("SUMMARY")
    print("=======")
    print(f"Cases passing every run:  {passed_cases} of {len(results)}")
    print(f"Field checks passed:      {passed_checks} of {total_checks}")
    print(f"Invented values:          {count_kind('invented')}")
    print(f"Commentary in data fields: {count_kind('commentary')}")
    print(f"Failed AI calls:          {count_kind('error')}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Score the lead extractor.")
    parser.add_argument("--runs", type=int, default=1,
                        help="times to run each case (default 1)")
    parser.add_argument("--only", nargs="+", default=None,
                        help="only cases whose id contains one of these texts")
    args = parser.parse_args(argv)

    if args.runs < 1:
        print("--runs must be at least 1.")
        return 1

    data = json.loads(EXPECTED_PATH.read_text(encoding="utf-8"))
    cases = data["cases"]
    if args.only:
        cases = [c for c in cases if any(o in c["id"] for o in args.only)]
    if not cases:
        print("No cases matched.")
        return 1

    print(f"Running {len(cases)} case(s) x {args.runs} run(s) = "
          f"{len(cases) * args.runs} AI call(s)...")
    results = run_evaluation(cases, runs=args.runs)
    print_report(results)
    return 0 if all(r.runs_passed == r.runs for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
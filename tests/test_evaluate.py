import json

import pytest

from call_agent import evaluate as ev
from call_agent.extractor import ExtractionError
from call_agent.models import Lead, Urgency


def status(field_name, rule, value):
    return ev.check_field(field_name, rule, value).status


def test_null_rule():
    assert status("budget", None, None) == "pass"
    assert status("budget", None, "$5,000") == "invented"


def test_exact_match_ignores_case_and_spaces():
    assert status("prospect_name", "Dana Whitfield", " dana whitfield ") == "pass"
    assert status("prospect_name", "Dana Whitfield", "Dana") == "wrong"
    assert status("prospect_name", "Dana Whitfield", None) == "missing"


def test_any_all_none_rules():
    rule = {"any": ["january"], "none": ["this month"]}
    assert status("timeline", rule, "Starting in January") == "pass"
    assert status("timeline", rule, "this month, maybe January") == "wrong"
    assert status("timeline", rule, None) == "missing"
    assert status("budget", {"all": ["9", "11"]}, "Between $9,000 and $11,000") == "pass"
    assert status("budget", {"all": ["9", "11"]}, "About $9,000") == "wrong"
    assert status("budget", {"none": ["5,000"]}, None) == "pass"


def test_one_of_rule_with_urgency():
    rule = {"one_of": ["low", "unknown"]}
    assert status("urgency", rule, Urgency.LOW) == "pass"
    assert status("urgency", rule, Urgency.HIGH) == "wrong"


def test_unanswered_question_rules():
    rule = {"each": [["financ"], ["warrant"]]}
    both = ["Do you offer financing?", "Is the warranty for labour too?"]
    assert status("unanswered_questions", rule, both) == "pass"
    assert status("unanswered_questions", rule, both[:1]) == "missing"
    assert status("unanswered_questions", [], ["Anything?"]) == "invented"
    assert status("unanswered_questions", [], []) == "pass"


def test_commentary_in_data_field_is_flagged():
    lead = Lead(
        timeline="Sometime, not specified",
        recommended_follow_up="Details were not provided, so call back.",
    )
    flagged = ev.check_commentary(lead)
    assert [c.field for c in flagged] == ["timeline"]


def test_clean_lead_has_no_commentary_flags():
    assert ev.check_commentary(Lead(budget="$9,000-$11,000")) == []


def test_unknown_field_in_expected_data_raises():
    with pytest.raises(ValueError):
        ev.evaluate_lead(Lead(), {"favorite_color": "blue"})


def test_run_evaluation_counts_a_perfect_extractor(tmp_path):
    (tmp_path / "t.txt").write_text("AI: hi", encoding="utf-8")
    cases = [{"id": "x", "file": "t.txt", "tests": "demo",
              "expect": {"prospect_name": "Dana", "budget": None}}]
    result = ev.run_evaluation(
        cases, runs=2, extract=lambda text: Lead(prospect_name="Dana"),
        data_dir=tmp_path,
    )[0]
    assert result.runs_passed == 2
    assert result.total_checks == 4
    assert result.passed_checks == 4


def test_run_evaluation_reports_invented_values(tmp_path):
    (tmp_path / "t.txt").write_text("AI: hi", encoding="utf-8")
    cases = [{"id": "x", "file": "t.txt", "tests": "demo",
              "expect": {"budget": None}}]
    result = ev.run_evaluation(
        cases, runs=1, extract=lambda text: Lead(budget="$5,000"),
        data_dir=tmp_path,
    )[0]
    assert result.runs_passed == 0
    assert any(kind == "invented" for (_, kind, _) in result.problems)


def test_run_evaluation_survives_an_extraction_error(tmp_path):
    (tmp_path / "t.txt").write_text("AI: hi", encoding="utf-8")
    cases = [{"id": "x", "file": "t.txt", "tests": "demo",
              "expect": {"budget": None}}]

    def boom(text):
        raise ExtractionError("boom")

    result = ev.run_evaluation(cases, runs=1, extract=boom, data_dir=tmp_path)[0]
    assert result.runs_passed == 0
    assert any(kind == "error" for (_, kind, _) in result.problems)


def test_real_expected_file_is_consistent():
    data = json.loads(ev.EXPECTED_PATH.read_text(encoding="utf-8"))
    ids = [case["id"] for case in data["cases"]]
    assert len(ids) == len(set(ids))
    for case in data["cases"]:
        assert (ev.DATA_DIR / case["file"]).exists()
        for name in case["expect"]:
            assert name in Lead.model_fields


def test_inspection_assessment_is_not_flagged_as_commentary():
    # "inspection/assessment" contains the letters "n/a" but is real data
    assert ev.check_commentary(Lead(product_interest="Roof inspection/assessment")) == []

def test_all_rule_accepts_alternatives_such_as_digits_or_words():
    rule = {"all": [["9", "nine"], ["11", "eleven"]]}
    assert status("budget", rule, "Between $9,000 and $11,000") == "pass"
    assert status("budget", rule, "Between nine and eleven thousand dollars") == "pass"
    assert status("budget", rule, "About nine thousand") == "wrong"
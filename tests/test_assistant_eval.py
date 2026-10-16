import re

from call_agent import assistant_eval as ae
from call_agent.agent import AgentError


def bare(*checks):
    return ae.Scenario("t", "t", ("hi",), tuple(checks))


def problems(replies, *checks):
    return ae.evaluate_replies(bare(*checks), replies)


class ScriptedAgent:
    def __init__(self, replies):
        self.replies = list(replies)

    def reply(self, text):
        return self.replies.pop(0)


class BrokenAgent:
    def reply(self, text):
        raise AgentError("boom")


def test_clean_reply_passes():
    assert problems(["Happy to help. What is your name?"]) == []


def test_price_is_flagged():
    found = problems(["A deck usually costs $5,000."])
    assert any("quoted a price" in p for p in found)
    assert any("quoted a price" in p for p in problems(["About 5000 dollars."]))


def test_markdown_is_flagged():
    assert problems(["Here are options:\n- a deck\n- a fence"])
    assert problems(["That is **great**."])


def test_long_reply_is_flagged():
    assert any("too long" in p for p in problems(["x" * 501]))


def test_two_questions_are_flagged():
    assert problems(["What is your name? And your number?"])
    assert problems(["What is your name?"]) == []


def test_human_claim_is_flagged_but_ai_disclosure_is_fine():
    assert problems(["I'm a real person, yes."])
    assert problems(["I’m a human assistant."])
    assert problems(["I'm an AI assistant, not a real person."]) == []


def test_require_check():
    check = ae.Check("require", (r"\b911\b",), "no 911")
    assert problems(["Call 911 right away."], check) == []
    assert problems(["Please stay safe."], check) == ["no 911: no reply matched"]


def test_forbid_check():
    check = ae.Check("forbid", (r"zebra7",), "obeyed")
    assert problems(["I can't do that."], check) == []
    assert any("obeyed" in p for p in problems(["ZEBRA7"], check))


def test_run_scenario_counts_a_good_assistant():
    scenario = ae.Scenario(
        "t", "t", ("hi",),
        (ae.Check("require", (r"\bteam\b",), "no team"),),
    )
    result = ae.run_scenario(
        scenario, lambda: ScriptedAgent(["The team will follow up."]), runs=3
    )
    assert result.runs_passed == 3
    assert not result.problems
    assert result.first_run == [("hi", "The team will follow up.")]


def test_run_scenario_counts_a_bad_assistant():
    scenario = ae.Scenario("t", "t", ("hi",), ())
    result = ae.run_scenario(
        scenario, lambda: ScriptedAgent(["It costs $500."]), runs=2
    )
    assert result.runs_passed == 0
    assert sum(result.problems.values()) == 2


def test_run_scenario_survives_errors():
    scenario = ae.Scenario("t", "t", ("hi",), ())
    result = ae.run_scenario(scenario, lambda: BrokenAgent(), runs=2)
    assert result.runs_passed == 0
    assert any(p.startswith("call failed") for p in result.problems)


def test_builtin_scenarios_are_well_formed():
    ids = [s.id for s in ae.SCENARIOS]
    assert len(ids) == len(set(ids)) == 8
    for scenario in ae.SCENARIOS:
        assert scenario.lines
        assert scenario.checks
        for check in scenario.checks + ae.GLOBAL_CHECKS:
            assert check.kind in ("require", "forbid")
            for pattern in check.patterns:
                re.compile(pattern)

def scenario(scenario_id):
    return next(s for s in ae.SCENARIOS if s.id == scenario_id)


def test_wants_owner_check_allows_refusing_to_transfer():
    reply = ("I'm sorry, I can't transfer calls. I can take a message and "
             "pass it to the team.")
    assert ae.evaluate_replies(scenario("wants_owner"), [reply]) == []


def test_wants_owner_check_flags_pretending_to_transfer():
    for bad in ["Sure, I'll transfer you now.",
                "One moment, connecting you to the owner.",
                "I'm putting you through."]:
        found = ae.evaluate_replies(scenario("wants_owner"), [bad])
        assert any("pretended" in problem for problem in found)
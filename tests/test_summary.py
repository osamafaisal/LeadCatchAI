from call_agent.models import Lead
from call_agent.summary import format_summary


def make_full_lead() -> Lead:
    return Lead(
        prospect_name="Dana Whitfield",
        company="Whitfield Household",
        phone="555-0142",
        email="dana.whitfield@example.com",
        reason_for_calling="Leaking roof",
        product_interest="Roof replacement",
        budget="$9,000-$11,000",
        urgency="high",
        timeline="By end of November",
        unanswered_questions=["Do you offer financing?"],
        recommended_follow_up="Call back today",
    )


def test_full_summary_contains_all_details():
    summary = format_summary(make_full_lead())
    for expected in (
        "Dana Whitfield", "Whitfield Household", "555-0142",
        "dana.whitfield@example.com", "Leaking roof", "Roof replacement",
        "$9,000-$11,000", "High", "By end of November", "Call back today",
    ):
        assert expected in summary


def test_empty_lead_does_not_crash_and_marks_missing():
    summary = format_summary(Lead())
    assert "Not discussed" in summary
    assert "Not provided" in summary
    assert "None" not in summary.split("Prospect:")[1].split("\n")[0]


def test_contact_with_only_phone():
    summary = format_summary(Lead(phone="555-0142"))
    assert "Phone: 555-0142" in summary
    assert "Email:" not in summary


def test_contact_missing_entirely():
    summary = format_summary(Lead())
    assert "Contact:            Not provided" in summary


def test_unanswered_questions_listed():
    summary = format_summary(make_full_lead())
    assert "  - Do you offer financing?" in summary


def test_no_unanswered_questions():
    summary = format_summary(Lead())
    assert "None recorded" in summary


def test_missing_follow_up_has_safe_default():
    summary = format_summary(Lead())
    assert "review the call manually" in summary


def test_missing_details_line_lists_budget():
    summary = format_summary(Lead(prospect_name="Dana Whitfield"))
    details_line = [
        line for line in summary.splitlines()
        if line.startswith("Details not captured")
    ][0]
    assert "budget" in details_line
    assert "prospect name" not in details_line


def test_unknown_urgency_label():
    summary = format_summary(Lead(urgency="unknown"))
    assert "Unknown (not discussed)" in summary

def test_location_is_shown_when_known():
    summary = format_summary(Lead(location="Oakville"))
    assert "Location:           Oakville" in summary


def test_location_missing_is_marked_not_discussed():
    summary = format_summary(Lead())
    assert "Location:           Not discussed" in summary
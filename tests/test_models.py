import pytest
from pydantic import ValidationError

from call_agent.models import Lead, Urgency


def test_full_lead_is_accepted():
    lead = Lead(
        prospect_name="Jordan Lee",
        company="Maple Ridge Dental",
        phone="555-0142",
        email="jordan@example.com",
        location="Oakville, Ontario",
        reason_for_calling="Wants a quote for office renovation",
        product_interest="Commercial renovation",
        budget="$8,000-$9,000",
        urgency="high",
        timeline="Before end of November",
        unanswered_questions=["Do you offer financing?"],
        recommended_follow_up="Call back within 24 hours with a quote",
    )
    assert lead.urgency == Urgency.HIGH
    assert lead.missing_fields() == []


def test_empty_lead_is_valid_and_everything_is_missing():
    lead = Lead()
    assert lead.urgency == Urgency.UNKNOWN
    assert lead.unanswered_questions == []
    assert len(lead.missing_fields()) == 11

def test_location_is_optional_and_placeholders_become_none():
    assert Lead().location is None
    assert Lead(location="N/A").location is None
    assert Lead(location="  Oakville  ").location == "Oakville"


def test_missing_fields_includes_location():
    assert "location" in Lead(prospect_name="Dana").missing_fields()
    assert "location" not in Lead(location="Oakville").missing_fields()


def test_placeholder_text_becomes_none():
    lead = Lead(prospect_name="N/A", budget="  Not provided ", company="unknown")
    assert lead.prospect_name is None
    assert lead.budget is None
    assert lead.company is None


def test_whitespace_is_stripped():
    lead = Lead(prospect_name="  Jordan Lee  ")
    assert lead.prospect_name == "Jordan Lee"


def test_invalid_email_is_rejected():
    with pytest.raises(ValidationError):
        Lead(email="not-an-email")


def test_invalid_phone_is_rejected():
    with pytest.raises(ValidationError):
        Lead(phone="12")
    with pytest.raises(ValidationError):
        Lead(phone="call me")


def test_invalid_urgency_is_rejected():
    with pytest.raises(ValidationError):
        Lead(urgency="super urgent")


def test_unknown_field_is_rejected():
    with pytest.raises(ValidationError):
        Lead(favorite_color="blue")


def test_unanswered_questions_are_cleaned():
    lead = Lead(unanswered_questions=["  Do you offer financing? ", "", "   "])
    assert lead.unanswered_questions == ["Do you offer financing?"]
    assert Lead(unanswered_questions=None).unanswered_questions == []


def test_json_round_trip():
    lead = Lead(prospect_name="Jordan Lee", urgency="medium")
    rebuilt = Lead.model_validate_json(lead.model_dump_json())
    assert rebuilt == lead
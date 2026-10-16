"""Turns a validated Lead into a readable call summary.

Anything that was not discussed is shown honestly as "Not discussed",
never guessed.
"""

from .models import Lead, Urgency

NOT_DISCUSSED = "Not discussed"
NOT_PROVIDED = "Not provided"
NONE_RECORDED = "None recorded"


def _show(value: str | None, default: str = NOT_DISCUSSED) -> str:
    return value if value else default


def format_summary(lead: Lead) -> str:
    """Return a plain-text summary of one call."""
    contact_parts = []
    if lead.phone:
        contact_parts.append(f"Phone: {lead.phone}")
    if lead.email:
        contact_parts.append(f"Email: {lead.email}")
    contact = "; ".join(contact_parts) or NOT_PROVIDED

    if lead.urgency == Urgency.UNKNOWN:
        urgency = "Unknown (not discussed)"
    else:
        urgency = lead.urgency.value.capitalize()

    if lead.unanswered_questions:
        questions = "\n".join(f"  - {q}" for q in lead.unanswered_questions)
    else:
        questions = f"  {NONE_RECORDED}"

    missing = lead.missing_fields()
    if missing:
        missing_text = ", ".join(name.replace("_", " ") for name in missing)
    else:
        missing_text = "None"

    follow_up = _show(
        lead.recommended_follow_up,
        "None recorded - review the call manually",
    )

    return "\n".join([
        "CALL SUMMARY",
        "============",
        f"Prospect:           {_show(lead.prospect_name, NOT_PROVIDED)}",
        f"Company:            {_show(lead.company, NOT_PROVIDED)}",
        f"Contact:            {contact}",
        f"Location:           {_show(lead.location)}",
        f"Reason for calling: {_show(lead.reason_for_calling)}",
        f"Interested in:      {_show(lead.product_interest)}",
        f"Budget:             {_show(lead.budget)}",
        f"Urgency:            {urgency}",
        f"Timeline:           {_show(lead.timeline)}",
        "Unanswered questions:",
        questions,
        f"Recommended follow-up: {follow_up}",
        f"Details not captured: {missing_text}",
    ])


if __name__ == "__main__":
    # Quick demo with made-up data: python -m call_agent.summary
    demo_full = Lead(
        prospect_name="Dana Whitfield",
        phone="555-0142",
        email="dana.whitfield@example.com",
        reason_for_calling="Leaking roof, wants a full replacement",
        product_interest="Residential roof replacement",
        budget="$9,000-$11,000",
        urgency="high",
        timeline="By end of November, before first snow",
        unanswered_questions=["Do you offer financing?"],
        recommended_follow_up="Call back today to book an estimate",
    )
    print(format_summary(demo_full))
    print()
    print(format_summary(Lead()))
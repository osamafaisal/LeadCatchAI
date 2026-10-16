"""Defines what a valid sales lead looks like.

Every field is optional, because a caller may not share everything.
If something was not said, the value is None (or "unknown" for urgency),
never a guess.
"""

import re
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Urgency(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    UNKNOWN = "unknown"


# Text values that really mean "no information". We turn them into None.
_PLACEHOLDERS = {
    "", "n/a", "na", "none", "null", "unknown",
    "not provided", "not discussed", "not mentioned", "not stated",
}

_TEXT_FIELDS = (
    "prospect_name", "company", "phone", "email", "location",
    "reason_for_calling", "product_interest", "budget", "timeline",
    "recommended_follow_up",
)

_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class Lead(BaseModel):
    # Reject fields we did not define, so surprise data is caught.
    model_config = ConfigDict(extra="forbid")

    prospect_name: str | None = None
    company: str | None = None
    phone: str | None = None
    email: str | None = None
    location: str | None = None  # where the work would be done
    reason_for_calling: str | None = None
    product_interest: str | None = None
    budget: str | None = None  # text, because people say "8 or 9 thousand"
    urgency: Urgency = Urgency.UNKNOWN
    timeline: str | None = None
    unanswered_questions: list[str] = Field(default_factory=list)
    recommended_follow_up: str | None = None

    @field_validator(*_TEXT_FIELDS, mode="before")
    @classmethod
    def clean_text(cls, value):
        """Trim spaces and turn placeholder text like 'N/A' into None."""
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("must be text")
        cleaned = value.strip()
        if cleaned.lower() in _PLACEHOLDERS:
            return None
        return cleaned

    @field_validator("urgency", mode="before")
    @classmethod
    def clean_urgency(cls, value):
        """Missing or placeholder urgency becomes 'unknown'."""
        if value is None:
            return Urgency.UNKNOWN
        if isinstance(value, str):
            cleaned = value.strip().lower()
            if cleaned in _PLACEHOLDERS:
                return Urgency.UNKNOWN
            return cleaned
        return value

    @field_validator("unanswered_questions", mode="before")
    @classmethod
    def clean_questions(cls, value):
        """No questions -> empty list. Trim each one and drop blanks."""
        if value is None:
            return []
        if not isinstance(value, list):
            raise ValueError("must be a list of questions")
        cleaned = []
        for item in value:
            if not isinstance(item, str):
                raise ValueError("each question must be text")
            if item.strip():
                cleaned.append(item.strip())
        return cleaned

    @field_validator("email")
    @classmethod
    def check_email(cls, value):
        if value is not None and not _EMAIL_PATTERN.match(value):
            raise ValueError("does not look like an email address")
        return value

    @field_validator("phone")
    @classmethod
    def check_phone(cls, value):
        if value is not None:
            digit_count = len(re.sub(r"\D", "", value))
            if not 7 <= digit_count <= 15:
                raise ValueError("phone number must have 7 to 15 digits")
        return value

    def missing_fields(self) -> list[str]:
        """Names of the details we do not have yet."""
        missing = [
            name for name in _TEXT_FIELDS if getattr(self, name) is None
        ]
        if self.urgency == Urgency.UNKNOWN:
            missing.append("urgency")
        return missing
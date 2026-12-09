"""One study session, checked before it's saved."""

from datetime import date

from pydantic import BaseModel, Field, field_validator


class Session(BaseModel):
    subject: str
    minutes: int = Field(ge=1, le=600)
    day: date = Field(default_factory=date.today)
    note: str | None = None

    @field_validator("subject")
    @classmethod
    def tidy_subject(cls, value: str) -> str:
        value = value.strip()
        if not 1 <= len(value) <= 40:
            raise ValueError("subject must be 1 to 40 characters")
        return value

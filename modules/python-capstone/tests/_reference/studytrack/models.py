"""One study session, checked before it's saved."""

from datetime import date

from pydantic import BaseModel, Field, field_validator


class Session(BaseModel):
    subject: str = Field(min_length=1, max_length=40)
    minutes: int = Field(ge=1, le=600)
    day: date = Field(default_factory=date.today)
    note: str | None = None

    @field_validator("subject")
    @classmethod
    def tidy_subject(cls, value: str) -> str:
        value = value.strip()
        if value == "":
            raise ValueError("subject can't be only spaces")
        return value

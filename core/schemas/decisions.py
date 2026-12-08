"""The team's decisions on suggestions and the record of them (core/api/views/decisions.py)."""

from pydantic import BaseModel, Field

from core.schemas.fields import DecisionStatus, SuggestionKey, Verdict


class DecisionIn(BaseModel):
    account_id: int
    key: SuggestionKey
    status: DecisionStatus | None = None  # None clears the decision (Undo)
    # What the suggestion said, kept in the record when it is implemented or not (the suggestion itself may go)
    title: str = Field(default="", max_length=300)
    area: str = Field(default="", max_length=30)


class VerdictIn(BaseModel):
    verdict: Verdict | None = None  # None clears it
    note: str = Field(default="", max_length=500)

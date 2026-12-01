"""The team's decisions on suggestions (core/api/views/decisions.py)."""

from pydantic import BaseModel

from core.schemas.fields import DecisionStatus, SuggestionKey


class DecisionIn(BaseModel):
    account_id: int
    key: SuggestionKey
    status: DecisionStatus | None = None  # None clears the decision (Undo)

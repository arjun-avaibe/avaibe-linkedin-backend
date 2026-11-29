"""The team's decisions on suggestions (core/api/views/decisions.py)."""

from pydantic import BaseModel, Field

from core.schemas.fields import DecisionStatus


class DecisionIn(BaseModel):
    account_id: int
    key: str = Field(min_length=1, max_length=120, pattern=r"^(rule:[\w-]+|ai:\d+:\d+|trend:\d+:\d+)$")
    status: DecisionStatus | None = None  # None clears the decision (Undo)

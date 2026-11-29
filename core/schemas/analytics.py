"""Analytics (core/api/views/analytics.py)."""

from pydantic import BaseModel, Field


class SimilarQuery(BaseModel):
    key: str = Field(min_length=1, max_length=120)
    text: str = Field(default="", max_length=4000)
    topic: str | None = Field(default=None, max_length=200)

class SimilarIn(BaseModel):
    account_id: int
    queries: list[SimilarQuery] = Field(max_length=60)

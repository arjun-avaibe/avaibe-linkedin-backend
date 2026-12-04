"""A page's shared documents (core/api/views/docs.py): the LinkedIn page checklist and the competitor list."""

from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from core.schemas.fields import URL_PATTERN, CompetitorSegment


class ChecklistItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    done: bool = False
    note: str | None = Field(default=None, max_length=300)


class PageChecklist(BaseModel):
    """Ticks and notes, keyed by the item ids the page shows (the item wording lives in the app)."""

    model_config = ConfigDict(extra="forbid")
    items: dict[str, ChecklistItem] = Field(default_factory=dict, max_length=60)


class Competitor(BaseModel):
    """Public, observed facts kept apart from the company's own interpretation."""

    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,40}$")
    name: str = Field(min_length=1, max_length=120)
    segment: CompetitorSegment = "other"
    website: str | None = Field(default=None, max_length=300, pattern=URL_PATTERN)
    linkedin_url: str | None = Field(default=None, max_length=300, pattern=URL_PATTERN)
    # Observed (public)
    followers: int | None = Field(default=None, ge=0, le=100_000_000)
    posts_per_week: float | None = Field(default=None, ge=0, le=100)
    topics: str | None = Field(default=None, max_length=400)
    positioning: str | None = Field(default=None, max_length=600)
    # Interpretation (ours)
    strengths: str | None = Field(default=None, max_length=600)
    opportunity: str | None = Field(default=None, max_length=600)
    checked_on: date | None = None


class Competitors(BaseModel):
    model_config = ConfigDict(extra="forbid")
    competitors: list[Competitor] = Field(default_factory=list, max_length=40)


# The document kinds the API accepts, and the schema each is checked against
KINDS: dict[str, type[BaseModel]] = {"page_checklist": PageChecklist, "competitors": Competitors}

"""Tracked posts, their snapshots and audience (core/api/views/posts.py, and the rows of the CSV import)."""


from pydantic import BaseModel, Field, field_validator

from core.common.text import normalise_hashtags
from core.schemas.fields import Dimension, Format, LocalDateTime, OptionalLocalDateTime, optional_text


class PostIn(BaseModel):
    account_id: int
    post_url: optional_text(500) = None
    linkedin_post_id: optional_text(100) = None
    author: optional_text(200) = None
    published_at: LocalDateTime
    # None = keep what is stored (a new post: True). False = only the date is known.
    time_known: bool | None = None
    format: Format
    topic: optional_text(200) = None
    industry: optional_text(200) = None
    keywords: list[str] = []
    cta: optional_text(300) = None
    hashtags: list[str] = []
    caption: str | None = None
    notes: str | None = None

    @field_validator("hashtags")
    @classmethod
    def _hashtags(cls, v: list[str]) -> list[str]:
        return normalise_hashtags(v)

    @field_validator("keywords")
    @classmethod
    def _keywords(cls, v: list[str]) -> list[str]:
        return [k.strip() for k in v if k.strip()]


class SnapshotIn(BaseModel):
    captured_at: OptionalLocalDateTime = None  # now when omitted
    impressions: int | None = Field(default=None, ge=0)
    members_reached: int | None = Field(default=None, ge=0)
    clicks: int | None = Field(default=None, ge=0)
    reactions: int | None = Field(default=None, ge=0)
    comments: int | None = Field(default=None, ge=0)
    reposts: int | None = Field(default=None, ge=0)
    video_views: int | None = Field(default=None, ge=0)
    poll_votes: int | None = Field(default=None, ge=0)
    newsletter_views: int | None = Field(default=None, ge=0)
    newsletter_subscribers: int | None = Field(default=None, ge=0)
    followers_gained: int | None = Field(default=None, ge=0)
    notes: str | None = None

class AudienceRowIn(BaseModel):
    dimension: Dimension
    value: str = Field(min_length=1, max_length=200)
    pct: float = Field(ge=0, le=100)

    @field_validator("value")
    @classmethod
    def _strip(cls, v: str) -> str:
        return v.strip()

class PostAudienceIn(BaseModel):
    captured_at: OptionalLocalDateTime = None  # now when omitted
    rows: list[AudienceRowIn]

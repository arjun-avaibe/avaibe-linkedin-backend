"""Leads (core/api/views/leads.py). Older leads may keep a founder source; new ones can't
(core.constants.leads.FOUNDER_SOURCES, checked in core/services/leads.py)."""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from core.schemas.fields import LeadSource, LeadStage


class LeadIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    account_id: int
    received_on: date
    source: LeadSource
    post_id: int | None = None
    company: str = Field(min_length=1, max_length=200)
    industry: str | None = Field(default=None, max_length=120)
    in_target_market: bool | None = None
    role: str | None = Field(default=None, max_length=120)
    decision_maker: bool | None = None
    service: str | None = Field(default=None, max_length=120)
    stage: LeadStage = "new"
    value: Decimal | None = Field(default=None, ge=0, le=Decimal("999999999999"))
    closed_on: date | None = None
    notes: str | None = Field(default=None, max_length=2000)
    how_heard: str | None = Field(default=None, max_length=300)
    utm_source: str | None = Field(default=None, max_length=100)
    utm_medium: str | None = Field(default=None, max_length=100)
    utm_campaign: str | None = Field(default=None, max_length=100)
    replied_at: datetime | None = None
    qualified: bool | None = None  # None = use the default rule (a decision-maker in the target market)

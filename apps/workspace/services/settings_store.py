"""Editable Settings sections, kept per company: audience definitions ("segments"), performance rules
("performance"), the brand kit ("brand") and the market profile ("market": what the company saved; the
resolved profile, with presets filled in, comes from apps/workspace/services/market.py). Stored in company_settings and cached in memory for a short time.
Defaults apply until a company changes a section.

Which company: an explicit company_id, or else the company of the request being served. That is set from the
signed-in person's company, and narrowed to the account's company whenever an endpoint checks an account
(apps.accounts.auth.permissions.check_account), so analytics code can call get() without passing the company around.

The cache refreshes every CACHE_SECONDS so several server processes stay in step."""

import re
import time
from contextvars import ContextVar
from copy import deepcopy
from typing import Any, Literal
from zoneinfo import available_timezones

from pydantic import BaseModel, Field, field_validator, model_validator

from apps.accounts.services.audit import stamp
from common.constants.markets import COUNTRIES, CURRENCIES, INDUSTRIES, MAX_TARGET_CITIES, MAX_TARGET_COUNTRIES, MAX_TARGET_INDUSTRIES, MAX_TOPICS
from core.models import CompanySetting

CACHE_SECONDS = 30
DEFAULTS: dict[str, dict[str, Any]] = {
    "segments": {
        # Who counts as the target market (countries, cities, industries) is the market profile's job, not this one's
        # LinkedIn seniority levels that count as decision-makers
        "decision_seniority": ["owner", "partner", "cxo", "vp", "director"],
        # Fallback when only job titles are available
        "decision_titles": [
            "ceo",
            "founder",
            "owner",
            "principal",
            "head of school",
            "director",
            "managing director",
            "general manager",
            "cto",
            "cio",
            "chairman",
            "president",
        ],
        # LinkedIn job functions that count as technology professionals (CTOs, IT managers, engineers, consultants)
        "tech_functions": ["engineering", "information technology"],
        # LinkedIn job functions that count as potential partners (consultants, business development, agencies)
        "partner_functions": ["business development", "consulting"],
    },
    "performance": {
        "min_history": 8,  # posts needed before labelling against a baseline
        "min_slot_posts": 3,  # posts needed in a day/time cell before it can be suggested
        # Percentile cut-offs within the account's own history
        "cut_high": 0.90,
        "cut_above": 0.65,
        "cut_average": 0.35,
        "cut_below": 0.10,
        "trend_threshold": 0.10,  # change vs previous period that counts as improving/declining
    },
    "brand": {
        # What Claude needs to know about the company (edited in Settings → Claude). Empty until the company fills it in.
        "company_summary": "",
        "website": "",
        "services": [],
        "target_segments": [],
        "differentiators": [],
        "proof_points": [],
        "voice": "Professional, practical and aware of the target market. Plain English, specific examples, no hype or buzzwords.",
        "avoid": [
            "Claims that can't be verified",
            "Naming clients or results without written permission",
            "Spammy or mass outreach, engagement bait",
        ],
        "competitors": [],
        "languages": ["English"],
    },
    "market": {
        # Empty values mean "automatic": filled from the presets of the target countries (or the company's country)
        "target_countries": [],  # ISO codes, e.g. ["AE"]
        "target_industries": [],  # keys of common.constants.markets.INDUSTRIES; empty = every industry
        "target_cities": [],
        "holiday_countries": [],  # ISO codes whose public holidays the calendar also shows (where much of the audience is)
        "time_zone": "",
        "currency": "",
        "work_days": [],  # 0 = Monday ... 6 = Sunday
        "posting_start": None,  # hour, local time
        "posting_end": None,
        # The company's post topics, used to tag imported posts from their captions (apps/content/services/topics.py):
        # {"name", "keywords": [regular expressions], "industry", "rule": "" | "opening" | "fallback", "covers": [names]}
        "topics": [],
    },
}


# ------------------------------------------------------------------ validation


def _clean(items: list[str]) -> list[str]:
    out: list[str] = []
    for s in items:
        s = s.strip().lower()
        if s and s not in out:
            out.append(s)
    return out


class SegmentsIn(BaseModel):
    decision_seniority: list[str] = Field(max_length=100)
    decision_titles: list[str] = Field(max_length=100)
    tech_functions: list[str] = Field(default_factory=lambda: ["engineering", "information technology"], max_length=100)
    partner_functions: list[str] = Field(default_factory=lambda: ["business development", "consulting"], max_length=100)

    @field_validator("*")
    @classmethod
    def _items(cls, v: list[str]) -> list[str]:
        if any(len(s) > 100 for s in v):
            raise ValueError("Each entry must be 100 characters or fewer")
        return _clean(v)

    @model_validator(mode="after")
    def _non_empty(self):
        if not self.decision_seniority and not self.decision_titles:
            raise ValueError("Add at least one decision-maker seniority or job-title keyword")
        return self


class PerformanceIn(BaseModel):
    min_history: int = Field(ge=3, le=200)
    min_slot_posts: int = Field(ge=1, le=50)
    cut_high: float = Field(gt=0, lt=1)
    cut_above: float = Field(gt=0, lt=1)
    cut_average: float = Field(gt=0, lt=1)
    cut_below: float = Field(gt=0, lt=1)
    trend_threshold: float = Field(gt=0, le=1)

    @model_validator(mode="after")
    def _descending(self):
        if not (self.cut_high > self.cut_above > self.cut_average > self.cut_below):
            raise ValueError("Thresholds must decrease: High performer > Above average > Average > Below average")
        return self


def _clean_lines(items: list[str], max_len: int = 400) -> list[str]:
    out: list[str] = []
    for s in items:
        s = s.strip()
        if s and s not in out:
            if len(s) > max_len:
                raise ValueError(f"each entry must be {max_len} characters or fewer")
            out.append(s)
    return out


class BrandIn(BaseModel):
    company_summary: str = Field(default="", max_length=1500)
    website: str = Field(default="", max_length=300)
    services: list[str] = Field(default_factory=list, max_length=40)
    target_segments: list[str] = Field(default_factory=list, max_length=20)
    differentiators: list[str] = Field(default_factory=list, max_length=20)
    proof_points: list[str] = Field(default_factory=list, max_length=30)
    voice: str = Field(default="", max_length=1000)
    avoid: list[str] = Field(default_factory=list, max_length=30)
    competitors: list[str] = Field(default_factory=list, max_length=30)
    languages: list[str] = Field(default_factory=list, max_length=5)

    @field_validator("services", "target_segments", "differentiators", "proof_points", "avoid", "competitors", "languages")
    @classmethod
    def _lines(cls, v: list[str]) -> list[str]:
        return _clean_lines(v)

    @field_validator("company_summary", "website", "voice")
    @classmethod
    def _strip(cls, v: str) -> str:
        return v.strip()


class TopicIn(BaseModel):
    """keywords: regular expressions matched in the lower-case caption. rule: "opening" wins whenever its keywords
    appear in the opening lines; "fallback" is used only when no other topic matches. covers: other topics' names;
    a caption matching three or more of them is an overview, tagged with this topic."""

    name: str = Field(min_length=1, max_length=80)
    keywords: list[str] = Field(min_length=1, max_length=40)
    industry: str = Field(default="", max_length=80)
    rule: Literal["", "opening", "fallback"] = ""
    covers: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("name", "industry")
    @classmethod
    def _strip(cls, v: str) -> str:
        return " ".join(v.split())

    @field_validator("keywords")
    @classmethod
    def _patterns(cls, v: list[str]) -> list[str]:
        out = _clean_lines(v, max_len=200)
        if not out:
            raise ValueError("Give each topic at least one keyword")
        for k in out:
            try:
                re.compile(k)
            except re.error as e:
                raise ValueError(f"Keyword “{k}” is not valid: {e}") from e
        return out


class MarketIn(BaseModel):
    target_countries: list[str] = Field(default_factory=list, max_length=MAX_TARGET_COUNTRIES)
    target_industries: list[str] = Field(default_factory=list, max_length=MAX_TARGET_INDUSTRIES)
    target_cities: list[str] = Field(default_factory=list, max_length=MAX_TARGET_CITIES)
    holiday_countries: list[str] = Field(default_factory=list, max_length=MAX_TARGET_COUNTRIES)
    time_zone: str = Field(default="", max_length=60)
    currency: str = Field(default="", max_length=3)
    work_days: list[int] = Field(default_factory=list, max_length=7)
    posting_start: int | None = Field(default=None, ge=0, le=23)
    posting_end: int | None = Field(default=None, ge=1, le=24)
    topics: list[TopicIn] = Field(default_factory=list, max_length=MAX_TOPICS)

    @field_validator("topics")
    @classmethod
    def _unique_topics(cls, v: list["TopicIn"]) -> list["TopicIn"]:
        names = [t.name.lower() for t in v]
        if len(set(names)) != len(names):
            raise ValueError("Each topic needs a different name")
        return v

    @field_validator("target_countries", "holiday_countries")
    @classmethod
    def _countries(cls, v: list[str]) -> list[str]:
        v = list(dict.fromkeys(s.strip().upper() for s in v if s.strip()))
        bad = [c for c in v if c not in COUNTRIES]
        if bad:
            raise ValueError(f"Unknown country: {', '.join(bad)}")
        return v

    @field_validator("target_industries")
    @classmethod
    def _industries(cls, v: list[str]) -> list[str]:
        v = list(dict.fromkeys(s.strip() for s in v if s.strip()))
        bad = [i for i in v if i not in INDUSTRIES]
        if bad:
            raise ValueError(f"Unknown industry: {', '.join(bad)}")
        return v

    @field_validator("target_cities")
    @classmethod
    def _cities(cls, v: list[str]) -> list[str]:
        if any(len(s) > 100 for s in v):
            raise ValueError("Each city must be 100 characters or fewer")
        return _clean(v)

    @field_validator("time_zone")
    @classmethod
    def _zone(cls, v: str) -> str:
        v = v.strip()
        if v and v not in available_timezones():
            raise ValueError(f"Unknown time zone: {v}")
        return v

    @field_validator("currency")
    @classmethod
    def _currency(cls, v: str) -> str:
        v = v.strip().upper()
        if v and v not in CURRENCIES:
            raise ValueError(f"Unknown currency: {v}")
        return v

    @field_validator("work_days")
    @classmethod
    def _days(cls, v: list[int]) -> list[int]:
        if any(d < 0 or d > 6 for d in v):
            raise ValueError("Work days run from 0 (Monday) to 6 (Sunday)")
        return sorted(set(v))

    @model_validator(mode="after")
    def _hours(self):
        if (self.posting_start is None) != (self.posting_end is None):
            raise ValueError("Set both the first and the last posting hour, or neither")
        if self.posting_start is not None and self.posting_end <= self.posting_start:
            raise ValueError("The last posting hour must be after the first")
        return self


VALIDATORS = {"segments": SegmentsIn, "performance": PerformanceIn, "brand": BrandIn, "market": MarketIn}


# ------------------------------------------------------------------ which company

_company: ContextVar[int | None] = ContextVar("settings_company", default=None)


def use_company(company_id: int | None) -> None:
    """Set the company for the rest of this request (reset at the start of each request by the middleware)."""
    _company.set(company_id)


def resolve_company(company_id: int | None) -> int | None:
    """Explicit id, else the request's company. None means the defaults (never another company's settings)."""
    return company_id if company_id is not None else _company.get()


# ------------------------------------------------------------------ reading and writing

_cache: dict[int | None, tuple[float, dict[str, dict[str, Any]]]] = {}


def _load(company_id: int | None, force: bool = False) -> dict[str, dict[str, Any]]:
    hit = _cache.get(company_id)
    if hit and not force and time.monotonic() - hit[0] < CACHE_SECONDS:
        return hit[1]
    fresh = deepcopy(DEFAULTS)
    if company_id is not None:
        try:
            for row in CompanySetting.objects.filter(company_id=company_id):
                if row.section in fresh:
                    fresh[row.section].update({k: v for k, v in (row.value or {}).items() if k in fresh[row.section]})
        except Exception:  # table missing (before migrate) or DB unavailable: fall back to defaults
            pass
    _cache[company_id] = (time.monotonic(), fresh)
    return fresh


def get(section: str, company_id: int | None = None) -> dict[str, Any]:
    return _load(resolve_company(company_id))[section]


def all_settings(company_id: int | None = None) -> dict[str, Any]:
    return {k: deepcopy(v) for k, v in _load(resolve_company(company_id)).items()}


def save(section: str, value: dict[str, Any], company_id: int, actor_id: int | None = None) -> dict[str, Any]:
    """Validate, persist and cache one section for one company. Raises pydantic.ValidationError on bad input."""
    clean = VALIDATORS[section](**value).model_dump()
    row = CompanySetting.objects.filter(company_id=company_id, section=section).first()
    created = row is None
    if created:
        row = CompanySetting(company_id=company_id, section=section)
    row.value = clean
    stamp(row, actor_id, created=created)
    row.save()
    return _load(company_id, force=True)[section]


def reset(section: str, company_id: int) -> dict[str, Any]:
    CompanySetting.objects.filter(company_id=company_id, section=section).delete()
    return _load(company_id, force=True)[section]


def invalidate() -> None:
    """Force a reload on next access (used by tests and imports)."""
    _cache.clear()

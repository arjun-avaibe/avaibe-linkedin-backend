"""Field types shared by the request bodies, so each rule is written once. The allowed values come from
core/constants; the cleaning rules (email, phone, LinkedIn link, names) are here."""

import re
from datetime import datetime
from typing import Annotated, Literal

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from pydantic import AfterValidator, Field

from common.constants.accounts import COMPETITOR_SEGMENTS, SHOWN_KINDS
from common.constants.ai import ANALYSE_PARTS
from common.constants.leads import LEAD_SOURCES, LEAD_STAGES
from common.constants.people import GENDERS, NAME_MAX_LENGTH, PASSWORD_MAX_LENGTH
from common.constants.posts import AUDIENCE_DIMENSIONS, CHECKPOINT_HOURS, FORMATS, GOALS
from common.constants.publishing import CAROUSEL_THEMES, PLANNED_FORMATS, POLL_DURATIONS
from common.constants.suggestions import DECISION_STATUSES, VERDICTS
from common.timeutil import from_local

# ---- allowed values (Literal[...] of a constant list: the API accepts exactly the values in core/constants)
Format = Literal[tuple(FORMATS)]  # type: ignore[valid-type]
Goal = Literal[tuple(GOALS)]  # type: ignore[valid-type]
Checkpoint = Literal[tuple(CHECKPOINT_HOURS)]  # type: ignore[valid-type]
Dimension = Literal[tuple(AUDIENCE_DIMENSIONS)]  # type: ignore[valid-type]
PlannedFormat = Literal[tuple(PLANNED_FORMATS)]  # type: ignore[valid-type]
CarouselTheme = Literal[tuple(CAROUSEL_THEMES)]  # type: ignore[valid-type]
PollDuration = Literal[tuple(POLL_DURATIONS)]  # type: ignore[valid-type]
LeadSource = Literal[tuple(LEAD_SOURCES)]  # type: ignore[valid-type]
LeadStage = Literal[tuple(LEAD_STAGES)]  # type: ignore[valid-type]
CompetitorSegment = Literal[tuple(COMPETITOR_SEGMENTS)]  # type: ignore[valid-type]
AnalysePart = Literal[tuple(ANALYSE_PARTS)]  # type: ignore[valid-type]
Gender = Literal[tuple(GENDERS)]  # type: ignore[valid-type]
AccountKind = Literal[SHOWN_KINDS]  # type: ignore[valid-type]  # only company pages can be added
DecisionStatus = Literal[tuple(DECISION_STATUSES)]  # type: ignore[valid-type]
Verdict = Literal[tuple(VERDICTS)]  # type: ignore[valid-type]

URL_PATTERN = r"^https?://\S+$"


# ---- cleaning rules
def clean_email(v: str) -> str:
    """A properly formed address (Django's standard check: one @, a real domain with a dot, no empty parts), lowercased.
    Whether the domain can receive mail is checked before sending (apps/accounts/services/addresses.py)."""
    v = v.strip().lower()
    try:
        validate_email(v)
    except DjangoValidationError:
        raise ValueError("Enter a valid email address") from None
    return v


def clean_phone(v: str) -> str:
    """International format: + then country code and number (8 to 15 digits). "00" is read as "+"; spaces, dashes,
    dots and brackets are ignored."""
    v = re.sub(r"[\s\-().]", "", v or "")
    if v.startswith("00"):
        v = "+" + v[2:]
    if not re.fullmatch(r"\+[1-9]\d{7,14}", v):
        raise ValueError("Enter your mobile number with the country code, for example +971 50 123 4567")
    return v


def clean_linkedin_company_url(v: str | None) -> str | None:
    """A LinkedIn company page, as https://www.linkedin.com/company/<name>/. Accepts the bare name, or the link with
    or without https:// and www. A personal profile (/in/...) or another site is refused."""
    v = (v or "").strip()
    if not v:
        return None
    m = re.match(r"^(?:https?://)?(?:[a-z]{2,3}\.)?linkedin\.com/company/([A-Za-z0-9\-_%.]+)/?(?:[?#].*)?$", v, re.I)
    name = m.group(1) if m else (v if re.fullmatch(r"[A-Za-z0-9\-_%.]+", v) else None)
    if not name:
        raise ValueError("Enter your company’s LinkedIn page, for example linkedin.com/company/your-company")
    return f"https://www.linkedin.com/company/{name}/"


def required_linkedin_company_url(v: str) -> str:
    """As clean_linkedin_company_url, but the link must be given: every tracked page has one."""
    url = clean_linkedin_company_url(v)
    if url is None:
        raise ValueError("Enter the page’s LinkedIn link, for example linkedin.com/company/your-company")
    return url


# A LinkedIn company page link that must be given (a missing one gets the same message as an empty one)
LinkedInCompanyUrl = Annotated[str, Field(default="", max_length=300, validate_default=True), AfterValidator(required_linkedin_company_url)]


def one_line(v: str) -> str:
    """Spaces collapsed, ends trimmed: "  Sara   Khan " -> "Sara Khan"."""
    return " ".join(v.split())


# A name: letters (any alphabet), with spaces, hyphens, apostrophes and dots between them: "Anne-Marie", "O'Brien",
# "J. R.", "محمد". No digits or other symbols.
NAME_PATTERN = re.compile(r"[^\W\d_](?:[^\W\d_]|[ .'’-])*")


def _required_name(v: str) -> str:
    v = one_line(v)
    if not v:
        raise ValueError("This field is required")
    if not NAME_PATTERN.fullmatch(v):
        raise ValueError("Use letters only")
    return v


def _blank_to_none(v: str | None) -> str | None:
    return (v.strip() or None) if v is not None else None


def _local_time(v: datetime | None) -> datetime | None:
    return from_local(v) if v else None


# ---- field types
Email = Annotated[str, Field(min_length=3, max_length=320), AfterValidator(clean_email)]
Password = Annotated[str, Field(min_length=1, max_length=PASSWORD_MAX_LENGTH)]
PersonName = Annotated[str, Field(min_length=1, max_length=NAME_MAX_LENGTH), AfterValidator(_required_name)]
LinkToken = Annotated[str, Field(min_length=10, max_length=200)]  # the token in a single-use emailed link
# A suggestion or idea: "rule:<id>" (data-driven; page set-up and lead rules use ids like "page:tagline",
# "lead:start"), "ai:<run>:<index>" (Claude idea), "trend:<run>:<index>" (brand trend)
SuggestionKey = Annotated[str, Field(min_length=1, max_length=120, pattern=r"^(rule:[\w:.-]+|ai:\d+:\d+|trend:\d+:\d+)$")]
# A time without a time-zone offset is read as local time (the company's time zone)
LocalDateTime = Annotated[datetime, AfterValidator(from_local)]
OptionalLocalDateTime = Annotated[datetime | None, AfterValidator(_local_time)]


def optional_text(max_length: int):
    """An optional text field: blank becomes None."""
    return Annotated[str | None, Field(default=None, max_length=max_length), AfterValidator(_blank_to_none)]

"""Your company (core/api/views/companies.py): adding it (sign-up page 2, or "Add company" in the app) and changing it."""

from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from core.constants.markets import MAX_TARGET_COUNTRIES, MAX_TARGET_INDUSTRIES
from core.schemas.fields import URL_PATTERN, clean_linkedin_company_url, one_line

CompanyName = Annotated[str, Field(min_length=2, max_length=200), AfterValidator(one_line)]


class CompanyIn(BaseModel):
    """linkedin_url: its LinkedIn company page, which becomes the company's first tracked page.
    target_countries / target_industries: optional start of the market profile (Settings -> Market), checked there."""

    model_config = ConfigDict(extra="forbid")
    name: CompanyName
    linkedin_url: Annotated[str | None, Field(default=None, max_length=300), AfterValidator(clean_linkedin_company_url)]
    website: str | None = Field(default=None, max_length=300, pattern=URL_PATTERN)
    country: str = Field(default="AE", pattern=r"^[A-Z]{2}$")
    industry: str | None = Field(default=None, max_length=120)
    target_countries: list[str] = Field(default_factory=list, max_length=MAX_TARGET_COUNTRIES)
    target_industries: list[str] = Field(default_factory=list, max_length=MAX_TARGET_INDUSTRIES)


class CompanyUpdateIn(BaseModel):
    """Changing the company's details (super admin). Only the fields sent change. default_account_id: the LinkedIn
    page the app opens on for everyone in the company."""

    model_config = ConfigDict(extra="forbid")
    name: CompanyName | None = None
    website: str | None = Field(default=None, max_length=300, pattern=URL_PATTERN)
    country: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    industry: str | None = Field(default=None, max_length=120)
    default_account_id: int | None = None

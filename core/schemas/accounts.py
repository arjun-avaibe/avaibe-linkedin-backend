"""LinkedIn pages (core/api/views/accounts.py)."""

from pydantic import BaseModel, Field

from core.schemas.fields import AccountKind, LinkedInCompanyUrl


class AccountIn(BaseModel):
    """Adding a LinkedIn page. Only company pages can be added (core.constants.accounts.SHOWN_KINDS), each with its
    LinkedIn link."""

    name: str = Field(min_length=1, max_length=200)
    kind: AccountKind = "company"
    linkedin_url: LinkedInCompanyUrl
    is_test: bool = False


class AccountEditIn(BaseModel):
    """Changing a page: its name and LinkedIn link (both required)."""

    name: str = Field(min_length=1, max_length=200)
    linkedin_url: LinkedInCompanyUrl

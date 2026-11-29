"""LinkedIn pages (core/api/views/accounts.py)."""

from pydantic import BaseModel, Field

from core.schemas.fields import AccountKind


class AccountIn(BaseModel):
    """Adding a LinkedIn page. Only company pages can be added (core.constants.accounts.SHOWN_KINDS)."""

    name: str = Field(min_length=1, max_length=200)
    kind: AccountKind = "company"
    linkedin_url: str | None = Field(default=None, max_length=500)
    is_test: bool = False

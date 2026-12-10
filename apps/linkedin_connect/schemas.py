"""Connecting a page to LinkedIn (apps/linkedin_connect/views.py)."""

from pydantic import BaseModel, ConfigDict, Field


class ChoosePageIn(BaseModel):
    """Which of the LinkedIn member's pages is this account's."""

    model_config = ConfigDict(extra="forbid")
    urn: str = Field(pattern=r"^urn:li:organization:\d+$")


class SyncIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    # True when the app opens: sync only if the last attempt is older than SYNC_EVERY
    only_if_due: bool = False

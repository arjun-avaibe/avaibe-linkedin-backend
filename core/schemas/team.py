"""Request bodies for the Team page. Inviting someone uses core.schemas.auth.InviteIn."""

from pydantic import BaseModel


class DefaultAccountIn(BaseModel):
    default_account_id: int

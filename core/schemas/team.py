"""The company's team (core/api/views/team.py)."""

from pydantic import BaseModel, ConfigDict

from core.schemas.fields import Email


class InviteIn(BaseModel):
    """Inviting an admin. Everyone invited joins as an admin; the super admin role is only ever handed over."""

    model_config = ConfigDict(extra="forbid")
    email: Email

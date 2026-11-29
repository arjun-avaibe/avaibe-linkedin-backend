"""Signing in and managing your password and account (core/api/views/auth.py)."""

from pydantic import BaseModel, ConfigDict, Field, field_validator

from core.constants.people import PASSWORD_MAX_LENGTH
from core.schemas.fields import Email, LinkToken, Password


class LoginIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=320)
    password: Password

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return v.strip().lower()  # not cleaned strictly: a mistyped address gets the usual "don't match" reply


class PasswordChangeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current: str = Field(default="", max_length=PASSWORD_MAX_LENGTH)  # empty when the account has no password yet (Microsoft only)
    new: Password


class PasswordResetRequestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: Email


class PasswordResetIn(BaseModel):
    """Choosing a new password from a reset link."""

    model_config = ConfigDict(extra="forbid")
    token: LinkToken
    password: Password


class DeleteAccountIn(BaseModel):
    """Deleting your own account: the current password (Microsoft-only accounts: the email), and for the company's
    super admin the company's name too."""

    model_config = ConfigDict(extra="forbid")
    password: str = Field(min_length=1, max_length=320)  # a password, or the email for Microsoft-only accounts
    company_name: str = Field(default="", max_length=200)

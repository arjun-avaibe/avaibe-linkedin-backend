"""Request bodies for sign-in, sign-up, passwords, invitations and companies."""


import re
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from core.models.choices import MIN_SIGNUP_AGE


def _clean_email(v: str) -> str:
    v = v.strip().lower()
    if "@" not in v or v.startswith("@") or v.endswith("@") or " " in v:
        raise ValueError("Enter a valid email address")
    return v


class LoginIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=256)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return v.strip().lower()


class PersonalDetails(BaseModel):
    """The personal details asked on sign-up (also when joining by invitation)."""

    model_config = ConfigDict(extra="forbid")
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    date_of_birth: date
    gender: Literal["female", "male", "custom"]
    gender_custom: str = Field(default="", max_length=50)
    phone: str = Field(min_length=4, max_length=30)

    @field_validator("first_name", "last_name")
    @classmethod
    def _text(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("This field is required")
        return v

    @field_validator("gender_custom")
    @classmethod
    def _custom(cls, v: str) -> str:
        return " ".join(v.split())

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: str) -> str:
        return clean_phone(v)

    @field_validator("date_of_birth")
    @classmethod
    def _dob(cls, v: date) -> date:
        today = date.today()
        if v > today or v.year < 1900:
            raise ValueError("Enter a valid date of birth")
        age = today.year - v.year - ((today.month, today.day) < (v.month, v.day))
        if age < MIN_SIGNUP_AGE:
            raise ValueError(f"You must be at least {MIN_SIGNUP_AGE} years old to create an account")
        return v

    def details(self) -> dict:
        """The fields as stored on users / auth_signup_requests."""
        return {
            "first_name": self.first_name,
            "last_name": self.last_name,
            "date_of_birth": self.date_of_birth,
            "gender": self.gender,
            "gender_custom": self.gender_custom if self.gender == "custom" else "",
            "phone": self.phone,
        }


def clean_phone(v: str) -> str:
    """International format: + then country code and number (8 to 15 digits). "00" is read as "+"; spaces, dashes,
    dots and brackets are ignored."""
    v = re.sub(r"[\s\-().]", "", v or "")
    if v.startswith("00"):
        v = "+" + v[2:]
    if not re.fullmatch(r"\+[1-9]\d{7,14}", v):
        raise ValueError("Enter your mobile number with the country code, for example +971 50 123 4567")
    return v


class SignupIn(PersonalDetails):
    """Accepting an invitation: the link's token, your details and a password (the email comes from the invitation)."""

    token: str = Field(min_length=10, max_length=200)
    password: str = Field(min_length=1, max_length=256)


class RegisterIn(PersonalDetails):
    """Self-service sign-up, page 1: your details, email and password. The company comes afterwards."""

    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=256)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return _clean_email(v)


class TokenIn(BaseModel):
    """A single-use link's token (email confirmation)."""

    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=10, max_length=200)


class PasswordResetRequestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=320)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return _clean_email(v)


class PasswordResetIn(BaseModel):
    """Choosing a new password from a reset link."""

    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=10, max_length=200)
    password: str = Field(min_length=1, max_length=256)


class DeleteAccountIn(BaseModel):
    """Deleting your own account: the current password (Microsoft-only accounts: the email), and for the company's
    super admin the company's name too."""

    model_config = ConfigDict(extra="forbid")
    password: str = Field(min_length=1, max_length=256)
    company_name: str = Field(default="", max_length=200)


class PasswordChangeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current: str = Field(default="", max_length=256)  # empty when the account has no password yet (Microsoft only)
    new: str = Field(min_length=1, max_length=256)


class InviteIn(BaseModel):
    """Inviting an admin. Everyone invited joins as an admin; the super admin role is only ever handed over."""

    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=320)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return _clean_email(v)


def clean_linkedin_company_url(v: str | None) -> str | None:
    """A LinkedIn company page, as https://www.linkedin.com/company/<name>/. Accepts the bare name, or the link with
    or without https:// and www. A personal profile (/in/...) or another site is refused."""
    v = (v or "").strip()
    if not v:
        return None
    m = re.match(r"^(?:https?://)?(?:[a-z]{2,3}\.)?linkedin\.com/company/([A-Za-z0-9\-_%.]+)/?(?:[?#].*)?$", v, re.I)
    name = m.group(1) if m else (v if re.fullmatch(r"[A-Za-z0-9\-_%.]+", v) else None)
    if not name:
        raise ValueError("Enter your company’s LinkedIn page, for example linkedin.com/company/avaibe")
    return f"https://www.linkedin.com/company/{name}/"


class CompanyIn(BaseModel):
    """Adding your company (sign-up page 2, or "Add company" in the app). linkedin_url: its LinkedIn company page,
    which becomes the company's first tracked page."""

    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=2, max_length=200)
    linkedin_url: str | None = Field(default=None, max_length=300)
    website: str | None = Field(default=None, max_length=300, pattern=r"^https?://\S+$")
    country: str = Field(default="AE", pattern=r"^[A-Z]{2}$")
    industry: str | None = Field(default=None, max_length=120)

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        return " ".join(v.split())

    @field_validator("linkedin_url")
    @classmethod
    def _linkedin(cls, v: str | None) -> str | None:
        return clean_linkedin_company_url(v)


class CompanyUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(default=None, min_length=2, max_length=200)
    website: str | None = Field(default=None, max_length=300, pattern=r"^https?://\S+$")
    country: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    industry: str | None = Field(default=None, max_length=120)

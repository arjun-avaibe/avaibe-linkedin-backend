"""Creating an account: "Create an account" (page 1, then the emailed confirmation) and joining by invitation
(apps/accounts/views.py). Page 2, the company, is a separate request: apps/workspace/schemas/companies.py."""

from datetime import date

from pydantic import BaseModel, ConfigDict, Field, field_validator

from common.constants.people import MIN_SIGNUP_AGE
from common.fields import Email, Gender, LinkToken, Password, PersonName, clean_phone, one_line


class PersonalDetails(BaseModel):
    """The personal details asked on sign-up (also when joining by invitation)."""

    model_config = ConfigDict(extra="forbid")
    first_name: PersonName
    last_name: PersonName
    date_of_birth: date
    gender: Gender
    gender_custom: str = Field(default="", max_length=50)
    phone: str = Field(min_length=4, max_length=30)

    @field_validator("gender_custom")
    @classmethod
    def _custom(cls, v: str) -> str:
        return one_line(v)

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


class RegisterIn(PersonalDetails):
    """Self-service sign-up, page 1: your details, email and password. The company comes afterwards."""

    email: Email
    password: Password


class SignupIn(PersonalDetails):
    """Accepting an invitation: the link's token, your details and a password (the email comes from the invitation)."""

    token: LinkToken
    password: Password


class TokenIn(BaseModel):
    """A single-use link's token (email confirmation)."""

    model_config = ConfigDict(extra="forbid")
    token: LinkToken

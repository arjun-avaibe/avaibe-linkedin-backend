"""What the sign-in endpoints accept (apps/accounts/views.py): signing in, passwords, deleting your account, and
creating an account ("Create an account" page 1 and its emailed confirmation, and joining by invitation). Page 2,
the company, is a separate request: apps/workspace/serializers.py."""

from datetime import date

from rest_framework import serializers

from common.constants.people import GENDERS, MIN_SIGNUP_AGE, PASSWORD_MAX_LENGTH
from common.fields import one_line
from common.serializer_fields import EmailField, LinkTokenField, PasswordField, PersonNameField, PhoneField, StrictSerializer, choice

# ---- signing in, passwords, deleting your account


class LoginSerializer(StrictSerializer):
    # not cleaned strictly: a mistyped address gets the usual "don't match" reply
    email = serializers.CharField(min_length=3, max_length=320)
    password = PasswordField()

    def validate_email(self, v: str) -> str:
        return v.strip().lower()


class PasswordChangeSerializer(StrictSerializer):
    # empty when the account has no password yet (Microsoft only)
    current = serializers.CharField(required=False, default="", allow_blank=True, max_length=PASSWORD_MAX_LENGTH, trim_whitespace=False)
    new = PasswordField()


class PasswordResetRequestSerializer(StrictSerializer):
    email = EmailField()


class PasswordResetSerializer(StrictSerializer):
    """Choosing a new password from a reset link."""

    token = LinkTokenField()
    password = PasswordField()


class DeleteAccountSerializer(StrictSerializer):
    """Deleting your own account: the current password (Microsoft-only accounts: the email), and for the company's
    super admin the company's name too."""

    password = serializers.CharField(min_length=1, max_length=320, trim_whitespace=False)
    company_name = serializers.CharField(required=False, default="", allow_blank=True, max_length=200, trim_whitespace=False)


# ---- creating an account


class PersonalDetailsSerializer(StrictSerializer):
    """The personal details asked on sign-up (also when joining by invitation)."""

    first_name = PersonNameField()
    last_name = PersonNameField()
    date_of_birth = serializers.DateField()
    gender = choice(GENDERS)
    gender_custom = serializers.CharField(required=False, default="", allow_blank=True, max_length=50)
    phone = PhoneField(min_length=4, max_length=30)

    def validate_gender_custom(self, v: str) -> str:
        return one_line(v)

    def validate_date_of_birth(self, v: date) -> date:
        today = date.today()
        if v > today or v.year < 1900:
            raise serializers.ValidationError("Enter a valid date of birth")
        age = today.year - v.year - ((today.month, today.day) < (v.month, v.day))
        if age < MIN_SIGNUP_AGE:
            raise serializers.ValidationError(f"You must be at least {MIN_SIGNUP_AGE} years old to create an account")
        return v


def personal_details(data: dict) -> dict:
    """The personal-details fields of a validated sign-up, as stored on users / auth_signup_requests."""
    return {
        "first_name": data["first_name"],
        "last_name": data["last_name"],
        "date_of_birth": data["date_of_birth"],
        "gender": data["gender"],
        "gender_custom": data["gender_custom"] if data["gender"] == "custom" else "",
        "phone": data["phone"],
    }


class RegisterSerializer(PersonalDetailsSerializer):
    """Self-service sign-up, page 1: your details, email and password. The company comes afterwards."""

    email = EmailField()
    password = PasswordField()


class SignupSerializer(PersonalDetailsSerializer):
    """Accepting an invitation: the link's token, your details and a password (the email comes from the invitation)."""

    token = LinkTokenField()
    password = PasswordField()


class TokenSerializer(StrictSerializer):
    """A single-use link's token (email confirmation)."""

    token = LinkTokenField()

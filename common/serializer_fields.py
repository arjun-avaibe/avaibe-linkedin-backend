"""DRF field types shared by the request serializers, so each rule is written once. The allowed values come from
common/constants; the cleaning rules (email, phone, LinkedIn link, names) are in common/fields.py and reused here."""

from rest_framework import serializers

from common.constants.people import NAME_MAX_LENGTH, PASSWORD_MAX_LENGTH
from common.fields import _required_name, clean_email, clean_phone, required_linkedin_company_url
from common.timeutil import from_local


def _as_drf(rule):
    """Run a cleaning rule that raises ValueError, as a DRF validation."""

    def run(value):
        try:
            return rule(value)
        except ValueError as e:
            raise serializers.ValidationError(str(e)) from None

    return run


def choice(values, **kwargs) -> serializers.ChoiceField:
    """Exactly one of a constant list from common/constants."""
    return serializers.ChoiceField(choices=list(values), **kwargs)


class EmailField(serializers.CharField):
    def __init__(self, **kwargs):
        super().__init__(min_length=3, max_length=320, **kwargs)

    def to_internal_value(self, data):
        return _as_drf(clean_email)(super().to_internal_value(data))


class PasswordField(serializers.CharField):
    def __init__(self, **kwargs):
        super().__init__(min_length=1, max_length=PASSWORD_MAX_LENGTH, trim_whitespace=False, **kwargs)


class PersonNameField(serializers.CharField):
    def __init__(self, **kwargs):
        super().__init__(max_length=NAME_MAX_LENGTH, **kwargs)

    def to_internal_value(self, data):
        return _as_drf(_required_name)(super().to_internal_value(data))


class PhoneField(serializers.CharField):
    def to_internal_value(self, data):
        return _as_drf(clean_phone)(super().to_internal_value(data))


class LinkTokenField(serializers.CharField):
    """The token in a single-use emailed link."""

    def __init__(self, **kwargs):
        super().__init__(min_length=10, max_length=200, **kwargs)


class LinkedInCompanyUrlField(serializers.CharField):
    """A LinkedIn company page link that must be given (a missing one gets the same message as an empty one)."""

    def __init__(self, **kwargs):
        kwargs.setdefault("required", False)
        kwargs.setdefault("default", "")
        super().__init__(max_length=300, allow_blank=True, **kwargs)

    def to_internal_value(self, data):
        return _as_drf(required_linkedin_company_url)(super().to_internal_value(data))

    def validate_empty_values(self, data):
        if data is serializers.empty:
            return False, data  # run the rule on the default, so a missing link gets the "enter the link" message
        return super().validate_empty_values(data)


class SuggestionKeyField(serializers.RegexField):
    """ "rule:<id>" (page set-up and lead rules use ids like "page:tagline"), "ai:<run>:<index>" (Claude idea),
    "trend:<run>:<index>" (brand trend)."""

    def __init__(self, **kwargs):
        super().__init__(r"^(rule:[\w:.-]+|ai:\d+:\d+|trend:\d+:\d+)$", min_length=1, max_length=120, **kwargs)


class LocalDateTimeField(serializers.DateTimeField):
    """A time without a time-zone offset is read as local time (the company's time zone), returned in UTC."""

    def to_internal_value(self, value):
        dt = super().to_internal_value(value)
        return from_local(dt.replace(tzinfo=None) if self._naive_input(value) else dt)

    @staticmethod
    def _naive_input(value) -> bool:
        s = str(value)
        return not (s.endswith("Z") or "+" in s[10:] or "-" in s[10:])

    def enforce_timezone(self, value):
        return value  # keep what was sent; from_local decides the zone


class OptionalTextField(serializers.CharField):
    """An optional text field: blank becomes None."""

    def __init__(self, max_length: int, **kwargs):
        super().__init__(max_length=max_length, required=False, allow_null=True, allow_blank=True, default=None, **kwargs)

    def to_internal_value(self, data):
        return super().to_internal_value(data).strip() or None

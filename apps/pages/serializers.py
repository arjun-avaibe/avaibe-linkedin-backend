"""Pages (the LinkedIn company pages a company tracks): request and response serializers, and the shared documents
(the LinkedIn page checklist and the competitor list)."""

from rest_framework import serializers

from common.constants.accounts import COMPETITOR_SEGMENTS, SHOWN_KINDS
from common.fields import URL_PATTERN
from common.serializer_fields import LinkedInCompanyUrlField, NullableTextField, RawTextField, StrictSerializer, choice
from core.models import Account

# ---- pages


class PageInSerializer(serializers.Serializer):
    """Adding a LinkedIn page. Only company pages can be added (SHOWN_KINDS), each with its LinkedIn link."""

    name = RawTextField(200, min_length=1)
    kind = choice(SHOWN_KINDS, required=False, default="company")
    linkedin_url = LinkedInCompanyUrlField()
    is_test = serializers.BooleanField(required=False, default=False)


class PageEditSerializer(serializers.Serializer):
    """Changing a page: its name and LinkedIn link (both required)."""

    name = RawTextField(200, min_length=1)
    linkedin_url = LinkedInCompanyUrlField()


class PageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Account
        fields = ["id", "name", "kind", "linkedin_url", "is_test"]


# ---- shared documents


class ChecklistItemSerializer(StrictSerializer):
    done = serializers.BooleanField(required=False, default=False)
    note = NullableTextField(300)


class PageChecklistSerializer(StrictSerializer):
    """Ticks and notes, keyed by the item ids the page shows (the item wording lives in the app)."""

    items = serializers.DictField(child=ChecklistItemSerializer(), required=False, default=dict)

    def validate_items(self, value):
        if len(value) > 60:
            raise serializers.ValidationError("Dictionary should have at most 60 items")
        return value


class CompetitorSerializer(StrictSerializer):
    """Public, observed facts kept apart from the company's own interpretation."""

    id = serializers.RegexField(r"^[A-Za-z0-9_-]{1,40}$")
    name = RawTextField(120, min_length=1)
    segment = choice(COMPETITOR_SEGMENTS, required=False, default="other")
    website = serializers.RegexField(URL_PATTERN, max_length=300, required=False, allow_null=True, default=None)
    linkedin_url = serializers.RegexField(URL_PATTERN, max_length=300, required=False, allow_null=True, default=None)
    # Observed (public)
    followers = serializers.IntegerField(min_value=0, max_value=100_000_000, required=False, allow_null=True, default=None)
    posts_per_week = serializers.FloatField(min_value=0, max_value=100, required=False, allow_null=True, default=None)
    topics = NullableTextField(400)
    positioning = NullableTextField(600)
    # Interpretation (ours)
    strengths = NullableTextField(600)
    opportunity = NullableTextField(600)
    checked_on = serializers.DateField(required=False, allow_null=True, default=None)


class CompetitorsSerializer(StrictSerializer):
    competitors = CompetitorSerializer(many=True, required=False, default=list, max_length=40)


# The document kinds the API accepts, and the serializer each is checked against
KINDS: dict[str, type[serializers.Serializer]] = {"page_checklist": PageChecklistSerializer, "competitors": CompetitorsSerializer}

"""What the team decided about each suggestion (done, later, dismissed)."""

from django.conf import settings
from django.db import models

from core.models.accounts import Account


class SuggestionDecision(models.Model):
    """The team's decision on one suggestion or Claude idea, shared by everyone on the account.

    key: "rule:<suggestion id>" for data-driven suggestions, "ai:<run id>:<index>" for Claude ideas,
    "trend:<run id>:<index>" for brand trend ideas.
    status: one of core.constants.suggestions.DECISION_STATUSES ("later" is snoozed until `until`).
    """

    account = models.ForeignKey(Account, on_delete=models.CASCADE, related_name="suggestion_decisions")
    key = models.CharField(max_length=120)
    status = models.CharField(max_length=20)
    until = models.DateTimeField(null=True, blank=True)
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+", db_column="decided_by")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "suggestion_decisions"
        constraints = [models.UniqueConstraint(fields=["account", "key"], name="uniq_decision_account_key")]

    def __str__(self) -> str:
        return f"{self.account_id} · {self.key} · {self.status}"

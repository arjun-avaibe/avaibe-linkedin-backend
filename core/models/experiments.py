"""Tests the team runs on a suggestion or idea, and the posts that belong to them (core/services/experiments.py)."""

from django.conf import settings
from django.db import models

from core.constants.learning import TEST_STATUSES
from core.models.accounts import Account
from core.models.posts import Post


class Experiment(models.Model):
    """One suggestion or Claude idea the team is trying ("Try it"), measured on the posts linked to it.

    key: the suggestion's key, as in suggestion_decisions ("rule:format", "ai:<run>:<index>").
    title: the suggestion's title when the test started (a rule's wording changes with the data).
    baseline: the median `metric` at `checkpoint` of the page's posts in the BASELINE_DAYS before the test started.
    checkpoint: the one the linked posts have (the page's usual one until posts are linked); baseline follows it.
    result: filled when the test ends (status not "running").
    """

    account = models.ForeignKey(Account, on_delete=models.CASCADE, related_name="experiments")
    key = models.CharField(max_length=120)
    title = models.CharField(max_length=300)
    metric = models.CharField(max_length=40)
    checkpoint = models.CharField(max_length=4)
    started_at = models.DateTimeField()
    ends_on = models.DateField()
    baseline = models.FloatField(null=True, blank=True)
    baseline_posts = models.IntegerField(default=0)
    status = models.CharField(max_length=20, choices=[(s, s) for s in TEST_STATUSES], default="running", db_index=True)
    result = models.JSONField(default=dict, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    posts = models.ManyToManyField(Post, blank=True, related_name="experiments", db_table="experiment_posts")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+", db_column="created_by"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "experiments"
        constraints = [
            models.UniqueConstraint(
                fields=["account", "key"], condition=models.Q(status="running"), name="uniq_running_test_per_suggestion"
            )
        ]

    def __str__(self) -> str:
        return f"{self.account_id} · {self.title} · {self.status}"

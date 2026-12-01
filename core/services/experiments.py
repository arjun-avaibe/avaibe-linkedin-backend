"""Tests: the team tries a suggestion or Claude idea ("Try it"), links the posts made for it, and the test ends with a
result measured against the page's own history.

- The yardstick: the typical post = the median `metric` of the posts published in the BASELINE_DAYS before the start,
  at the checkpoint the linked posts have, if the history has enough posts at it (otherwise the page's usual one).
  Only posts from before the start count, so it doesn't move with the test.
- Posts published since the start can be linked to the test. A post can be in more than one test.
- The result: the median of the linked posts at that checkpoint against the typical post. Worked = at least TEST_LIFT
  above it, worse = at least TEST_LIFT below, otherwise no clear difference; fewer than TEST_MIN_POSTS measured posts =
  not enough data. While a test runs, the same numbers are shown as "so far".
- Tests end on their end date when someone next opens them (there is no scheduler), or earlier with "Stop".
"""

from datetime import datetime, timedelta
from statistics import median
from typing import Any

from django.db import IntegrityError, transaction

from core.common.timeutil import as_utc, now_utc, to_uae
from core.constants.learning import BASELINE_DAYS, TEST_LIFT, TEST_METRICS, TEST_MIN_POSTS
from core.constants.posts import CHECKPOINT_HOURS
from core.models import Experiment, Post
from core.services.analytics import performance as a


class ExperimentError(ValueError):
    """The change isn't possible now (409) or the input is wrong (400). The message is safe to show."""

    def __init__(self, message: str, status: int = 409):
        super().__init__(message)
        self.status = status


def _values(posts: list[Post], metric: str, checkpoint: str) -> list[tuple[Post, float]]:
    out = []
    for r in a.build_rows(posts, checkpoint):
        v = r.value(metric)
        if v is not None:
            out.append((r.post, v))
    return out


def _baseline(account_id: int, metric: str, checkpoint: str, before: datetime) -> tuple[float | None, int]:
    since = before - timedelta(days=BASELINE_DAYS)
    posts = [p for p in a.load_posts(account_id) if since <= as_utc(p.published_at) < before]
    vals = [v for _, v in _values(posts, metric, checkpoint)]
    return (median(vals) if vals else None), len(vals)


def start(account_id: int, key: str, title: str, metric: str, weeks: int, user_id: int | None) -> Experiment:
    if metric not in TEST_METRICS:
        raise ExperimentError("This can't be measured as a test", status=400)
    now = now_utc()
    checkpoint = a.main_checkpoint(a.load_posts(account_id))
    base, n = _baseline(account_id, metric, checkpoint, now)
    try:
        with transaction.atomic():
            return Experiment.objects.create(
                account_id=account_id, key=key, title=title, metric=metric, checkpoint=checkpoint, started_at=now,
                ends_on=to_uae(now).date() + timedelta(weeks=weeks), baseline=base, baseline_posts=n, created_by_id=user_id,
            )
    except IntegrityError:
        raise ExperimentError("This suggestion is already being tested") from None


def _align_checkpoint(exp: Experiment, posts: list[Post]) -> None:
    """Compare at the checkpoint the linked posts actually have, when the history before the start has enough posts at
    it too. A page with imported history starts on 7d (exports are stored as 7-day figures), while posts tracked in the
    app get a 24h snapshot first: with 24h history the test moves to 24h; without it, it stays on 7d and the posts are
    measured once their 7-day figures are in."""
    if exp.status != "running":
        return
    counts: dict[str, int] = {}
    for p in posts:
        for s in p.snapshots:
            counts[s.checkpoint] = counts.get(s.checkpoint, 0) + 1
    order = sorted(counts, key=lambda cp: (-counts[cp], CHECKPOINT_HOURS[cp]))
    for cp in order:
        if cp == exp.checkpoint and exp.baseline_posts >= TEST_MIN_POSTS:
            return
        base, n = _baseline(exp.account_id, exp.metric, cp, as_utc(exp.started_at))
        if n >= TEST_MIN_POSTS:
            exp.checkpoint, exp.baseline, exp.baseline_posts = cp, base, n
            exp.save(update_fields=["checkpoint", "baseline", "baseline_posts"])
            return


def measure(exp: Experiment) -> dict[str, Any]:
    """The linked posts against the typical post, as it stands now."""
    posts = list(a.posts_queryset().filter(experiments=exp).order_by("published_at"))
    _align_checkpoint(exp, posts)
    vals = _values(posts, exp.metric, exp.checkpoint)
    mid = median([v for _, v in vals]) if vals else None
    lift = (mid / exp.baseline - 1) if mid is not None and exp.baseline else None
    above = round(100 * sum(1 for _, v in vals if v > exp.baseline) / len(vals)) if vals and exp.baseline else None
    return {
        "posts": len(posts),
        "measured": len(vals),
        "median": mid,
        "lift": lift,
        "share_above": above,
        "values": [{"post_id": p.id, "ref": p.ref, "value": v} for p, v in vals],
    }


def verdict(result: dict[str, Any]) -> str:
    if result["measured"] < TEST_MIN_POSTS or result["lift"] is None:
        return "not_enough_data"
    if result["lift"] >= TEST_LIFT:
        return "worked"
    if result["lift"] <= -TEST_LIFT:
        return "worse"
    return "no_difference"


def _finish(exp: Experiment, status: str | None = None) -> None:
    exp.result = measure(exp)
    exp.status = status or verdict(exp.result)
    exp.finished_at = now_utc()
    exp.save(update_fields=["result", "status", "finished_at"])


def finish_due(account_id: int) -> int:
    """End the running tests whose end date has passed. Returns how many ended."""
    today = to_uae(now_utc()).date()
    due = list(Experiment.objects.filter(account_id=account_id, status="running", ends_on__lt=today))
    for exp in due:
        _finish(exp)
    return len(due)


def _running(exp: Experiment) -> None:
    if exp.status != "running":
        raise ExperimentError("This test has already ended")


def stop(exp: Experiment) -> None:
    """End a test early. The numbers so far are kept, but it isn't counted as a result."""
    _running(exp)
    _finish(exp, "stopped")


def candidates(exp: Experiment) -> list[Post]:
    """Posts that may be linked: the page's posts published since the test started (UAE date), newest first."""
    start_day = to_uae(exp.started_at).date()
    posts = Post.objects.filter(account_id=exp.account_id, published_at__gte=exp.started_at - timedelta(days=1)).order_by("-published_at")
    return [p for p in posts if to_uae(p.published_at).date() >= start_day]


def set_posts(exp: Experiment, post_ids: list[int]) -> None:
    """Link exactly these posts to the test."""
    _running(exp)
    allowed = {p.id for p in candidates(exp)}
    wrong = set(post_ids) - allowed
    if wrong:
        raise ExperimentError("Only this page's posts published since the test started can be linked", status=400)
    exp.posts.set(post_ids)

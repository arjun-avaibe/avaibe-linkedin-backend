"""Turn ORM objects into API dictionaries: posts with their snapshots and audience. The derived numbers come from
core/services/analytics/metrics.py."""

from typing import Any

from core.common.timeutil import as_utc
from core.constants.posts import CHECKPOINT_HOURS, METRIC_FIELDS
from core.models import Post, Snapshot
from core.services.analytics.metrics import click_rate, engagement_rate, engagements, post_shares, post_summary


def snapshot_out(s: Snapshot) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": s.id,
        "post_id": s.post_id,
        "checkpoint": s.checkpoint,
        "captured_at": as_utc(s.captured_at).isoformat(),
        "notes": s.notes,
        "engagements": engagements(s),
        "engagement_rate": engagement_rate(s),
        "click_rate": click_rate(s),
    }
    for f in METRIC_FIELDS:
        out[f] = getattr(s, f)
    return out


def post_out(p: Post) -> dict[str, Any]:
    out = post_summary(p)
    snaps = sorted(p.snapshots, key=lambda s: CHECKPOINT_HOURS[s.checkpoint])
    out["snapshots"] = [snapshot_out(s) for s in snaps]
    out["audience"] = [
        {"dimension": a.dimension, "value": a.value, "pct": a.pct}
        for a in sorted(p.audience, key=lambda a: (a.dimension, -a.pct))
    ]
    out["audience_captured_at"] = (
        as_utc(max(a.captured_at for a in p.audience)).isoformat() if p.audience else None
    )
    out["shares"] = post_shares(p)
    return out



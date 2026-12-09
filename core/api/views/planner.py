"""Publishing queue: draft -> approved -> published. Posts go on LinkedIn through the app (text, image, link, poll: Post
now, or by itself at the planned time) or by hand, then marked as posted. The rules are in core/services/planner.py and
linkedin_publish.py."""

from datetime import timedelta
from typing import Any

from django.http import FileResponse
from rest_framework.decorators import api_view
from rest_framework.response import Response

from core.api.errors import NO_CONTENT, fail
from core.api.params import int_param, parse
from core.auth.permissions import allowed_account_ids, check_account
from core.common.timeutil import as_utc, slot_label, to_local
from core.conf import UPLOAD_DIR
from core.constants.publishing import AUTO_PUBLISH_LATE_MINUTES
from core.models import PlannedPost
from core.schemas.planner import MarkPostedIn, PlannedPostIn
from core.services import linkedin_publish, planner
from core.services.planner import PlannerError


def _fields(body: PlannedPostIn) -> dict[str, Any]:
    data = body.model_dump(exclude={"details"})
    data["details"] = body.stored_details()
    return data


def _out(p: PlannedPost) -> dict[str, Any]:
    sched = as_utc(p.scheduled_at) if p.scheduled_at else None
    return {
        "id": p.id,
        "ref": p.ref,
        "account_id": p.account_id,
        "format": p.format,
        "details": p.details or {},
        "has_media": bool(p.media_file),
        "media_name": p.media_name,
        "caption": p.caption,
        "has_image": bool(p.image_file),
        "image_alt": p.image_alt,
        "scheduled_at": sched.isoformat() if sched else None,
        "scheduled_at_local": to_local(sched).strftime("%Y-%m-%d %H:%M") if sched else None,
        "scheduled_day_local": to_local(sched).strftime("%A") if sched else None,
        "scheduled_slot_local": slot_label(to_local(sched)) if sched else None,
        "status": p.status,
        "goal": p.goal,
        "topic": p.topic,
        "industry": p.industry,
        "cta": p.cta,
        "keywords": p.keywords or [],
        "approved_at": as_utc(p.approved_at).isoformat() if p.approved_at else None,
        "auto_publish": p.auto_publish,
        # Until then a scheduled post is the app's job; after it, a person has to act (the timer missed it)
        "auto_publish_until": (sched + timedelta(minutes=AUTO_PUBLISH_LATE_MINUTES)).isoformat() if sched and p.auto_publish else None,
        "publish_error": p.publish_error or None,
        "published_at": as_utc(p.published_at).isoformat() if p.published_at else None,
        "linkedin_urn": p.linkedin_urn,
        "post_id": p.post_id,
    }


def _get(planned_id: int, user) -> PlannedPost:
    p = PlannedPost.objects.filter(id=planned_id).first()
    if not p or p.account_id not in allowed_account_ids(user):
        fail(404, "Planned post not found")
    return p


def _do(action, *args) -> Response:
    """Run a planner step and answer with the post, or with the step's own status and message."""
    try:
        return Response(_out(action(*args)))
    except PlannerError as e:
        fail(e.status, str(e))


@api_view(["GET", "POST"])
def planned(request):
    user = request.user
    if request.method == "POST":
        body = parse(PlannedPostIn, request.data)
        check_account(user, body.account_id)
        return Response(_out(PlannedPost.objects.create(**_fields(body), status="draft")), status=201)

    account_id = int_param(request, "account_id", required=True)
    check_account(user, account_id)
    rows = sorted(PlannedPost.objects.filter(account_id=account_id), key=planner.sort_key)
    return Response([_out(p) for p in rows])


@api_view(["PUT", "DELETE"])
def planned_detail(request, planned_id: int):
    user = request.user
    p = _get(planned_id, user)
    if request.method == "DELETE":
        planner.delete(p)
        return Response(status=NO_CONTENT)
    body = parse(PlannedPostIn, request.data)
    check_account(user, body.account_id)
    return _do(planner.update, p, _fields(body))


def _file(p: PlannedPost, name: str | None, download_name: str | None = None) -> FileResponse:
    if not name or not (UPLOAD_DIR / name).exists():
        fail(404, "File not found")
    return FileResponse(open(UPLOAD_DIR / name, "rb"), **({"filename": download_name} if download_name else {}))


@api_view(["GET", "POST", "DELETE"])
def planned_image(request, planned_id: int):
    p = _get(planned_id, request.user)
    if request.method == "GET":
        return _file(p, p.image_file)
    return _do(planner.set_image, p, request.FILES.get("file"), request.method == "DELETE")


@api_view(["GET", "POST", "DELETE"])
def planned_media(request, planned_id: int):
    """The carousel PDF or video, kept so the team can review it before someone posts it by hand."""
    p = _get(planned_id, request.user)
    if request.method == "GET":
        return _file(p, p.media_file, p.media_name or p.media_file)
    return _do(planner.set_media, p, request.FILES.get("file"), request.method == "DELETE")


@api_view(["POST"])
def mark_posted(request, planned_id: int):
    """After an approved post was put on LinkedIn by hand: record it, and start tracking it."""
    p = _get(planned_id, request.user)
    return _do(planner.mark_posted, p, parse(MarkPostedIn, request.data).post_url)


@api_view(["POST"])
def publish(request, planned_id: int):
    """Post now: the app posts the draft or approved post on the company page, then tracks it in Data."""
    return _do(linkedin_publish.publish, _get(planned_id, request.user))


@api_view(["POST"])
def approve(request, planned_id: int):
    """Approve; {"now": true} = it goes out now, {"auto": true} = the app posts it at its planned time."""
    return _do(linkedin_publish.approve, _get(planned_id, request.user), bool(request.data.get("now")), bool(request.data.get("auto")))


@api_view(["POST"])
def unapprove(request, planned_id: int):
    return _do(planner.unapprove, _get(planned_id, request.user))

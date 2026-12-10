"""The team's shared decisions on suggestions and Claude ideas (Implemented / Later / Not implemented), and the record
of implemented and not-implemented suggestions with their before / after numbers and the team's verdict."""

from datetime import timedelta

from rest_framework.decorators import api_view
from rest_framework.exceptions import NotFound
from rest_framework.response import Response

from apps.accounts.auth.permissions import allowed_account_ids, check_account
from apps.recommendations.schemas import DecisionIn, VerdictIn
from apps.recommendations.services import decisions as suggestion_decisions
from apps.recommendations.services import tracking as suggestion_tracking
from common.params import int_param, parse
from common.timeutil import as_utc, now_utc
from core.models import SuggestionDecision, SuggestionRecord

LATER_DAYS = 7  # "Later" hides an item for a week, then it comes back


def _out(d: SuggestionDecision) -> dict:
    return {
        "key": d.key,
        "status": d.status,
        "until": as_utc(d.until).isoformat() if d.until else None,
        "decided_by": d.decided_by.email if d.decided_by_id else None,
        "updated_at": as_utc(d.updated_at).isoformat(),
    }


@api_view(["GET", "PUT"])
def decisions(request):
    user = request.user
    if request.method == "GET":
        account_id = int_param(request, "account_id", required=True)
        check_account(user, account_id)
        # Expired "Later", old "Implemented"/"Not implemented" and decisions on replaced Claude runs are removed first
        suggestion_decisions.tidy(account_id)
        return Response([_out(d) for d in SuggestionDecision.objects.filter(account_id=account_id)])

    body = parse(DecisionIn, request.data)
    check_account(user, body.account_id)
    previous = SuggestionDecision.objects.filter(account_id=body.account_id, key=body.key).values_list("status", flat=True).first()
    suggestion_tracking.record_decision(body.account_id, body.key, previous, body.status, user.id, body.title, body.area)
    if body.status is None:
        SuggestionDecision.objects.filter(account_id=body.account_id, key=body.key).delete()
        return Response({"key": body.key, "status": None})
    d, _ = SuggestionDecision.objects.update_or_create(
        account_id=body.account_id,
        key=body.key,
        defaults={
            "status": body.status,
            "until": now_utc() + timedelta(days=LATER_DAYS) if body.status == "later" else None,
            "decided_by_id": user.id,
        },
    )
    return Response(_out(d))


@api_view(["GET"])
def records(request):
    """Implemented and not-implemented suggestions, newest first, with before / after numbers for implemented ones."""
    account_id = int_param(request, "account_id", required=True)
    check_account(request.user, account_id)
    return Response(suggestion_tracking.records(account_id))


@api_view(["PUT"])
def record(request, record_id: int):
    """The team's verdict on an implemented suggestion: worked, no change, didn't work (or cleared), with a note."""
    rec = SuggestionRecord.objects.filter(id=record_id, account_id__in=allowed_account_ids(request.user)).first()
    if rec is None:
        raise NotFound("Not found")
    check_account(request.user, rec.account_id)
    body = parse(VerdictIn, request.data)
    rec = suggestion_tracking.set_verdict(rec, body.verdict, body.note, request.user.id)
    return Response(suggestion_tracking.record_out(rec))

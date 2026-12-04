"""Leads and the sales pipeline: enquiries the team records, and how they move to won or lost.
The rules are in core/services/leads.py."""

from rest_framework.decorators import api_view
from rest_framework.response import Response

from core.api.errors import NO_CONTENT, fail
from core.api.params import int_param, parse
from core.auth.permissions import allowed_account_ids, check_account
from core.common.timeutil import as_utc, to_local
from core.models import Lead
from core.schemas.leads import LeadIn
from core.services import leads as lead_service


def _out(x: Lead) -> dict:
    p = x.post
    return {
        "id": x.id,
        "account_id": x.account_id,
        "received_on": x.received_on.isoformat(),
        "source": x.source,
        "post_id": x.post_id,
        "post_title": lead_service.post_title(p),
        "post_topic": p.topic if p else None,
        "post_format": p.format if p else None,
        "post_date": to_local(as_utc(p.published_at)).date().isoformat() if p else None,
        "company": x.company,
        "industry": x.industry,
        "in_target_market": x.in_target_market,
        "role": x.role,
        "decision_maker": x.decision_maker,
        "service": x.service,
        "stage": x.stage,
        "value": float(x.value) if x.value is not None else None,
        "closed_on": x.closed_on.isoformat() if x.closed_on else None,
        "notes": x.notes,
        "how_heard": x.how_heard,
        "utm_source": x.utm_source,
        "utm_medium": x.utm_medium,
        "utm_campaign": x.utm_campaign,
        "replied_at": as_utc(x.replied_at).isoformat() if x.replied_at else None,
        "qualified": x.qualified,
        "is_qualified": lead_service.is_qualified(x),
        "updated_at": as_utc(x.updated_at).isoformat(),
    }


def _save(x: Lead, body: LeadIn, user) -> Response:
    try:
        lead_service.apply(x, body.model_dump(exclude={"account_id"}), allowed_account_ids(user))
    except lead_service.LeadError as e:
        fail(422, str(e))
    x.save()
    return _out(Lead.objects.select_related("post").get(id=x.id))


def _get(user, lead_id: int) -> Lead:
    x = Lead.objects.select_related("post").filter(id=lead_id).first()
    if not x or x.account_id not in allowed_account_ids(user):
        fail(404, "Lead not found")
    return x


@api_view(["GET", "POST"])
def leads(request):
    user = request.user
    if request.method == "POST":
        body = parse(LeadIn, request.data)
        check_account(user, body.account_id)
        return Response(_save(Lead(account_id=body.account_id), body, user), status=201)

    account_id = int_param(request, "account_id", required=True)
    check_account(user, account_id)
    return Response([_out(x) for x in Lead.objects.filter(account_id=account_id).select_related("post")])


@api_view(["PUT", "DELETE"])
def lead_detail(request, lead_id: int):
    user = request.user
    x = _get(user, lead_id)
    if request.method == "DELETE":
        x.delete()
        return Response(status=NO_CONTENT)
    body = parse(LeadIn, request.data)
    if body.account_id != x.account_id:
        fail(422, "Leads cannot be moved to another account")
    return Response(_save(x, body, user))


@api_view(["POST"])
def lead_replied(request, lead_id: int):
    """One click: the team has replied to this lead now (only the first reply is recorded)."""
    return Response(_out(lead_service.mark_replied(_get(request.user, lead_id))))

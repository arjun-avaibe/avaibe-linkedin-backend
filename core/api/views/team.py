"""The company's team: its super admin (shown as Owner), its admins, and pending invitations.

- Everyone in the company can see the team.
- Only the super admin invites admins, removes admins, and hands the super admin role to an admin
  ("Transfer ownership"). There is no other role change: the two roles are "the one super admin" and "everyone else".
- Nobody removes themselves, and the super admin can't be removed: they hand over first.
- Removing someone takes them out of the company: they keep their account (and can add their own company or be
  invited elsewhere) but lose access to this company's data at once.
- People join by invitation: inviting someone creates a one-time sign-up link, not an account.
All of this is enforced here, on the server; the Team page only mirrors it."""

from django.db import transaction
from rest_framework.decorators import api_view
from rest_framework.response import Response

from core.api.errors import NO_CONTENT, fail
from core.api.params import parse
from core.auth.authentication import CurrentUser
from core.auth.permissions import default_account_id, require_superadmin
from core.common.timeutil import as_utc, now_utc
from core.conf import FRONTEND_URL, email_configured
from core.models import Account, Company, Invitation, User
from core.schemas.auth import InviteIn
from core.schemas.team import DefaultAccountIn
from core.services.auth import AuthError, emails, invitations
from core.services.auth.tokens import revoke_user_sessions


def _iso(dt) -> str | None:
    return as_utc(dt).isoformat() if dt else None


def _out(u: User, super_admin_id: int | None) -> dict:
    return {
        "id": u.id,
        "email": u.email,
        "name": u.name,
        "role": "superadmin" if u.id == super_admin_id else "admin",
        "active": u.is_active,
        "has_password": u.has_usable_password(),
        "last_login_at": _iso(u.last_login),
        "created_at": _iso(u.created_at),
        "created_by": u.created_by.email if u.created_by_id else None,
    }


def invitation_out(inv: Invitation, token: str | None = None) -> dict:
    out = {
        "id": inv.id,
        "email": inv.email,
        "role": "admin",
        "invited_by": inv.invited_by.email if inv.invited_by_id else None,
        "created_at": _iso(inv.created_at),
        "expires_at": _iso(inv.expires_at),
        "emailed_at": _iso(inv.emailed_at),
    }
    if token:  # only right after creating or renewing: the link can't be shown again later
        out["token"] = token
        out["link"] = _link(token)
    return out


def _link(token: str) -> str:
    return f"{FRONTEND_URL}/signup?token={token}"


def _send(inv: Invitation, token: str, me: CurrentUser) -> dict:
    """Email the new link (when email is set up) and say whether it went, next to the link to copy."""
    sent = emails.send_invitation(inv, _link(token), me.name or me.email)
    out = invitation_out(inv, token)
    out["email_sent"] = sent
    return out


def _company(me: CurrentUser) -> Company:
    return Company.objects.get(id=me.company_id)


@api_view(["GET", "POST"])
def members(request):
    me: CurrentUser = request.user
    company = _company(me)
    if request.method == "GET":
        people = list(User.objects.filter(company=company).select_related("created_by").order_by("email"))
        return Response(
            {
                "company_id": company.id,
                "super_admin_id": company.super_admin_id,
                "admin_ids": [u.id for u in people if u.id != company.super_admin_id],
                "members": [_out(u, company.super_admin_id) for u in people],
                # Pending invitations: the super admin manages them, so only they see the list
                "invitations": [invitation_out(i) for i in invitations.pending(company.id)] if me.is_superadmin else [],
                "company": {"id": company.id, "name": company.name},
                "default_account_id": default_account_id(me),
                "email_enabled": email_configured(),
            }
        )
    require_superadmin(me)
    body = parse(InviteIn, request.data)
    try:
        inv, token = invitations.create(body.email, company, me.id)
    except AuthError as e:
        fail(e.status, e.message)
    return Response(_send(inv, token, me), status=201)


def _member(me: CurrentUser, user_id: int) -> User:
    u = User.objects.select_related("created_by").filter(id=user_id, company_id=me.company_id).first()
    if not u:
        fail(404, "Member not found")
    return u


@api_view(["DELETE"])
def member_detail(request, user_id: int):
    """Remove an admin from the company. Their sessions end at once and they no longer see its data; their account
    and what they created stay (created_by keeps pointing at them)."""
    me: CurrentUser = request.user
    require_superadmin(me)
    u = _member(me, user_id)
    if u.id == me.id:
        fail(400, "You cannot remove your own account. Transfer ownership first.")
    u.company = None
    u.updated_by_id = me.id
    u.save(update_fields=["company", "updated_by", "updated_at"])
    revoke_user_sessions(u.id, "removed")
    return Response(status=NO_CONTENT)


@api_view(["POST"])
def transfer_ownership(request, user_id: int):
    """Make an admin the company's super admin. The current super admin becomes an admin in the same step.
    Only updated_by / updated_at change (on the company and on both people); created_by / created_at never do."""
    me: CurrentUser = request.user
    require_superadmin(me)
    target = _member(me, user_id)
    if target.id == me.id:
        fail(400, "You are already the owner")
    if not target.is_active:
        fail(400, "This member's account is deactivated")
    now = now_utc()
    with transaction.atomic():
        company = Company.objects.select_for_update().get(id=me.company_id)
        if company.super_admin_id != me.id:  # someone else changed it meanwhile
            fail(409, "Ownership has already changed. Refresh the page.")
        company.super_admin_id, company.updated_by_id = target.id, me.id
        company.save(update_fields=["super_admin", "updated_by", "updated_at"])
        User.objects.filter(id__in=[me.id, target.id]).update(updated_by_id=me.id, updated_at=now)
    return Response({"company_id": company.id, "super_admin_id": target.id})


def _invitation(request, invitation_id: int) -> Invitation:
    me: CurrentUser = request.user
    require_superadmin(me)
    inv = (
        Invitation.objects.select_related("invited_by", "company")
        .filter(id=invitation_id, company_id=me.company_id, accepted_at__isnull=True)
        .first()
    )
    if not inv:
        fail(404, "Invitation not found")
    return inv


@api_view(["DELETE"])
def invitation_detail(request, invitation_id: int):
    inv = _invitation(request, invitation_id)
    if not inv.revoked_at:
        inv.revoked_at = now_utc()
        inv.save(update_fields=["revoked_at"])
    return Response(status=NO_CONTENT)


@api_view(["POST"])
def invitation_renew(request, invitation_id: int):
    inv = _invitation(request, invitation_id)
    try:
        token = invitations.renew(inv)
    except AuthError as e:
        fail(e.status, e.message)
    return Response(_send(inv, token, request.user))


@api_view(["PUT"])
def set_default_account(request):
    """Which LinkedIn page the app opens on for everyone in the company (company setup: super admin only)."""
    me: CurrentUser = request.user
    require_superadmin(me)
    body = parse(DefaultAccountIn, request.data)
    if not Account.objects.filter(id=body.default_account_id, company_id=me.company_id).exists():
        fail(404, "Account not found")
    Company.objects.filter(id=me.company_id).update(default_account_id=body.default_account_id, updated_by_id=me.id, updated_at=now_utc())
    return Response({"default_account_id": body.default_account_id})

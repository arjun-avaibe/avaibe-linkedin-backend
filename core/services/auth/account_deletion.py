"""Deleting your own account (Profile → Delete account). Permanent.

- An admin, or someone without a company: their user row and sign-in state are deleted. What they created (posts,
  leads, settings...) stays with the company; its created_by / updated_by become empty (SET_NULL).
- The company's super admin: the whole company goes with them, whoever else is in it: its LinkedIn pages and
  everything under them (posts, snapshots, leads, publishing queue, AI runs, competitor notes), knowledge, settings
  and invitations, plus uploaded post images, carousel PDFs and videos on disk. The other members keep their own
  accounts, without a company, and are signed out at once. To keep the company, they transfer ownership first.

Confirmation: the current password (for people who only use Microsoft sign-in: their email), and for a super admin
also the company's name, so it can't happen by a slip.
"""

import logging

from django.db import transaction

from core.conf import UPLOAD_DIR
from core.models import Account, Company, PlannedPost, SignupRequest, User
from core.services.auth import AuthError, ratelimit
from core.services.auth.tokens import revoke_user_sessions

log = logging.getLogger("auth")


def check_confirmation(user: User, password: str, company_name: str = "") -> None:
    if user.has_usable_password():
        if not user.check_password(password or ""):
            raise AuthError("wrong_password", "The password is incorrect.", status=400)
    elif (password or "").strip().lower() != user.email.lower():
        raise AuthError("wrong_confirmation", "Type your email address to confirm.", status=400)
    if user.role == "superadmin" and (company_name or "").strip().lower() != user.company.name.strip().lower():
        raise AuthError("wrong_company", f"Type the company name, {user.company.name}, to confirm.", status=400)


def delete_account(user_id: int, password: str, company_name: str = "") -> dict:
    """Delete the person (and, for a super admin, their company). Returns what was deleted, for the reply."""
    user = User.objects.select_related("company").get(id=user_id)
    check_confirmation(user, password, company_name)

    deleted_company = None
    images: list[str] = []
    others: list[int] = []
    with transaction.atomic():
        if user.role == "superadmin":
            company = Company.objects.select_for_update().get(id=user.company_id)
            deleted_company = company.name
            accounts = Account.objects.filter(company=company)
            uploads = PlannedPost.objects.filter(account__in=accounts).values_list("image_file", "media_file")
            images = [f for pair in uploads for f in pair if f]  # images, carousel PDFs and videos
            others = list(User.objects.filter(company=company).exclude(id=user.id).values_list("id", flat=True))
            # Everyone leaves the company first (users.company is PROTECT), then the company and its data go
            User.objects.filter(company=company).update(company=None)
            Company.objects.filter(id=company.id).update(super_admin=None, default_account=None)
            accounts.delete()  # posts, snapshots, leads, publishing queue, AI runs, docs: CASCADE
            company.delete()  # knowledge, settings, invitations: CASCADE
        ratelimit.clear(ratelimit.SIGNIN_FAILED_EMAIL, user.email)
        SignupRequest.objects.filter(email__iexact=user.email).delete()
        User.objects.filter(id=user.id).delete()  # sessions, refresh tokens, reset links: CASCADE

    for uid in others:
        revoke_user_sessions(uid, "company_deleted")
    for name in images:  # after the commit: a failed delete must not leave rows pointing at missing files
        try:
            (UPLOAD_DIR / name).unlink(missing_ok=True)
        except OSError as e:
            log.warning("Uploaded image not removed (%s)", type(e).__name__)
    log.info("Account %s deleted%s", user_id, f" with company {deleted_company!r}" if deleted_company else "")
    return {"deleted": True, "company_deleted": deleted_company, "members_removed": len(others)}

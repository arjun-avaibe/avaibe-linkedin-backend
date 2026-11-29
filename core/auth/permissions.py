"""Who is using the app, and what they may do.

- Sign-in: email + password or Microsoft Entra ID; both give the same access and refresh tokens (docs/auth.md).
  Every request needs a signed-in person; there is no open or local mode.
- Companies: everyone belongs to exactly one company and only ever sees that company's accounts, posts,
  knowledge and settings. Nobody works across companies in the app.
- Roles: each company has one super admin (companies.super_admin_id, shown as "Owner") and any number of admins.
  Both do the day-to-day work: posts, publishing, data, suggestions, leads, knowledge, AI.
  Super admin only: inviting and removing admins, adding and removing LinkedIn pages (and connecting them),
  company settings and setup, and handing the super admin role to an admin (who then becomes the super admin,
  and the previous one an admin).
- Everything here is enforced on the server; the screens only mirror it.
"""

from rest_framework.exceptions import NotFound, PermissionDenied

from core.auth.authentication import CurrentUser
from core.models import Account, Company
from core.services import settings_store

SUPERADMIN_ONLY = "Only the company owner can do this"


def require_superadmin(user: CurrentUser) -> None:
    if not user.is_superadmin:
        raise PermissionDenied(SUPERADMIN_ONLY)


# ------------------------------------------------------------------ account access


# The app works with company pages only for now. Founder and personal profiles already in the database are kept but
# hidden everywhere (they never reach the screens, analytics or publishing), so they can come back later.
SHOWN_KINDS = ("company",)


def default_account_id(user: CurrentUser) -> int | None:
    """The page the app opens on: the company's chosen default, else its first company page. None without a company."""
    if user.company_id is None:
        return None
    qs = Account.objects.filter(company_id=user.company_id, kind__in=SHOWN_KINDS)
    chosen = Company.objects.filter(id=user.company_id).values_list("default_account_id", flat=True).first()
    if chosen and qs.filter(id=chosen).exists():
        return chosen
    first_company = qs.filter(kind="company").order_by("id").values_list("id", flat=True).first()
    return first_company or qs.order_by("id").values_list("id", flat=True).first()


def company_account_ids(user: CurrentUser) -> list[int]:
    """Every company page of the person's company (none without a company). Profiles are hidden (SHOWN_KINDS)."""
    if user.company_id is None:
        return []
    return list(Account.objects.filter(company_id=user.company_id, kind__in=SHOWN_KINDS).order_by("id").values_list("id", flat=True))


def allowed_account_ids(user: CurrentUser) -> list[int]:
    if user._accounts is None:
        user._accounts = company_account_ids(user)
    return user._accounts


def check_account(user: CurrentUser, account_id: int) -> None:
    """The person may see this account (it belongs to their company)."""
    if account_id not in allowed_account_ids(user):
        # 404 rather than 403, so people can't probe which accounts exist
        raise NotFound("Account not found")
    settings_store.use_company(user.company_id)


def is_owner(user) -> bool:
    """The company's super admin. Safe on anonymous users, e.g. an OAuth callback without a session."""
    return bool(getattr(user, "is_superadmin", False))


def for_viewer(user, message: str, owner_detail: str | None = None) -> str:
    """Setup details (setting names, server files) are for the super admin only; admins get the plain message."""
    return owner_detail if owner_detail and is_owner(user) else message

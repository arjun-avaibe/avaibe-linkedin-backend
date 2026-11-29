"""Creating companies (through "Create an account") and changing a company's own details (its super admin; the
views check that)."""

from django.db import transaction
from django.utils.text import slugify

from core.models import Account, Company, User
from core.services.auth import AuthError
from core.services.auth.audit import stamp
from core.services.auth.tokens import revoke_user_sessions

FIELDS = ("name", "website", "country", "industry")


def _unique_slug(name: str, exclude: int | None = None) -> str:
    base = slugify(name)[:50] or "company"
    slug, n = base, 2
    while Company.objects.filter(slug=slug).exclude(id=exclude).exists():
        slug, n = f"{base}-{n}", n + 1
    return slug


def create(data: dict, actor_id: int | None) -> Company:
    c = Company(**{k: data.get(k) for k in FIELDS if k in data}, slug=_unique_slug(data["name"]))
    stamp(c, actor_id, created=True)
    c.save()
    return c


def create_for(user: User, data: dict) -> Company:
    """A person without a company adds theirs (sign-up page 2, or "Add company" in the app): they become its super
    admin. One company per person. data["linkedin_url"], when given, becomes the company's first tracked LinkedIn
    page (and the page the app opens on)."""
    linkedin_url = data.pop("linkedin_url", None)
    with transaction.atomic():
        user = User.objects.select_for_update().get(id=user.id)
        if user.company_id:
            raise AuthError("has_company", "You already belong to a company", status=409)
        c = create(data, user.id)
        page = Account.objects.create(name=c.name, kind="company", linkedin_url=linkedin_url, company=c) if linkedin_url else None
        Company.objects.filter(id=c.id).update(super_admin_id=user.id, default_account=page)
        user.company = c
        stamp(user, user.id)
        user.save(update_fields=["company", "updated_by", "updated_at"])
        c.super_admin_id = user.id
    return c


def update(c: Company, data: dict, actor_id: int | None) -> Company:
    data = {k: v for k, v in data.items() if v is not None or k in ("website", "industry", "default_account_id")}
    if data.get("name"):
        data["name"] = " ".join(data["name"].split())
    for k in FIELDS:
        if k in data:
            setattr(c, k, data[k])
    if "default_account_id" in data:
        acc_id = data["default_account_id"]
        if acc_id is not None and not Account.objects.filter(id=acc_id, company=c).exists():
            raise AuthError("bad_account", "This account does not belong to the company", status=404)
        c.default_account_id = acc_id
    deactivating = "is_active" in data and c.is_active and not data["is_active"]
    if "is_active" in data:
        c.is_active = data["is_active"]
    stamp(c, actor_id)
    with transaction.atomic():
        c.save()
        if deactivating:
            for uid in c.users.values_list("id", flat=True):
                revoke_user_sessions(uid, "user_disabled")
    return c

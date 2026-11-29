"""The signed-in person's own company: everyone in it can read it, only its super admin changes its details.
Someone without a company creates theirs here (sign-up page 2, or "Add company" in the app) and becomes its super
admin. A company is never visible to another company. Pausing a company is
platform upkeep, done by staff in the database screens (/admin)."""

from rest_framework.decorators import api_view
from rest_framework.response import Response

from core.api.errors import fail
from core.api.params import parse
from core.auth.permissions import require_superadmin
from core.common.timeutil import as_utc
from core.models import Company, User
from core.schemas.auth import CompanyIn, CompanyUpdateIn
from core.services.auth import AuthError
from core.services.auth import companies as company_service


def company_out(c: Company) -> dict:
    return {
        "id": c.id,
        "name": c.name,
        "slug": c.slug,
        "website": c.website,
        "country": c.country,
        "industry": c.industry,
        "super_admin_id": c.super_admin_id,
        "default_account_id": c.default_account_id,
        "created_at": as_utc(c.created_at).isoformat(),
        "created_by": c.created_by.email if c.created_by_id else None,
        "updated_at": as_utc(c.updated_at).isoformat(),
        "updated_by": c.updated_by.email if c.updated_by_id else None,
    }


@api_view(["GET", "POST", "PUT"])
def my_company(request):
    if request.method == "POST":
        body = parse(CompanyIn, request.data)
        try:
            c = company_service.create_for(User.objects.get(id=request.user.id), body.model_dump())
        except AuthError as e:
            fail(e.status, e.message)
        return Response(company_out(Company.objects.select_related("created_by", "updated_by").get(id=c.id)), status=201)
    if request.user.company_id is None:
        fail(404, "You have not added a company yet")
    c = Company.objects.select_related("created_by", "updated_by").get(id=request.user.company_id)
    if request.method == "PUT":
        require_superadmin(request.user)
        body = parse(CompanyUpdateIn, request.data)
        try:
            company_service.update(c, body.model_dump(exclude_unset=True), request.user.id)
        except AuthError as e:
            fail(e.status, e.message)
        c = Company.objects.select_related("created_by", "updated_by").get(id=c.id)
    return Response(company_out(c))

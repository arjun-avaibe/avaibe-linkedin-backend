from rest_framework.decorators import api_view
from rest_framework.response import Response

from core.api.errors import fail
from core.api.params import parse
from core.auth.permissions import allowed_account_ids, check_account, require_superadmin
from core.models import Account
from core.schemas.accounts import AccountIn


def account_out(a: Account) -> dict:
    return {
        "id": a.id,
        "name": a.name,
        "kind": a.kind,
        "linkedin_url": a.linkedin_url,
        "is_test": a.is_test,
        "parent_id": a.parent_id,
        "company_id": a.company_id,
    }


@api_view(["GET", "POST"])
def accounts(request):
    if request.method == "GET":
        # Only the person's own company's accounts
        ids = allowed_account_ids(request.user)
        return Response([account_out(a) for a in Account.objects.filter(id__in=ids).order_by("id")])
    require_superadmin(request.user)
    body = parse(AccountIn, request.data)
    data = body.model_dump(exclude={"company_id"})
    acc = Account.objects.create(**data, company_id=request.user.company_id)
    return Response(account_out(acc), status=201)


@api_view(["PUT"])
def account_detail(request, account_id: int):
    require_superadmin(request.user)
    check_account(request.user, account_id)
    acc = Account.objects.filter(id=account_id).first()
    if not acc:
        fail(404, "Account not found")
    body = parse(AccountIn, request.data)
    for k, v in body.model_dump(exclude={"company_id"}).items():
        setattr(acc, k, v)
    acc.save()
    return Response(account_out(acc))

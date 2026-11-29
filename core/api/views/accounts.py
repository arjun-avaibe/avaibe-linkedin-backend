from rest_framework.decorators import api_view
from rest_framework.response import Response

from core.api.params import parse
from core.auth.permissions import allowed_account_ids, require_superadmin
from core.models import Account
from core.schemas.accounts import AccountIn


def account_out(a: Account) -> dict:
    return {
        "id": a.id,
        "name": a.name,
        "kind": a.kind,
        "linkedin_url": a.linkedin_url,
        "is_test": a.is_test,
    }


@api_view(["GET", "POST"])
def accounts(request):
    if request.method == "GET":
        # Only the person's own company's accounts
        ids = allowed_account_ids(request.user)
        return Response([account_out(a) for a in Account.objects.filter(id__in=ids).order_by("id")])
    require_superadmin(request.user)
    body = parse(AccountIn, request.data)
    data = body.model_dump()
    acc = Account.objects.create(**data, company_id=request.user.company_id)
    return Response(account_out(acc), status=201)

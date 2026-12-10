from rest_framework.decorators import api_view
from rest_framework.response import Response

from apps.accounts.auth.permissions import allowed_account_ids, require_superadmin
from apps.accounts.services import account_deletion
from apps.accounts.services import companies as company_service
from apps.pages.schemas.pages import AccountEditIn, AccountIn
from common.errors import NO_CONTENT
from common.params import parse
from core.models import Account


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
    acc = company_service.add_page(request.user.company_id, parse(AccountIn, request.data).model_dump())
    return Response(account_out(acc), status=201)


@api_view(["PUT", "DELETE"])
def account(request, account_id: int):
    """Change a page's name and link, or remove the page with everything under it (super admin)."""
    require_superadmin(request.user)
    if request.method == "DELETE":
        account_deletion.remove_page(request.user.company_id, account_id)
        return Response(status=NO_CONTENT)
    acc = company_service.edit_page(request.user.company_id, account_id, parse(AccountEditIn, request.data).model_dump())
    return Response(account_out(acc))

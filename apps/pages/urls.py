"""The LinkedIn company pages a company tracks (the Account model), their audience and shared documents."""

from django.urls import path

from apps.pages.views import audience, docs, pages

urlpatterns = [
    path("accounts", pages.accounts),
    path("accounts/<int:account_id>", pages.account),
    path("accounts/<int:account_id>/page-audience", audience.page_audience),
    path("accounts/<int:account_id>/page-daily", audience.page_daily),
    path("accounts/<int:account_id>/docs/<str:kind>", docs.account_doc),
]

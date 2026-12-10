"""The signed-in person's company, its team and its settings."""

from django.urls import path

from apps.workspace.views import company, settings, team

urlpatterns = [
    path("company", company.my_company),
    path("company/delete", company.delete_company),
    path("settings", settings.get_settings),
    path("settings/claude", settings.claude_status),
    path("settings/<str:section>", settings.save_section),
    path("settings/<str:section>/reset", settings.reset_section),
    path("team", team.members),
    path("team/<int:user_id>", team.member_detail),
    path("team/<int:user_id>/transfer-ownership", team.transfer_ownership),
    path("team/invitations/<int:invitation_id>", team.invitation_detail),
    path("team/invitations/<int:invitation_id>/renew", team.invitation_renew),
]

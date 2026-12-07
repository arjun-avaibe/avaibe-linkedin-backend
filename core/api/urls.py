"""API routes. Paths match what the React app calls (no trailing slashes)."""

from django.urls import path

from core.api.views import (
    accounts,
    ai,
    analytics,
    auth,
    calendar,
    companies,
    decisions,
    docs,
    health,
    imports,
    knowledge,
    leads,
    linkedin,
    page_audience,
    plan_import,
    planner,
    posts,
    settings,
    team,
)

urlpatterns = [
    path("health", health.health),
    # sign-in
    path("auth/me", auth.me),
    path("auth/login", auth.login),
    path("auth/refresh", auth.refresh),
    path("auth/logout", auth.logout),
    path("auth/password", auth.change_password),
    path("auth/account/delete", auth.delete_account),
    path("auth/password-reset/request", auth.password_reset_request),
    path("auth/password-reset", auth.password_reset),
    path("auth/password-reset/check", auth.password_reset_check),
    path("auth/sessions", auth.session_list),
    path("auth/sessions/sign-out-others", auth.sessions_sign_out_others),
    path("auth/sessions/<str:session_id>", auth.session_detail),
    path("auth/invitation", auth.invitation),
    path("auth/invitations/<int:invitation_id>/accept", auth.invitation_accept),
    path("auth/signup", auth.signup),
    path("auth/register", auth.register),
    path("auth/register/confirm", auth.register_confirm),
    path("auth/microsoft", auth.microsoft_login),
    path("auth/callback", auth.callback),  # must match the redirect URI registered with Microsoft
    # the signed-in person's own company
    path("company", companies.my_company),
    # accounts
    path("accounts", accounts.accounts),
    path("accounts/<int:account_id>/page-audience", page_audience.page_audience),
    path("accounts/<int:account_id>/page-daily", page_audience.page_daily),
    path("accounts/<int:account_id>/docs/<str:kind>", docs.account_doc),
    # a page's connection to LinkedIn's API
    path("accounts/<int:account_id>/linkedin", linkedin.connection),
    path("accounts/<int:account_id>/linkedin/connect", linkedin.connect),
    path("accounts/<int:account_id>/linkedin/page", linkedin.choose_page),
    path("accounts/<int:account_id>/linkedin/sync", linkedin.sync),
    path("linkedin/usage", linkedin.usage),
    path("linkedin/callback", linkedin.callback),  # must match the redirect URL on LinkedIn's developer app
    # posts
    path("posts", posts.posts),
    path("posts/<int:post_id>", posts.post_detail),
    path("posts/<int:post_id>/snapshots/<str:checkpoint>", posts.snapshot),
    path("posts/<int:post_id>/audience", posts.audience),
    # analytics
    path("analytics/overview", analytics.overview),
    path("analytics/suggestions", analytics.suggestions),
    path("analytics/similar-posts", analytics.similar_posts),
    path("suggestions/decisions", decisions.decisions),
    path("analytics/due-snapshots", analytics.due_snapshots),
    # Claude
    path("ai/ideas", ai.ideas),
    path("ai/trends", ai.brand_trends),
    path("ai/post-assist", ai.post_assist),
    path("ai/compare-posts", ai.compare_posts),
    path("ai/post-chat", ai.post_chat),
    path("ai/ideas/<int:run_id>/<int:index>/draft", ai.idea_to_draft),
    # CSV import
    path("import/template", imports.template),
    path("import/csv", imports.import_csv),
    path("import/linkedin-export", imports.import_linkedin_export),
    # publishing queue
    path("calendar", calendar.calendar),
    path("calendar/items", calendar.calendar_items),
    path("leads", leads.leads),
    path("leads/<int:lead_id>", leads.lead_detail),
    path("leads/<int:lead_id>/replied", leads.lead_replied),
    # Company knowledge base (shared by the workspace)
    path("knowledge", knowledge.sources),
    path("knowledge/search", knowledge.search),
    path("knowledge/<int:source_id>", knowledge.source_detail),
    path("planner", planner.planned),
    path("planner/import/template", plan_import.template),
    path("planner/import", plan_import.import_plan),
    path("planner/<int:planned_id>", planner.planned_detail),
    path("planner/<int:planned_id>/image", planner.planned_image),
    path("planner/<int:planned_id>/media", planner.planned_media),
    path("planner/<int:planned_id>/mark-posted", planner.mark_posted),
    path("planner/<int:planned_id>/approve", planner.approve),
    path("planner/<int:planned_id>/unapprove", planner.unapprove),
    # settings and team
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

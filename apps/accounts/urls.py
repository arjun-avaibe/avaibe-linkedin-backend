"""Sign-in, sessions, password resets, invitations and sign-up: /api/v1/auth/..."""

from django.urls import path

from apps.accounts import views as auth

urlpatterns = [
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
]

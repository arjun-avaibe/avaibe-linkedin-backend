"""Sign-in, tokens, invitations, the two roles (one super admin per company, admins), transfer of ownership, and
keeping companies apart."""

import io
from datetime import timedelta
from unittest import mock

import jwt
from django.core.management import call_command
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from core.auth.cookies import ACCESS_COOKIE, REFRESH_COOKIE
from core.common.timeutil import now_utc
from core.conf import jwt_signing_key
from core.models import Account, AuthSession, Company, Invitation, RefreshToken, User
from core.tests.factories import sign_in

PASSWORD = "lime-harbour-42-sunset"
DETAILS = {"first_name": "Sara", "last_name": "Khan", "date_of_birth": "1994-03-21", "gender": "female", "phone": "+971 50 123 4567"}


class AuthTestCase(TestCase):
    def setUp(self):
        self.company = Company.objects.get_or_create(slug="avaibe", defaults={"name": "AVAIBE"})[0]
        self.acc = Account.objects.create(name="AVAIBE", kind="company", company=self.company)
        self.owner = User.objects.create_user("owner@avaibe.com", PASSWORD, company=self.company)
        self.admin = User.objects.create_user("admin@avaibe.com", PASSWORD, company=self.company)
        self.admin2 = User.objects.create_user("admin2@avaibe.com", company=self.company)
        Company.objects.filter(id=self.company.id).update(super_admin=self.owner)
        self.company.refresh_from_db()

    def as_user(self, user):
        return sign_in(APIClient(), user)

    def login(self, email, password, client=None):
        c = client or APIClient()
        return c, c.post("/api/auth/login", {"email": email, "password": password}, format="json")


class RolesAndSecurityTests(AuthTestCase):
    """Two roles, enforced on the server (not just in the screens)."""

    def test_team_shape_one_super_admin_and_a_list_of_admins(self):
        team = self.as_user(self.admin).get("/api/team").json()
        self.assertEqual(team["company_id"], self.company.id)
        self.assertEqual(team["super_admin_id"], self.owner.id)
        self.assertEqual(sorted(team["admin_ids"]), sorted([self.admin.id, self.admin2.id]))
        self.assertEqual({m["email"]: m["role"] for m in team["members"]}["owner@avaibe.com"], "superadmin")
        me = self.as_user(self.admin).get("/api/auth/me").json()["user"]
        self.assertEqual(me["role"], "admin")

    def test_only_the_super_admin_invites_and_removes_admins(self):
        a = self.as_user(self.admin)
        self.assertEqual(a.post("/api/team", {"email": "new@avaibe.com"}, format="json").status_code, 403)
        self.assertEqual(a.delete(f"/api/team/{self.admin2.id}").status_code, 403)
        self.assertEqual(a.post(f"/api/team/{self.admin.id}/transfer-ownership").status_code, 403)

        o = self.as_user(self.owner)
        r = o.post("/api/team", {"email": "new@avaibe.com"}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertIn("/signup?token=", r.json()["link"])
        self.assertFalse(User.objects.filter(email="new@avaibe.com").exists())  # an invitation, not an account yet
        self.assertEqual(o.delete(f"/api/team/{self.owner.id}").status_code, 400)  # not yourself
        v = self.as_user(self.admin2)
        self.assertEqual(o.delete(f"/api/team/{self.admin2.id}").status_code, 204)
        self.assertEqual(v.get("/api/accounts").status_code, 401)  # removed: access ends at once
        kept = User.objects.get(id=self.admin2.id)
        self.assertEqual((kept.company_id, kept.role), (None, None))  # the account stays, without the company

    def test_transfer_ownership_swaps_the_roles_and_keeps_created_fields(self):
        before = {u.id: (u.created_by_id, u.created_at) for u in User.objects.all()}
        company_created = (self.company.created_by_id, self.company.created_at)

        r = self.as_user(self.owner).post(f"/api/team/{self.admin.id}/transfer-ownership")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["super_admin_id"], self.admin.id)
        self.assertEqual(self.as_user(self.admin).get("/api/auth/me").json()["user"]["role"], "superadmin")
        self.assertEqual(self.as_user(self.owner).get("/api/auth/me").json()["user"]["role"], "admin")

        company = Company.objects.get(id=self.company.id)
        self.assertEqual((company.created_by_id, company.created_at), company_created)
        self.assertEqual(company.updated_by_id, self.owner.id)
        for u in User.objects.all():
            self.assertEqual((u.created_by_id, u.created_at), before[u.id])  # never changes
        self.assertEqual(User.objects.get(id=self.admin.id).updated_by_id, self.owner.id)
        self.assertEqual(User.objects.get(id=self.owner.id).updated_by_id, self.owner.id)

        # The previous super admin is now an admin: they can't hand it back themselves
        self.assertEqual(self.as_user(self.owner).post(f"/api/team/{self.owner.id}/transfer-ownership").status_code, 403)
        self.assertEqual(self.as_user(self.admin).post(f"/api/team/{self.owner.id}/transfer-ownership").status_code, 200)

    def test_transfer_only_within_the_company(self):
        other = Company.objects.create(name="Elsewhere", slug="elsewhere")
        stranger = User.objects.create_user("s@elsewhere.test", company=other)
        o = self.as_user(self.owner)
        self.assertEqual(o.post(f"/api/team/{stranger.id}/transfer-ownership").status_code, 404)
        self.assertEqual(o.post(f"/api/team/{self.owner.id}/transfer-ownership").status_code, 400)
        self.assertEqual(o.delete(f"/api/team/{stranger.id}").status_code, 404)

    def test_super_admin_only_actions_are_refused_for_admins(self):
        a = self.as_user(self.admin)
        self.assertEqual(a.post("/api/accounts", {"name": "Second page", "kind": "company"}, format="json").status_code, 403)
        self.assertEqual(a.put("/api/settings/brand", {}, format="json").status_code, 403)
        self.assertEqual(a.put("/api/company", {"name": "Renamed"}, format="json").status_code, 403)
        self.assertEqual(a.put("/api/company", {"default_account_id": self.acc.id}, format="json").status_code, 403)
        # Everyday work is open to admins
        self.assertEqual(a.get("/api/accounts").status_code, 200)
        r = a.post("/api/planner", {"account_id": self.acc.id, "caption": "x", "goal": "brand"}, format="json")
        self.assertEqual(r.status_code, 201)
        # The super admin can do the setup
        o = self.as_user(self.owner)
        self.assertEqual(o.put("/api/company", {"name": "AVAIBE Technologies"}, format="json").status_code, 200)
        page = o.post("/api/accounts", {"name": "Second page", "kind": "company"}, format="json").json()
        self.assertEqual(Account.objects.get(id=page["id"]).company_id, self.company.id)
        self.assertEqual(o.post("/api/accounts", {"name": "Founder", "kind": "founder"}, format="json").status_code, 422)  # company pages only

    def test_nobody_gets_in_without_signing_in(self):
        self.assertEqual(APIClient().get("/api/accounts").status_code, 401)
        self.assertEqual(APIClient().post("/api/planner", {"account_id": self.acc.id, "caption": "x", "goal": "brand"}, format="json").status_code, 401)
        self.assertIsNone(APIClient().get("/api/auth/me").json()["user"])

    def test_companies_never_see_each_other(self):
        other = Company.objects.create(name="Gulf Schools", slug="gulf-schools")
        head = User.objects.create_user("head@gsg.example", company=other)
        Company.objects.filter(id=other.id).update(super_admin=head)
        c = self.as_user(head)
        self.assertEqual(c.get("/api/accounts").json(), [])  # none of AVAIBE's accounts
        self.assertEqual(c.get(f"/api/accounts/{self.acc.id}/page-daily").status_code, 404)
        self.assertEqual(c.get("/api/settings").json()["company_id"], other.id)
        self.assertEqual({m["email"] for m in c.get("/api/team").json()["members"]}, {"head@gsg.example"})
        self.assertEqual(c.get("/api/company").json()["name"], "Gulf Schools")
        # pausing the company (staff, in /admin) signs its people out at once
        Company.objects.filter(id=other.id).update(is_active=False)
        self.assertEqual(c.get("/api/accounts").status_code, 401)

    def test_create_owner_for_a_company_without_one(self):
        from django.core.management.base import CommandError

        legacy = Company.objects.create(name="Legacy Co", slug="legacy")
        call_command("create_owner", company="legacy", email="Boss@Legacy.test", name="Boss", password=PASSWORD, stdout=io.StringIO())
        boss = User.objects.get(email="boss@legacy.test")
        self.assertEqual((boss.company_id, boss.role), (legacy.id, "superadmin"))
        self.assertEqual(self.login("boss@legacy.test", PASSWORD)[1].status_code, 200)
        with self.assertRaises(CommandError):  # already has an owner: use Transfer ownership
            call_command("create_owner", company="legacy", email="two@legacy.test", password=PASSWORD, stdout=io.StringIO())
        Company.objects.create(name="Weak Co", slug="weak")
        with self.assertRaises(CommandError):  # weak password: no account is made
            call_command("create_owner", company="weak", email="x@weak.test", password="12345", stdout=io.StringIO())
        self.assertFalse(User.objects.filter(email="x@weak.test").exists())

    def test_database_screens_are_staff_only(self):
        c = APIClient()
        c.force_login(self.owner)  # the /admin screens keep Django's own session
        self.assertNotEqual(c.get("/admin/core/user/").status_code, 200)
        call_command("grant_staff", "owner@avaibe.com", stdout=io.StringIO())
        self.assertTrue(User.objects.get(id=self.owner.id).is_staff)
        c.force_login(User.objects.get(id=self.owner.id))
        self.assertEqual(c.get("/admin/core/user/").status_code, 200)


class PasswordAndTokenTests(AuthTestCase):
    def test_sign_in_sets_two_httponly_cookies(self):
        c, r = self.login("ADMIN@avaibe.com ", PASSWORD)
        self.assertEqual(r.status_code, 200)
        access, refresh = r.cookies[ACCESS_COOKIE], r.cookies[REFRESH_COOKIE]
        self.assertTrue(access["httponly"] and refresh["httponly"])
        self.assertEqual(refresh["path"], "/api/auth/")  # the refresh token only goes to the sign-in endpoints
        self.assertEqual(c.get("/api/auth/me").json()["user"]["company"], {"id": self.company.id, "name": "AVAIBE"})
        self.assertEqual(c.get("/api/accounts").status_code, 200)

    def test_wrong_password_and_unknown_email_look_the_same_then_lock(self):
        _, wrong = self.login("admin@avaibe.com", "nope")
        _, unknown = self.login("nobody@avaibe.com", "nope")
        self.assertEqual((wrong.status_code, unknown.status_code), (401, 401))
        self.assertEqual(wrong.json(), unknown.json())
        for _ in range(4):
            self.login("admin@avaibe.com", "nope")
        _, locked = self.login("admin@avaibe.com", PASSWORD)  # right password, but locked for now
        self.assertEqual(locked.status_code, 429)

    @override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.Argon2PasswordHasher"])
    def test_passwords_are_stored_as_argon2id_hashes(self):
        u = User.objects.create_user("hash@avaibe.com", PASSWORD, company=self.company)
        self.assertTrue(u.password.startswith("argon2$argon2id$"))
        self.assertNotIn(PASSWORD, u.password)
        self.assertTrue(u.check_password(PASSWORD))

    def test_refresh_rotates_and_a_reused_token_signs_the_session_out(self):
        c, r = self.login("admin@avaibe.com", PASSWORD)
        first = r.cookies[REFRESH_COOKIE].value
        r2 = c.post("/api/auth/refresh")
        self.assertEqual(r2.status_code, 200)
        self.assertNotEqual(r2.cookies[REFRESH_COOKIE].value, first)
        self.assertEqual(RefreshToken.objects.filter(used_at__isnull=True).count(), 1)
        self.assertFalse(RefreshToken.objects.filter(token_hash=first).exists())  # stored as a hash, never as is

        thief = APIClient()
        thief.cookies[REFRESH_COOKIE] = first
        with mock.patch("core.services.auth.tokens.REUSE_GRACE", timedelta(0)):
            self.assertEqual(thief.post("/api/auth/refresh").status_code, 401)
        self.assertEqual(AuthSession.objects.get().revoked_reason, "token_reuse")
        self.assertEqual(c.get("/api/accounts").status_code, 401)  # the real browser is signed out too

    def test_two_tabs_refreshing_at_once_are_not_treated_as_theft(self):
        c, r = self.login("admin@avaibe.com", PASSWORD)
        first = r.cookies[REFRESH_COOKIE].value
        c.post("/api/auth/refresh")
        other_tab = APIClient()
        other_tab.cookies[REFRESH_COOKIE] = first
        self.assertEqual(other_tab.post("/api/auth/refresh").status_code, 200)
        self.assertIsNone(AuthSession.objects.get().revoked_at)

    def test_sign_out_ends_the_session_at_once(self):
        c, _ = self.login("admin@avaibe.com", PASSWORD)
        token = c.cookies[ACCESS_COOKIE].value
        self.assertEqual(c.post("/api/auth/logout").status_code, 200)
        replay = APIClient()
        replay.cookies[ACCESS_COOKIE] = token  # a copy of the (still unexpired) access token
        self.assertEqual(replay.get("/api/accounts").status_code, 401)

    def test_turning_someone_off_ends_their_access_at_once(self):
        v = self.as_user(self.admin2)
        self.assertEqual(v.get("/api/accounts").status_code, 200)
        User.objects.filter(id=self.admin2.id).update(is_active=False)  # staff, in the database screens
        self.assertEqual(v.get("/api/accounts").status_code, 401)

    def test_forged_or_expired_access_tokens_are_refused(self):
        s = AuthSession.objects.create(user=self.admin, method="password", expires_at=now_utc() + timedelta(days=1))
        claims = {"sub": str(self.admin.id), "sid": str(s.id), "typ": "access", "iss": "avaibe", "iat": now_utc()}
        for token in (
            jwt.encode({**claims, "exp": now_utc() + timedelta(minutes=5)}, "someone-elses-key", algorithm="HS256"),
            jwt.encode({**claims, "exp": now_utc() - timedelta(minutes=1)}, jwt_signing_key(), algorithm="HS256"),
            "not-a-token",
        ):
            c = APIClient()
            c.cookies[ACCESS_COOKIE] = token
            self.assertEqual(c.get("/api/accounts").status_code, 401)

    def test_writes_need_the_csrf_header(self):
        c = APIClient(enforce_csrf_checks=True)
        self.assertEqual(c.post("/api/auth/login", {"email": "admin@avaibe.com", "password": PASSWORD}, format="json").status_code, 403)
        c.get("/api/auth/me")  # hands out the csrftoken cookie
        csrf = c.cookies["csrftoken"].value
        r = c.post("/api/auth/login", {"email": "admin@avaibe.com", "password": PASSWORD}, format="json", HTTP_X_CSRFTOKEN=csrf)
        self.assertEqual(r.status_code, 200)

    def test_change_password_signs_out_other_devices(self):
        laptop, _ = self.login("admin@avaibe.com", PASSWORD)
        phone, _ = self.login("admin@avaibe.com", PASSWORD)
        r = laptop.post("/api/auth/password", {"current": PASSWORD, "new": "short"}, format="json")
        self.assertEqual(r.status_code, 400)  # too short / too weak
        r = laptop.post("/api/auth/password", {"current": PASSWORD, "new": "river-copper-77-orbit"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(laptop.get("/api/accounts").status_code, 200)
        self.assertEqual(phone.get("/api/accounts").status_code, 401)


class InvitationTests(AuthTestCase):
    def test_invite_then_sign_up(self):
        link = self.as_user(self.owner).post("/api/team", {"email": "Sara@avaibe.com"}, format="json").json()
        token = link["token"]
        self.assertFalse(Invitation.objects.filter(token_hash=token).exists())  # only the hash is stored

        c = APIClient()
        info = c.get(f"/api/auth/invitation?token={token}").json()
        self.assertEqual(info, {"email": "sara@avaibe.com", "company": "AVAIBE"})
        weak = c.post("/api/auth/signup", {**DETAILS, "token": token, "password": "12345678"}, format="json")
        self.assertEqual(weak.status_code, 400)
        r = c.post("/api/auth/signup", {**DETAILS, "token": token, "password": PASSWORD}, format="json")
        self.assertEqual(r.status_code, 201)
        u = User.objects.get(email="sara@avaibe.com")
        self.assertEqual((u.role, u.company_id, u.created_by_id), ("admin", self.company.id, self.owner.id))
        self.assertEqual((u.name, u.phone, str(u.date_of_birth), u.gender), ("Sara Khan", "+971501234567", "1994-03-21", "female"))
        self.assertEqual(c.get("/api/auth/me").json()["user"]["email"], "sara@avaibe.com")  # signed in straight away
        again = APIClient().post("/api/auth/signup", {**DETAILS, "token": token, "password": PASSWORD}, format="json")
        self.assertEqual(again.status_code, 410)  # one use only

    def test_a_new_link_replaces_the_old_one_and_expired_links_fail(self):
        a = self.as_user(self.owner)
        first = a.post("/api/team", {"email": "sam@avaibe.com"}, format="json").json()
        second = a.post(f"/api/team/invitations/{first['id']}/renew").json()
        c = APIClient()
        self.assertEqual(c.get(f"/api/auth/invitation?token={first['token']}").status_code, 404)
        self.assertEqual(c.get(f"/api/auth/invitation?token={second['token']}").status_code, 200)
        Invitation.objects.update(expires_at=now_utc() - timedelta(minutes=1))
        self.assertEqual(c.get(f"/api/auth/invitation?token={second['token']}").status_code, 410)


class SetupDetailTests(AuthTestCase):
    """Setting names and usage are for the super admin; admins get a plain message."""

    def test_ai_not_configured_message_depends_on_role(self):
        body = {"account_id": self.acc.id, "format": "text", "caption": "Hi"}
        with mock.patch("core.integrations.claude.configured", return_value=False):
            admin = self.as_user(self.admin).post("/api/ai/post-assist", body, format="json").json()["detail"]
            owner = self.as_user(self.owner).post("/api/ai/post-assist", body, format="json").json()["detail"]
        self.assertNotIn("ANTHROPIC_API_KEY", admin)
        self.assertIn("not set up on this server", admin)
        self.assertIn("ANTHROPIC_API_KEY", owner)

    def test_claude_status_hides_key_hint_and_usage_from_admins(self):
        with mock.patch("core.api.views.settings.ANTHROPIC_API_KEY", "sk-test-abcdefgh"):
            admin = self.as_user(self.admin).get("/api/settings/claude").json()
            owner = self.as_user(self.owner).get("/api/settings/claude").json()
        self.assertIsNone(admin["key_hint"])
        self.assertIsNone(admin["usage"])
        self.assertIn("daily_limit_per_account", admin)
        self.assertEqual(owner["key_hint"], "…efgh")
        self.assertIsNotNone(owner["usage"])


class SessionListTests(AuthTestCase):
    """Your signed-in devices: listed, and you can sign one (or all others) out. Never someone else's."""

    WINDOWS_CHROME = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
    IPHONE_SAFARI = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1"

    def test_device_names(self):
        from core.services.auth.sessions import describe_device

        self.assertEqual(describe_device(self.WINDOWS_CHROME), "Chrome on Windows")
        self.assertEqual(describe_device(self.IPHONE_SAFARI), "Safari on iPhone")
        self.assertEqual(describe_device(self.WINDOWS_CHROME.replace("Safari/537.36", "Safari/537.36 Edg/130.0")), "Edge on Windows")
        self.assertEqual(describe_device(""), "Unknown device")

    def test_list_marks_this_device_and_signs_out_another(self):
        from core.services.auth import tokens

        phone = tokens.start_session(User.objects.get(id=self.admin.id), "password", self.IPHONE_SAFARI)
        c = self.as_user(self.admin)
        rows = c.get("/api/auth/sessions").json()
        self.assertEqual(len(rows), 2)
        self.assertEqual(sum(r["current"] for r in rows), 1)
        self.assertIn("Safari on iPhone", [r["device"] for r in rows])
        current = next(r["id"] for r in rows if r["current"])
        self.assertEqual(c.delete(f"/api/auth/sessions/{current}").status_code, 400)  # use Sign out for this one
        self.assertEqual(c.delete(f"/api/auth/sessions/{phone.session.id}").status_code, 204)
        self.assertIsNotNone(AuthSession.objects.get(id=phone.session.id).revoked_at)
        self.assertEqual(len(c.get("/api/auth/sessions").json()), 1)

    def test_cannot_touch_another_persons_session(self):
        from core.services.auth import tokens

        theirs = tokens.start_session(User.objects.get(id=self.admin2.id), "password", "")
        c = self.as_user(self.admin)
        self.assertEqual(c.delete(f"/api/auth/sessions/{theirs.session.id}").status_code, 404)
        self.assertEqual(c.delete("/api/auth/sessions/not-a-uuid").status_code, 404)
        self.assertIsNone(AuthSession.objects.get(id=theirs.session.id).revoked_at)

    def test_sign_out_all_other_devices(self):
        from core.services.auth import tokens

        user = User.objects.get(id=self.admin.id)
        for _ in range(2):
            tokens.start_session(user, "password", "")
        c = self.as_user(self.admin)
        self.assertEqual(c.post("/api/auth/sessions/sign-out-others").json()["signed_out"], 2)
        rows = c.get("/api/auth/sessions").json()
        self.assertEqual([r["current"] for r in rows], [True])


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", EMAIL_HOST="smtp.test.invalid", DEFAULT_FROM_EMAIL="AVAIBE <no-reply@test.invalid>"
)
class InvitationEmailTests(AuthTestCase):
    """With a mail server set, inviting someone emails them the link; without one, or if sending fails, the
    invitation still works and the link is shown to copy."""

    def invite(self, email="new.editor@school.test"):
        return self.as_user(self.owner).post("/api/team", {"email": email}, format="json")

    def test_invitation_is_emailed(self):
        from django.core import mail

        res = self.invite()
        self.assertEqual(res.status_code, 201)
        body = res.json()
        self.assertTrue(body["email_sent"])
        self.assertIsNotNone(body["emailed_at"])
        self.assertEqual(len(mail.outbox), 1)
        msg = mail.outbox[0]
        self.assertEqual(msg.to, ["new.editor@school.test"])
        self.assertEqual(msg.subject, "Invitation to join AVAIBE")
        self.assertIn(body["link"], msg.body)
        self.assertIn(body["link"], msg.alternatives[0][0])
        self.assertTrue(self.as_user(self.admin).get("/api/team").json()["email_enabled"])

    def test_renewing_sends_the_new_link(self):
        from django.core import mail

        inv_id = self.invite().json()["id"]
        renewed = self.as_user(self.owner).post(f"/api/team/invitations/{inv_id}/renew").json()
        self.assertTrue(renewed["email_sent"])
        self.assertEqual(len(mail.outbox), 2)
        self.assertIn(renewed["link"], mail.outbox[1].body)

    def test_failed_send_keeps_the_invitation(self):
        with mock.patch("django.core.mail.EmailMultiAlternatives.send", side_effect=OSError("connection refused")):
            res = self.invite()
        self.assertEqual(res.status_code, 201)
        self.assertFalse(res.json()["email_sent"])
        self.assertIsNone(res.json()["emailed_at"])
        self.assertTrue(Invitation.objects.filter(email="new.editor@school.test", revoked_at__isnull=True).exists())

    @override_settings(EMAIL_HOST="")
    def test_no_mail_server_means_link_only(self):
        from django.core import mail

        res = self.invite()
        self.assertFalse(res.json()["email_sent"])
        self.assertEqual(len(mail.outbox), 0)
        self.assertFalse(self.as_user(self.admin).get("/api/team").json()["email_enabled"])


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", EMAIL_HOST="smtp.test.invalid", DEFAULT_FROM_EMAIL="AVAIBE <no-reply@test.invalid>"
)
class PasswordResetTests(AuthTestCase):
    """Forgot password: an emailed single-use link, no hint whether an account exists, everyone signed out after."""

    NEW = "harbour-copper-58-dune"

    def setUp(self):
        super().setUp()
        now = mock.patch("core.services.auth.resets._in_background", side_effect=lambda fn: fn())
        now.start()
        self.addCleanup(now.stop)

    def ask(self, email):
        return APIClient().post("/api/auth/password-reset/request", {"email": email}, format="json")

    def token_from_email(self):
        from django.core import mail

        return mail.outbox[-1].body.split("token=")[1].split()[0]

    def test_same_reply_for_known_and_unknown_emails(self):
        from django.core import mail

        known, unknown = self.ask("admin@avaibe.com"), self.ask("nobody@avaibe.com")
        self.assertEqual((known.status_code, known.json()), (unknown.status_code, unknown.json()))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["admin@avaibe.com"])
        self.assertEqual(mail.outbox[0].subject, "Reset your password")

    def test_reset_sets_password_signs_everyone_out_and_signs_in(self):
        from core.services.auth import tokens

        other = tokens.start_session(User.objects.get(id=self.admin.id), "password", "")
        self.ask("admin@avaibe.com")
        raw = self.token_from_email()
        c = APIClient()
        self.assertEqual(c.get(f"/api/auth/password-reset/check?token={raw}").json()["email"], "admin@avaibe.com")
        res = c.post("/api/auth/password-reset", {"token": raw, "password": self.NEW}, format="json")
        self.assertEqual(res.status_code, 200)
        self.assertIn(ACCESS_COOKIE, res.cookies)
        self.assertIsNotNone(AuthSession.objects.get(id=other.session.id).revoked_at)
        self.assertEqual(self.login("admin@avaibe.com", self.NEW)[1].status_code, 200)
        # Single use
        again = APIClient().post("/api/auth/password-reset", {"token": raw, "password": "another-pass-77-river"}, format="json")
        self.assertEqual(again.status_code, 410)

    def test_weak_password_keeps_the_link_usable(self):
        self.ask("admin@avaibe.com")
        raw = self.token_from_email()
        self.assertEqual(APIClient().post("/api/auth/password-reset", {"token": raw, "password": "12345"}, format="json").status_code, 400)
        self.assertEqual(APIClient().get(f"/api/auth/password-reset/check?token={raw}").status_code, 200)

    def test_newer_link_replaces_older_and_hourly_limit(self):
        from django.core import mail

        self.ask("admin@avaibe.com")
        first = self.token_from_email()
        self.ask("admin@avaibe.com")
        self.assertEqual(APIClient().get(f"/api/auth/password-reset/check?token={first}").status_code, 410)
        self.ask("admin@avaibe.com")
        self.ask("admin@avaibe.com")  # fourth in an hour: silently not sent
        self.assertEqual(len(mail.outbox), 3)

    def test_expired_link_and_deactivated_person(self):
        from core.models import PasswordReset

        self.ask("admin@avaibe.com")
        raw = self.token_from_email()
        PasswordReset.objects.update(expires_at=now_utc() - timedelta(minutes=1))
        self.assertEqual(APIClient().get(f"/api/auth/password-reset/check?token={raw}").status_code, 410)
        User.objects.filter(id=self.admin2.id).update(is_active=False)
        from django.core import mail

        before = len(mail.outbox)
        self.ask("admin2@avaibe.com")
        self.assertEqual(len(mail.outbox), before)

    @override_settings(EMAIL_HOST="")
    def test_unavailable_without_a_mail_server(self):
        self.assertEqual(self.ask("admin@avaibe.com").status_code, 400)
        self.assertFalse(APIClient().get("/api/auth/me").json()["methods"]["password_reset"])


class IpLimitTests(AuthTestCase):
    """Limits per network catch one source trying many accounts, which the per-email lockout can't see."""

    def fail_from(self, ip, n, start=0):
        for i in range(start, start + n):
            c = APIClient(REMOTE_ADDR=ip)
            c.post("/api/auth/login", {"email": f"person{i}@avaibe.com", "password": "Welcome2026!"}, format="json")

    def test_many_accounts_from_one_network_are_blocked(self):
        with mock.patch.dict("core.services.auth.ratelimit.LIMITS", {"signin_failed": (3, timedelta(minutes=15)), "reset_requested": (10, timedelta(hours=1))}):
            self.fail_from("203.0.113.7", 3)
            blocked = APIClient(REMOTE_ADDR="203.0.113.7").post("/api/auth/login", {"email": "admin@avaibe.com", "password": PASSWORD}, format="json")
            self.assertEqual(blocked.status_code, 429)
            self.assertIn("this network", blocked.json()["detail"])
            # Another network is unaffected, and the account itself was never locked
            ok = APIClient(REMOTE_ADDR="198.51.100.9").post("/api/auth/login", {"email": "admin@avaibe.com", "password": PASSWORD}, format="json")
            self.assertEqual(ok.status_code, 200)

    def test_the_address_is_not_stored(self):
        from core.models import RateEvent

        self.fail_from("203.0.113.7", 1)
        row = RateEvent.objects.get(kind="signin_failed")
        self.assertNotIn("203.0.113.7", row.key_hash)
        self.assertEqual(len(row.key_hash), 64)
        self.assertNotIn("@", RateEvent.objects.get(kind="signin_failed_email").key_hash)  # the email is hashed too

    @override_settings(EMAIL_HOST="smtp.test.invalid", DEFAULT_FROM_EMAIL="x@test.invalid", EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_reset_requests_limited_per_network(self):
        with mock.patch("core.services.auth.resets._in_background", side_effect=lambda fn: fn()), mock.patch(
            "core.services.auth.ratelimit.LIMITS", {"signin_failed": (20, timedelta(minutes=15)), "reset_requested": (2, timedelta(hours=1))}
        ):
            c = APIClient(REMOTE_ADDR="203.0.113.7")
            codes = [c.post("/api/auth/password-reset/request", {"email": f"p{i}@avaibe.com"}, format="json").status_code for i in range(3)]
            self.assertEqual(codes, [200, 200, 429])

    def test_client_ip_behind_a_proxy(self):
        from django.test import RequestFactory

        from core.auth import client_ip as mod

        req = RequestFactory().get("/", REMOTE_ADDR="10.0.0.1", HTTP_X_FORWARDED_FOR="1.1.1.1, 203.0.113.7")
        with mock.patch.object(mod, "TRUSTED_PROXY_COUNT", 0):
            self.assertEqual(mod.client_ip(req), "10.0.0.1")  # no proxy configured: the direct address
        with mock.patch.object(mod, "TRUSTED_PROXY_COUNT", 1):
            self.assertEqual(mod.client_ip(req), "203.0.113.7")  # the entry the proxy added, not the visitor's own claim
        bare = RequestFactory().get("/", REMOTE_ADDR="10.0.0.1")
        with mock.patch.object(mod, "TRUSTED_PROXY_COUNT", 1):
            self.assertEqual(mod.client_ip(bare), "10.0.0.1")  # header missing: fall back rather than fail


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", EMAIL_HOST="smtp.test.invalid", DEFAULT_FROM_EMAIL="AVAIBE <no-reply@test.invalid>"
)
class SelfSignupTests(AuthTestCase):
    """Create an account: page 1 is personal details, confirmed by email; the company comes after (or never)."""

    NEW = {**DETAILS, "email": "Sara@NewSchool.test", "password": "harbour-copper-58-dune"}

    def setUp(self):
        super().setUp()
        for target in ("core.services.auth.signups._in_background", "core.services.auth.resets._in_background"):
            now = mock.patch(target, side_effect=lambda fn: fn())
            now.start()
            self.addCleanup(now.stop)

    def register(self, **kw):
        return APIClient().post("/api/auth/register", {**self.NEW, **kw}, format="json")

    def token_from_email(self):
        from django.core import mail

        return mail.outbox[-1].body.split("token=")[1].split()[0]

    def signed_up(self):
        """A confirmed sign-up: the signed-in client and the new user (no company yet)."""
        self.register()
        c = APIClient()
        c.post("/api/auth/register/confirm", {"token": self.token_from_email()}, format="json")
        return c, User.objects.get(email="sara@newschool.test")

    def test_sign_up_confirm_creates_the_person_without_a_company(self):
        from django.core import mail

        self.assertTrue(APIClient().get("/api/auth/me").json()["methods"]["signup"])
        res = self.register()
        self.assertEqual(res.status_code, 200)
        self.assertNotIn("dev_link", res.json())  # never outside local development
        self.assertFalse(User.objects.filter(email="sara@newschool.test").exists())  # not until confirmed
        self.assertEqual(mail.outbox[-1].to, ["sara@newschool.test"])
        raw = self.token_from_email()

        c = APIClient()
        done = c.post("/api/auth/register/confirm", {"token": raw}, format="json")
        self.assertEqual(done.status_code, 201)
        self.assertIn(ACCESS_COOKIE, done.cookies)
        user = User.objects.get(email="sara@newschool.test")
        self.assertEqual((user.first_name, user.last_name, user.name, str(user.date_of_birth)), ("Sara", "Khan", "Sara Khan", "1994-03-21"))
        self.assertEqual((user.gender, user.phone, user.company_id, user.role, user.created_by_id), ("female", "+971501234567", None, None, user.id))
        self.assertNotIn(self.NEW["password"], user.password)  # stored as a hash
        self.assertTrue(user.check_password(self.NEW["password"]))
        me = c.get("/api/auth/me").json()
        self.assertEqual((me["user"]["email"], me["user"]["role"], me["user"]["company"]), ("sara@newschool.test", None, None))
        self.assertIsNone(me["default_account_id"])
        # The sign-up request keeps no personal details once confirmed
        from core.models import SignupRequest

        row = SignupRequest.objects.get(email="sara@newschool.test")
        self.assertEqual((row.password_hash, row.first_name, row.phone, row.date_of_birth), ("", "", "", None))
        self.assertEqual(self.login("sara@newschool.test", self.NEW["password"])[1].status_code, 200)
        self.assertEqual(APIClient().post("/api/auth/register/confirm", {"token": raw}, format="json").status_code, 409)  # already used: sign in instead

    def test_without_a_company_only_setup_is_reachable(self):
        c, _ = self.signed_up()
        self.assertEqual(c.get("/api/accounts").json(), [])
        self.assertEqual(c.get("/api/company").status_code, 404)
        for path in ("/api/team", "/api/settings", f"/api/accounts/{self.acc.id}/page-daily", "/api/posts"):
            self.assertEqual(c.get(path).status_code, 403, path)
        self.assertEqual(c.get("/api/auth/sessions").status_code, 200)  # their own sign-in details still work

    def test_adding_the_company_later_makes_them_its_super_admin(self):
        c, user = self.signed_up()
        r = c.post("/api/company", {"name": "New School", "industry": "Education"}, format="json")
        self.assertEqual(r.status_code, 201)
        company = Company.objects.get(name="New School")
        self.assertEqual((company.super_admin_id, company.created_by_id), (user.id, user.id))
        me = c.get("/api/auth/me").json()["user"]
        self.assertEqual((me["role"], me["company"]["name"]), ("superadmin", "New School"))
        self.assertEqual(c.get("/api/team").json()["super_admin_id"], user.id)
        self.assertEqual(c.post("/api/company", {"name": "Second Co"}, format="json").status_code, 409)  # one per person

    def test_linkedin_page_given_with_the_company_becomes_its_first_page(self):
        c, _ = self.signed_up()
        bad = c.post("/api/company", {"name": "New School", "linkedin_url": "https://www.linkedin.com/in/sara"}, format="json")
        self.assertEqual(bad.status_code, 422)  # a personal profile, not a company page
        r = c.post("/api/company", {"name": "New School", "linkedin_url": "linkedin.com/company/new-school", "country": "SA"}, format="json")
        self.assertEqual(r.status_code, 201)
        pages = c.get("/api/accounts").json()
        self.assertEqual([(p["name"], p["kind"], p["linkedin_url"]) for p in pages], [("New School", "company", "https://www.linkedin.com/company/new-school/")])
        company = Company.objects.get(name="New School")
        self.assertEqual((company.default_account_id, company.country), (pages[0]["id"], "SA"))

    def test_invited_after_skipping_accepts_in_the_app(self):
        c, user = self.signed_up()
        inv = self.as_user(self.owner).post("/api/team", {"email": "sara@newschool.test"}, format="json")
        self.assertEqual(inv.status_code, 201)
        waiting = c.get("/api/auth/me").json()["invitations"]
        self.assertEqual([i["company"] for i in waiting], ["AVAIBE"])
        self.assertEqual(APIClient().post("/api/auth/signup", {**DETAILS, "token": inv.json()["token"], "password": PASSWORD}, format="json").status_code, 409)
        self.assertEqual(c.post(f"/api/auth/invitations/{waiting[0]['id']}/accept").status_code, 200)
        user.refresh_from_db()
        self.assertEqual((user.company_id, user.role), (self.company.id, "admin"))
        self.assertIn(self.acc.id, [a["id"] for a in c.get("/api/accounts").json()])
        # someone already in a company can't be invited elsewhere
        self.assertEqual(self.as_user(self.owner).post("/api/team", {"email": "admin@avaibe.com"}, format="json").status_code, 409)

    def test_personal_details_are_checked(self):
        self.assertEqual(self.register(phone="050 123 4567").status_code, 422)  # no country code
        self.assertEqual(self.register(date_of_birth="2015-01-01").status_code, 422)  # too young
        self.assertEqual(self.register(date_of_birth="2999-01-01").status_code, 422)
        self.assertEqual(self.register(gender="other").status_code, 422)
        self.assertEqual(self.register(first_name="  ").status_code, 422)
        self.assertEqual(self.register(gender="custom", gender_custom="Non-binary").status_code, 200)

    def test_existing_email_gets_same_reply_and_a_notice_not_an_account(self):
        from django.core import mail

        known, unknown = self.register(email="admin@avaibe.com"), self.register(email="nobody@elsewhere.test")
        self.assertEqual(known.status_code, unknown.status_code)
        self.assertEqual(set(known.json()), set(unknown.json()))
        notice = [m for m in mail.outbox if m.to == ["admin@avaibe.com"]][0]
        self.assertIn("already have", notice.subject)
        self.assertNotIn("token=", notice.body)
        self.assertEqual(User.objects.filter(email="admin@avaibe.com").count(), 1)

    def test_weak_password_and_bad_email_are_refused(self):
        self.assertEqual(self.register(password="12345").status_code, 400)
        self.assertEqual(self.register(password="abcdefgh").status_code, 400)  # no number
        self.assertEqual(self.register(password="12345678").status_code, 400)  # no letter
        self.assertEqual(self.register(password="Sara@NewSchool.test1").status_code, 400)  # like the email
        self.assertEqual(self.register(email="not-an-email").status_code, 422)
        from core.models import SignupRequest

        self.assertFalse(SignupRequest.objects.exists())
        self.assertEqual(self.register(password="sunset42").status_code, 200)  # 8 characters, a letter and a number

    def test_newer_link_replaces_older_expiry_and_hourly_limit(self):
        from django.core import mail

        from core.models import SignupRequest

        self.register()
        first = self.token_from_email()
        self.register()
        second = self.token_from_email()
        self.assertEqual(APIClient().post("/api/auth/register/confirm", {"token": first}, format="json").status_code, 410)
        self.register()
        self.register()  # fourth in an hour: silently not sent
        self.assertEqual(len(mail.outbox), 3)
        SignupRequest.objects.update(expires_at=now_utc() - timedelta(minutes=1))
        self.assertEqual(APIClient().post("/api/auth/register/confirm", {"token": second}, format="json").status_code, 410)
        self.assertFalse(User.objects.filter(email="sara@newschool.test").exists())

    def test_can_be_switched_off(self):
        with mock.patch.dict("os.environ", {"SIGNUP_ENABLED": "false"}):
            self.assertFalse(APIClient().get("/api/auth/me").json()["methods"]["signup"])
            self.assertEqual(self.register().status_code, 403)

    def test_sign_ups_limited_per_network(self):
        limits = {"signin_failed": (20, timedelta(minutes=15)), "reset_requested": (10, timedelta(hours=1)), "signup_requested": (2, timedelta(hours=1))}
        with mock.patch.dict("core.services.auth.ratelimit.LIMITS", limits):
            c = APIClient(REMOTE_ADDR="203.0.113.7")
            codes = [c.post("/api/auth/register", {**self.NEW, "email": f"p{i}@x.test"}, format="json").status_code for i in range(3)]
            self.assertEqual(codes, [200, 200, 429])

    @override_settings(EMAIL_HOST="", DEBUG=True)
    def test_local_development_shows_the_links_instead_of_emailing(self):
        res = self.register()
        self.assertIn("/verify-email?token=", res.json()["dev_link"])
        reset = APIClient().post("/api/auth/password-reset/request", {"email": "admin@avaibe.com"}, format="json")
        self.assertIn("/reset-password?token=", reset.json()["dev_link"])
        self.assertTrue(APIClient().get("/api/auth/me").json()["methods"]["password_reset"])

    @override_settings(EMAIL_HOST="")
    def test_needs_a_mail_server_outside_local_development(self):
        self.assertEqual(self.register().status_code, 400)


class DeleteAccountTests(AuthTestCase):
    """Profile → Delete account: an admin removes only themselves; the super admin removes the whole company."""

    def test_admin_deletes_only_their_own_account(self):
        from core.models import Post

        Post.objects.create(account=self.acc, caption="Kept", format="text", published_at=now_utc())
        c, _ = self.login("admin@avaibe.com", PASSWORD)
        self.assertEqual(c.post("/api/auth/account/delete", {"password": "wrong-pass-1"}, format="json").status_code, 400)
        r = c.post("/api/auth/account/delete", {"password": PASSWORD}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["company_deleted"], None)
        self.assertFalse(User.objects.filter(email="admin@avaibe.com").exists())
        self.assertEqual(c.get("/api/accounts").status_code, 401)  # signed out
        # The company and its work stay
        self.assertTrue(Company.objects.filter(id=self.company.id).exists())
        self.assertTrue(Post.objects.filter(caption="Kept").exists())

    def test_deleting_an_account_leaves_no_sign_up_record_or_counters(self):
        from core.models import RateEvent, SignupRequest

        SignupRequest.objects.create(email="admin@avaibe.com", password_hash="", token_hash="x" * 64, expires_at=now_utc(), confirmed_at=now_utc())
        self.login("admin@avaibe.com", "wrong-pass-1")
        self.assertTrue(RateEvent.objects.filter(kind="signin_failed_email").exists())
        c, _ = self.login("admin@avaibe.com", PASSWORD)
        self.assertEqual(c.post("/api/auth/account/delete", {"password": PASSWORD}, format="json").status_code, 200)
        self.assertFalse(SignupRequest.objects.filter(email="admin@avaibe.com").exists())
        self.assertFalse(RateEvent.objects.filter(kind="signin_failed_email").exists())

    def test_default_page_must_be_a_shown_company_page(self):
        founder = Account.objects.create(name="Founder", kind="founder", company=self.company)
        o = self.as_user(self.owner)
        self.assertEqual(o.put("/api/company", {"default_account_id": founder.id}, format="json").status_code, 404)
        r = o.put("/api/company", {"default_account_id": self.acc.id}, format="json")
        self.assertEqual((r.status_code, r.json()["default_account_id"]), (200, self.acc.id))

    def test_super_admin_deletes_the_whole_company(self):
        from core.models import KnowledgeSource, Post

        Post.objects.create(account=self.acc, caption="Gone", format="text", published_at=now_utc())
        KnowledgeSource.objects.create(title="x", content="y", chars=1, company=self.company)
        other = Company.objects.create(name="Elsewhere", slug="elsewhere")
        other_acc = Account.objects.create(name="Other page", kind="company", company=other)
        colleague = self.as_user(self.admin2)
        c, _ = self.login("owner@avaibe.com", PASSWORD)

        self.assertEqual(c.post("/api/auth/account/delete", {"password": PASSWORD}, format="json").status_code, 400)  # company name missing
        self.assertEqual(c.post("/api/auth/account/delete", {"password": PASSWORD, "company_name": "Avaibe Ltd"}, format="json").status_code, 400)
        r = c.post("/api/auth/account/delete", {"password": PASSWORD, "company_name": "avaibe"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual((r.json()["company_deleted"], r.json()["members_removed"]), ("AVAIBE", 2))

        self.assertFalse(User.objects.filter(email="owner@avaibe.com").exists())
        self.assertFalse(Company.objects.filter(id=self.company.id).exists())
        self.assertFalse(Account.objects.filter(id=self.acc.id).exists())
        self.assertFalse(Post.objects.filter(caption="Gone").exists())
        self.assertFalse(KnowledgeSource.objects.filter(company_id=self.company.id).exists())
        # The other members keep their accounts, without a company, and are signed out
        self.assertEqual(User.objects.get(id=self.admin2.id).company_id, None)
        self.assertEqual(colleague.get("/api/accounts").status_code, 401)
        # Another company is untouched
        self.assertTrue(Account.objects.filter(id=other_acc.id).exists())


class ReviewFixTests(AuthTestCase):
    """Fixes from the pre-deployment review."""

    def test_admin_login_has_the_same_lockout_and_is_staff_only(self):
        User.objects.filter(id=self.owner.id).update(is_staff=True)
        c = APIClient()
        self.assertEqual(c.post("/admin/login/", {"username": "admin@avaibe.com", "password": PASSWORD}).status_code, 200)  # not staff: form again
        for _ in range(5):
            c.post("/admin/login/", {"username": "owner@avaibe.com", "password": "wrong-pass-1"})
        r = c.post("/admin/login/", {"username": "owner@avaibe.com", "password": PASSWORD})
        self.assertEqual(r.status_code, 200)  # locked: the right password is refused for now
        self.assertEqual(self.login("owner@avaibe.com", PASSWORD)[1].status_code, 429)  # the same lock as the app
        from core.models import RateEvent

        self.assertNotIn("owner@avaibe.com", str(list(RateEvent.objects.values_list("key_hash", flat=True))))  # hashed
        RateEvent.objects.all().delete()
        r = c.post("/admin/login/", {"username": "owner@avaibe.com", "password": PASSWORD})
        self.assertEqual(r.status_code, 302)  # staff, right password: in

    def test_company_names_can_repeat(self):
        u = User.objects.create_user("x@other.test", PASSWORD)
        c = sign_in(APIClient(), u)
        self.assertEqual(c.post("/api/company", {"name": "AVAIBE"}, format="json").status_code, 201)
        self.assertEqual(Company.objects.filter(name__iexact="avaibe").count(), 2)

    def test_no_company_means_no_page_to_open(self):
        u = User.objects.create_user("y@other.test", PASSWORD)
        c = sign_in(APIClient(), u)
        self.assertIsNone(c.get("/api/auth/me").json()["default_account_id"])
        self.assertEqual(c.get("/api/accounts").json(), [])

    def test_deleting_the_company_removes_uploaded_files(self):
        from core.conf import UPLOAD_DIR
        from core.models import PlannedPost

        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        files = ["review-test-image.png", "review-test-deck.pdf"]
        for f in files:
            (UPLOAD_DIR / f).write_bytes(b"x")
        PlannedPost.objects.create(account=self.acc, caption="x", image_file=files[0], media_file=files[1])
        c, _ = self.login("owner@avaibe.com", PASSWORD)
        self.assertEqual(c.post("/api/auth/account/delete", {"password": PASSWORD, "company_name": "AVAIBE"}, format="json").status_code, 200)
        self.assertEqual([f for f in files if (UPLOAD_DIR / f).exists()], [])


class HealthTests(AuthTestCase):
    def test_whoami_shows_the_callers_own_address_as_the_app_sees_it(self):
        from core.auth import client_ip as mod

        c = APIClient(REMOTE_ADDR="10.0.0.1", HTTP_X_FORWARDED_FOR="203.0.113.7, 76.76.21.21")
        self.assertNotIn("your_ip", c.get("/api/health").json())
        with mock.patch.object(mod, "TRUSTED_PROXY_COUNT", 2):
            self.assertEqual(c.get("/api/health?whoami=1").json()["your_ip"], "203.0.113.7")

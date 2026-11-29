"""Deleting your own account (and, for the owner, the company)."""



from core.common.timeutil import now_utc
from core.models import Account, Company, User
from core.tests.auth_base import PASSWORD, AuthTestCase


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

"""Post now: the app posts a planned post on the company page through LinkedIn's Posts API (a fake here,
httpx.MockTransport), then tracks it in Data under the draft's ID."""

import json
import os
import tempfile
from pathlib import Path
from unittest import mock

import httpx
from cryptography.fernet import Fernet
from django.test import TestCase
from rest_framework.test import APIClient

from apps.linkedin_connect.services import connection as li
from apps.publishing.services import text_to_little
from common.timeutil import now_utc
from core.models import PageConnection, PlannedPost, Post, SyncRun
from tests.factories import as_owner, make_account

ENV = {"LINKEDIN_CLIENT_ID": "client-id", "LINKEDIN_CLIENT_SECRET": "client-secret", "TOKEN_ENCRYPTION_KEY": Fernet.generate_key().decode()}
ORG = "urn:li:organization:111"
POSTING = "r_organization_social rw_organization_admin w_organization_social"


class FakePostsAPI:
    """LinkedIn's image upload and Posts API: records what was sent; `fail` makes the post call answer with that status."""

    def __init__(self):
        self.posts: list[dict] = []
        self.uploads: list[bytes] = []
        self.fail: int | None = None

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/rest/images") and request.url.params.get("action") == "initializeUpload":
            return httpx.Response(200, json={"value": {"uploadUrl": "https://upload.example/img-1", "image": "urn:li:image:C1"}})
        if request.url.host == "upload.example":
            self.uploads.append(request.content)
            return httpx.Response(201)
        if path.endswith("/rest/posts") and request.method == "POST":
            if self.fail:
                return httpx.Response(self.fail, json={"message": "Not allowed"})
            self.posts.append(json.loads(request.content))
            return httpx.Response(201, headers={"x-restli-id": f"urn:li:share:70000000000000000{len(self.posts)}"})
        return httpx.Response(404, json={"message": "not faked"})


class PostNowTests(TestCase):
    def setUp(self):
        env = mock.patch.dict(os.environ, ENV)
        env.start()
        self.addCleanup(env.stop)
        self.fake = FakePostsAPI()
        real = httpx.Client
        client = mock.patch("httpx.Client", side_effect=lambda *a, **kw: real(transport=httpx.MockTransport(self.fake)))
        client.start()
        self.addCleanup(client.stop)
        uploads = Path(tempfile.mkdtemp())
        for mod in ("apps.publishing.services", "apps.content.services.planner"):
            p = mock.patch(f"{mod}.UPLOAD_DIR", uploads)
            p.start()
            self.addCleanup(p.stop)
        (uploads / "pic.png").write_bytes(b"png-bytes")
        self.acc = make_account(name="Page", kind="company", linkedin_urn=ORG)
        self.conn = PageConnection(account=self.acc, connected_at=now_utc())
        li._store_tokens(self.conn, {"access_token": "tok", "expires_in": 5184000, "scope": POSTING.replace(" ", ",")})
        self.conn.save()
        self.client = APIClient()

    def planned(self, **fields) -> PlannedPost:
        return PlannedPost.objects.create(account=self.acc, caption="New term starts #Education (apply now)", goal="brand", **fields)

    def post_now(self, p: PlannedPost):
        return self.client.post(f"/api/v1/planner/{p.id}/publish")

    def test_text_post_goes_out_and_is_tracked(self):
        p = self.planned()
        with as_owner():
            r = self.post_now(p)
        self.assertEqual(r.status_code, 200, r.content)
        [sent] = self.fake.posts
        self.assertEqual(sent["author"], ORG)
        self.assertEqual(sent["commentary"], "New term starts {hashtag|\\#|Education} \\(apply now\\)")
        self.assertEqual((sent["visibility"], sent["lifecycleState"]), ("PUBLIC", "PUBLISHED"))
        self.assertNotIn("content", sent)
        p.refresh_from_db()
        self.assertEqual((p.status, p.linkedin_urn), ("published", "urn:li:share:700000000000000001"))
        self.assertIsNotNone(p.approved_at)  # approved on the way
        post = Post.objects.get(ref=p.ref)  # tracked under the draft's own ID
        self.assertEqual(
            (post.linkedin_post_id, post.format, post.post_url),
            ("urn:li:share:700000000000000001", "text", "https://www.linkedin.com/feed/update/urn:li:share:700000000000000001/"),
        )
        self.assertEqual(SyncRun.objects.get().kind, "publish")  # the calls count against the daily budget
        with as_owner():
            self.assertEqual(self.post_now(p).status_code, 409)  # never twice

    def test_image_link_and_poll(self):
        img = self.planned(format="image", image_file="pic.png", image_alt="Students")
        link = self.planned(format="article", details={"link": "https://example.com/term", "title": "Term dates"})
        poll = self.planned(format="poll", details={"question": "Best day?", "options": ["Mon", "Fri"], "duration": "3d"})
        with as_owner():
            for p in (img, link, poll):
                self.assertEqual(self.post_now(p).status_code, 200)
        self.assertEqual(self.fake.uploads, [b"png-bytes"])
        content = [s["content"] for s in self.fake.posts]
        self.assertEqual(content[0], {"media": {"id": "urn:li:image:C1", "altText": "Students"}})
        self.assertEqual(content[1], {"article": {"source": "https://example.com/term", "title": "Term dates"}})
        self.assertEqual(
            content[2]["poll"], {"question": "Best day?", "options": [{"text": "Mon"}, {"text": "Fri"}], "settings": {"duration": "THREE_DAYS"}}
        )

    def test_refusals_leave_the_post_unposted(self):
        video = self.planned(format="video")
        p = self.planned()
        with as_owner():
            self.assertIn("by hand", self.post_now(video).json()["detail"])
            self.fake.fail = 403
            r = self.post_now(p)
            self.assertEqual(r.status_code, 502)
            self.assertIn("admin", r.json()["detail"])
            self.fake.fail = 500
            self.assertIn("Check the page on LinkedIn", self.post_now(p).json()["detail"])
            # A connection made before posting was allowed must be connected again
            self.fake.fail = None
            PageConnection.objects.filter(id=self.conn.id).update(scopes="r_organization_social rw_organization_admin")
            self.assertIn("Connect the page again", self.post_now(p).json()["detail"])
        p.refresh_from_db()
        self.assertEqual(p.status, "draft")
        self.assertFalse(Post.objects.exists())

    def test_little_text(self):
        self.assertEqual(
            text_to_little("Hi @all [1] *new* #AI_2026 # 50% <b>"), "Hi \\@all \\[1\\] \\*new\\* {hashtag|\\#|AI\\_2026} \\# 50% \\<b\\>"
        )

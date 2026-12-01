"""Tests ("Try it"): starting one fixes the typical post, posts are linked, and it ends with a result."""

from datetime import timedelta

from django.test import TestCase
from rest_framework.test import APIClient

from core.common.timeutil import now_utc
from core.models import Company, Experiment, Post, Snapshot
from core.services import experiments
from core.tests.factories import as_owner, make_account


def _post(acc, days_ago: float, impressions: int | None, checkpoint: str = "24h") -> Post:
    p = Post.objects.create(account=acc, published_at=now_utc() - timedelta(days=days_ago), format="image", caption="x")
    if impressions is not None:
        Snapshot.objects.create(post=p, checkpoint=checkpoint, captured_at=p.published_at + timedelta(hours=24), impressions=impressions)
    return p


class ExperimentTests(TestCase):
    def setUp(self):
        self.acc = make_account(name="Page", kind="company")
        # History before the test: typical post (median) = 100 impressions at 24h
        for i, v in enumerate([80, 90, 100, 110, 120]):
            _post(self.acc, 10 + i, v)
        _post(self.acc, 200, 5000)  # older than the 90-day baseline window: ignored
        self.client = APIClient()

    def _start(self, key="rule:format", weeks=4, account_id=None):
        return self.client.post(
            "/api/experiments",
            {"account_id": account_id or self.acc.id, "key": key, "title": "  Use more   carousel posts ", "metric": "impressions", "weeks": weeks},
            format="json",
        )

    def test_start_fixes_the_typical_post(self):
        with as_owner():
            r = self._start()
        self.assertEqual(r.status_code, 201, r.content)
        body = r.json()
        self.assertEqual((body["status"], body["checkpoint"], body["baseline"], body["baseline_posts"]), ("running", "24h", 100, 5))
        self.assertEqual(body["title"], "Use more carousel posts")
        self.assertEqual(body["result"]["measured"], 0)

    def test_one_running_test_per_suggestion_and_input_checks(self):
        with as_owner():
            self.assertEqual(self._start().status_code, 201)
            r = self._start()
            self.assertEqual(r.status_code, 409)
            self.assertEqual(r.json()["detail"], "This suggestion is already being tested")
            self.assertEqual(self._start(key="bad key").status_code, 422)
            self.assertEqual(self._start(weeks=3).status_code, 422)

    def test_link_posts_and_result(self):
        with as_owner():
            e = self._start().json()
            new = [_post(self.acc, 0.5, v) for v in (130, 140, 150)]
            old = Post.objects.filter(account=self.acc).exclude(id__in=[p.id for p in new]).first()
            # Only posts published since the start can be linked
            r = self.client.post(f"/api/experiments/{e['id']}/posts", {"post_ids": [old.id]}, format="json")
            self.assertEqual(r.status_code, 400)

            Experiment.objects.filter(id=e["id"]).update(started_at=now_utc() - timedelta(days=1))
            r = self.client.post(f"/api/experiments/{e['id']}/posts", {"post_ids": [p.id for p in new]}, format="json")
            self.assertEqual(r.status_code, 200, r.content)
            so_far = r.json()["result"]
            self.assertEqual((so_far["measured"], so_far["median"], so_far["share_above"]), (3, 140, 100))
            self.assertAlmostEqual(so_far["lift"], 0.4)

            # Past its end date: ended (as "worked") when the list is next opened
            Experiment.objects.filter(id=e["id"]).update(ends_on=now_utc().date() - timedelta(days=2))
            listed = self.client.get(f"/api/experiments?account_id={self.acc.id}").json()[0]
            self.assertEqual(listed["status"], "worked")
            self.assertEqual(listed["candidates"], [])
            # An ended test can't change
            self.assertEqual(self.client.post(f"/api/experiments/{e['id']}/stop").status_code, 409)
            # ...and the suggestion can be tested again
            self.assertEqual(self._start().status_code, 201)

    def test_checkpoint_follows_the_linked_posts(self):
        # History imported as 7-day figures, new posts tracked at 24h: compare at 24h, typical post from 24h history
        for i, v in enumerate([400, 500, 600]):
            for offset in (20, 30, 40):
                _post(self.acc, offset + i, v, checkpoint="7d")
        e = experiments.start(self.acc.id, "rule:format", "Formats", "impressions", 4, None)
        self.assertEqual((e.checkpoint, e.baseline), ("7d", 500))
        Experiment.objects.filter(id=e.id).update(started_at=now_utc() - timedelta(days=1))
        e.refresh_from_db()
        experiments.set_posts(e, [_post(self.acc, 0.5, v).id for v in (90, 100, 130)])
        r = experiments.measure(e)
        e.refresh_from_db()
        self.assertEqual((e.checkpoint, e.baseline, e.baseline_posts), ("24h", 100, 5))
        self.assertEqual((r["measured"], r["median"], r["lift"]), (3, 100, 0))
        self.assertEqual(experiments.verdict(r), "no_difference")

    def test_stays_on_the_history_checkpoint_without_history_at_the_new_one(self):
        # Only 7-day history: posts tracked at 24h wait for their 7-day figures
        other = make_account(name="Imported", kind="company")
        for i, v in enumerate([400, 500, 600]):
            _post(other, 20 + i, v, checkpoint="7d")
        e = experiments.start(other.id, "rule:format", "Formats", "impressions", 4, None)
        Experiment.objects.filter(id=e.id).update(started_at=now_utc() - timedelta(days=1))
        e.refresh_from_db()
        experiments.set_posts(e, [_post(other, 0.5, 900).id])
        r = experiments.measure(e)
        e.refresh_from_db()
        self.assertEqual((e.checkpoint, e.baseline, r["posts"], r["measured"]), ("7d", 500, 1, 0))

    def test_verdicts(self):
        def v(measured, lift):
            return experiments.verdict({"measured": measured, "lift": lift})

        self.assertEqual(v(2, 0.9), "not_enough_data")
        self.assertEqual(v(3, None), "not_enough_data")
        self.assertEqual(v(3, 0.15), "worked")
        self.assertEqual(v(3, 0.1), "no_difference")
        self.assertEqual(v(3, -0.15), "worse")

    def test_stop_and_remove(self):
        with as_owner():
            e = self._start().json()
            r = self.client.post(f"/api/experiments/{e['id']}/stop")
            self.assertEqual(r.json()["status"], "stopped")
            self.assertEqual(self.client.delete(f"/api/experiments/{e['id']}").status_code, 204)
            self.assertFalse(Experiment.objects.exists())

    def test_other_companies_tests_are_out_of_reach(self):
        other = make_account(company=Company.objects.create(name="Other", slug="other"), name="Theirs", kind="company")
        theirs = experiments.start(other.id, "rule:format", "Theirs", "impressions", 4, None)
        with as_owner():
            self.assertEqual(self._start(account_id=other.id).status_code, 404)
            self.assertEqual(self.client.get(f"/api/experiments?account_id={other.id}").status_code, 404)
            self.assertEqual(self.client.post(f"/api/experiments/{theirs.id}/stop").status_code, 404)
            self.assertEqual(self.client.delete(f"/api/experiments/{theirs.id}").status_code, 404)
        self.assertTrue(Experiment.objects.filter(id=theirs.id, status="running").exists())

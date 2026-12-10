"""Post now: the app posts a planned post on the company page through LinkedIn's Posts API, then tracks it in Data.

Text, image, link (article) and poll posts. Carousels and videos are still posted by hand and marked as posted.
A draft or an approved post can be posted; it is approved on the way (Review & post from a suggestion).

Posting is not undone by the app: a post LinkedIn accepted is live. When LinkedIn's answer is lost (a timeout or a
server error), the post may or may not be live, so the app records nothing and says to check the page first.
"""

import logging
import re

import httpx

from apps.content.services.planner import EDITABLE, PlannerError, record_published
from apps.linkedin_client.community_api import LinkedInAPI, LinkedInAPIError
from apps.linkedin_connect.services import usage as linkedin_usage
from apps.linkedin_connect.services.connection import VERSION_RETIRED, LinkedInError, api_for, version_retired
from common.conf import UPLOAD_DIR
from common.constants.linkedin import MANUAL, POLL_DURATION_API, POST_SCOPE, PUBLISH, PUBLISH_FORMATS
from common.timeutil import now_utc
from core.models import PageConnection, PlannedPost, Post

log = logging.getLogger(__name__)

APP_NOTE = "Posted by the app (Post now)"

# Characters LinkedIn's "little" text format reserves; written as-is they must be escaped with a backslash
_LITTLE = re.compile(r"#(\w+)|([\\|{}@\[\]()<>#*_~])")


def text_to_little(text: str) -> str:
    """A caption → LinkedIn's commentary format: #tag becomes a hashtag, reserved characters are escaped."""

    def one(m: re.Match) -> str:
        if m.group(1):
            return "{hashtag|\\#|" + m.group(1).replace("_", "\\_") + "}"
        return "\\" + m.group(2)

    return _LITTLE.sub(one, text)


def can_post(p: PlannedPost) -> str | None:
    """Why the app can't post this now, or None when it can."""
    if p.status not in EDITABLE:
        return "This post is already published."
    if p.format not in PUBLISH_FORMATS:
        return "Carousels and videos are posted on LinkedIn by hand, then marked as posted."
    conn = PageConnection.objects.filter(account_id=p.account_id).first()
    if conn is None or not p.account.linkedin_urn:
        return "Connect the page to LinkedIn first (Settings → General)."
    if POST_SCOPE not in conn.scopes.split():
        return "The LinkedIn connection doesn't allow posting yet. Connect the page again (Settings → General)."
    if p.format == "image" and not p.image_file:
        return "Add the image first."
    if p.format == "article" and not (p.details or {}).get("link"):
        return "Add the link first."
    return None


def _content(api: LinkedInAPI, p: PlannedPost, org: str) -> dict | None:
    d = p.details or {}
    if p.format == "image":
        started, _ = api.post("/rest/images", {"initializeUploadRequest": {"owner": org}}, "action=initializeUpload")
        value = started["value"]
        api.upload(value["uploadUrl"], (UPLOAD_DIR / p.image_file).read_bytes())
        media = {"id": value["image"]}
        if p.image_alt:
            media["altText"] = p.image_alt[:300]
        return {"media": media}
    if p.format == "article":
        article = {"source": d["link"]}
        if d.get("title"):
            article["title"] = d["title"]
        return {"article": article}
    if p.format == "poll":
        return {
            "poll": {
                "question": d["question"],
                "options": [{"text": o} for o in d["options"]],
                "settings": {"duration": POLL_DURATION_API.get(d.get("duration") or "1w", "SEVEN_DAYS")},
            }
        }
    return None


def _refused(e: LinkedInAPIError) -> str:
    """LinkedIn's refusal as a message for the team."""
    said = e.body.get("message", "") if isinstance(e.body, dict) else ""
    if version_retired(e):
        return VERSION_RETIRED
    if e.status == 401:
        return "The LinkedIn connection has expired. Connect the page again (Settings → General)."
    if e.status == 403:
        return (
            "LinkedIn refused: the person who connected the page must be its admin or content admin on LinkedIn, "
            "and the connection must allow posting. Connect the page again."
        )
    if e.status == 429:
        return "LinkedIn's daily limit is reached. Try again after midnight UTC."
    return f"LinkedIn refused the post: {said or e.status}"[:300]


def publish(p: PlannedPost) -> PlannedPost:
    """Post `p` on its company page now and start tracking it. PlannerError (safe to show) when it can't."""
    why = can_post(p)
    if why:
        raise PlannerError(why)
    conn = PageConnection.objects.get(account_id=p.account_id)
    org = p.account.linkedin_urn
    try:
        api = api_for(conn)
    except LinkedInError as e:
        raise PlannerError(e.message) from e
    run = linkedin_usage.begin(p.account, PUBLISH, MANUAL)
    error = ""
    try:
        body = {
            "author": org,
            "commentary": text_to_little(p.caption),
            "visibility": "PUBLIC",
            "distribution": {"feedDistribution": "MAIN_FEED", "targetEntities": [], "thirdPartyDistributionChannels": []},
            "lifecycleState": "PUBLISHED",
            "isReshareDisabledByAuthor": False,
        }
        content = _content(api, p, org)
        if content:
            body["content"] = content
        _, urn = api.post("/rest/posts", body)
    except LinkedInAPIError as e:
        error = f"LinkedIn API {e.status}"
        if e.status >= 500:
            raise PlannerError("LinkedIn didn't confirm the post. Check the page on LinkedIn before trying again.", status=502) from e
        raise PlannerError(_refused(e), status=502) from e
    except httpx.HTTPError as e:
        error = type(e).__name__
        raise PlannerError("LinkedIn didn't answer. Check the page on LinkedIn before trying again.", status=502) from e
    finally:
        linkedin_usage.end(run, api, error)
        api.close()
    if not urn:
        log.warning("LinkedIn accepted planned post %s without returning its id", p.id)
        raise PlannerError("LinkedIn accepted the post but didn't return its link. Mark it as posted with the link.", status=502)

    if p.status != "approved":
        p.approved_at = now_utc()
    url = f"https://www.linkedin.com/feed/update/{urn}/"
    return record_published(p, Post.objects.filter(post_url=url).first(), url, urn, urn, APP_NOTE)

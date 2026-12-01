"""Tests: a suggestion or idea the team tries, measured against the page's own history (core/services/experiments.py)."""

# A running test, and how a finished one turned out
TEST_STATUSES = ["running", "worked", "no_difference", "worse", "not_enough_data", "stopped"]

# How long a test may run, in weeks (the team picks one when starting it)
TEST_WEEKS = [2, 4, 6, 8]

# Posts in the test that need a snapshot at the checkpoint before a result is given
TEST_MIN_POSTS = 3

# The median change against the typical post that counts as a real difference (+15% worked, -15% worse)
TEST_LIFT = 0.15

# The typical post: the median of the posts published in this many days before the test started
BASELINE_DAYS = 90

# What a test can be measured on (the suggestions' own metrics)
TEST_METRICS = {
    "impressions": "impressions",
    "uae_impressions": "estimated UAE impressions",
    "clicks": "clicks",
    "reactions": "reactions",
    "comments": "comments",
    "followers_gained": "followers gained",
}

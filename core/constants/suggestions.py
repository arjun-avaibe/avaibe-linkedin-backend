"""Suggestions and Claude ideas."""

# The team's decision on a suggestion: "later" hides it for a while (it stays pending); the others close it and are
# tracked (core.models.SuggestionRecord)
DECISION_STATUSES = ["later", "not_implemented", "implemented"]
TRACKED_STATUSES = ["implemented", "not_implemented"]

# Whether an implemented suggestion worked, as the team judges it after the measuring window
VERDICTS = ["worked", "no_change", "didnt_work"]

# The page's numbers are compared over this many days before and after a suggestion is implemented
MEASURE_DAYS = 30

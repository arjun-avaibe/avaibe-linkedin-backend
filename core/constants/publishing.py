"""The publishing queue (planned posts)."""

# draft -> approved (ready to post at its planned time) -> published (marked as posted)
PLANNED_STATUSES = ["draft", "approved", "published"]

# Formats in the publishing queue, and the tracking format each becomes once posted
PLANNED_FORMATS = {"text": "text", "image": "image", "carousel": "carousel", "video": "video", "article": "newsletter", "poll": "poll"}

# The look of a carousel built in the app
CAROUSEL_THEMES = ["brand", "dark", "light"]

# How long a LinkedIn poll stays open
POLL_DURATIONS = ["1d", "3d", "1w", "2w"]

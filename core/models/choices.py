"""Fixed choices shared by models, validation and analytics."""

# "untagged": imported from a LinkedIn export that didn't say what kind of post it was (LinkedIn only
# labels articles and videos). Someone should open the post and pick the real format.
FORMATS = ["image", "carousel", "video", "poll", "newsletter", "text", "untagged"]
FORMAT_CHOICES = [(f, f) for f in FORMATS]

# Hours after publishing at which a performance snapshot is taken
CHECKPOINT_HOURS = {"1h": 1, "6h": 6, "24h": 24, "48h": 48, "7d": 168}
CHECKPOINT_CHOICES = [(c, c) for c in CHECKPOINT_HOURS]

# Two roles per company. The super admin (shown as "Owner") is the one person companies.super_admin_id points at;
# everyone else in the company is an admin. Super admin only: inviting and removing admins, adding and removing
# LinkedIn pages, company settings and setup, and handing the role over.
ROLES = ["admin", "superadmin"]
ROLE_LABELS = {"admin": "Admin", "superadmin": "Owner"}

# Sign-up details. "custom" lets the person type their own (users.gender_custom).
GENDERS = ["female", "male", "custom"]
GENDER_CHOICES = [(g, g.capitalize()) for g in GENDERS]
MIN_SIGNUP_AGE = 16

PLANNED_STATUSES = ["draft", "approved", "publishing", "published", "failed", "missed"]
# Formats in the publishing queue, and the tracking format each becomes once posted
PLANNED_FORMATS = {"text": "text", "image": "image", "carousel": "carousel", "video": "video", "article": "newsletter", "poll": "poll"}
# The app can publish these itself (personal profiles, "Share on LinkedIn"); the rest are posted by hand for now
AUTO_PUBLISH_FORMATS = {"text", "image"}

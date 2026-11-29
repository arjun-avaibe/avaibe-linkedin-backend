import os

from django.conf import settings
from django.contrib import admin
from django.urls import include, path

# The database screens use Django's own login (email + password), and only staff get in (users.is_staff, set with
# `manage.py grant_staff`). They are platform upkeep, not part of the app.
admin.site.site_header = "avaibe · LinkedIn Intelligence admin"
admin.site.site_title = "avaibe admin"
admin.site.index_title = "Data and team"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("core.api.urls")),
]

# Local stand-in for LinkedIn's API with dummy data (dev_tools/mock_linkedin). Only when MOCK_LINKEDIN=1, never in production.
if os.environ.get("MOCK_LINKEDIN") == "1":
    urlpatterns.append(path("mock-linkedin/", include("dev_tools.mock_linkedin.urls")))

if settings.DEBUG:
    # Nothing else to serve: the React app runs separately (Vite in development)
    pass

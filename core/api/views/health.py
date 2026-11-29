"""Health check for the host (Render's healthCheckPath, Docker HEALTHCHECK, uptime monitors).

No sign-in needed and no data returned. 200 {"status": "ok"} when the app can reach its database,
503 otherwise, so the host restarts or stops routing to a broken instance.

?whoami=1 also returns the address the app believes the caller has (their own address only), to check after
deploying that TRUSTED_PROXY_COUNT matches the proxies in front of the app: it should equal the caller's public IP.
"""

import logging

from django.db import connection
from django.http import JsonResponse

from core.auth.client_ip import client_ip

log = logging.getLogger(__name__)


def health(request):
    try:
        connection.ensure_connection()
    except Exception:
        log.exception("Health check: database unreachable")
        return JsonResponse({"status": "error", "database": "unreachable"}, status=503)
    body = {"status": "ok"}
    if request.GET.get("whoami"):
        body["your_ip"] = client_ip(request)
    return JsonResponse(body)

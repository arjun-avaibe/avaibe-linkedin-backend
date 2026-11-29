"""Limits per network (IP address), on top of the limits per email: they catch one source trying many accounts.
Only a keyed hash of the address is stored, and rows are deleted once their window has passed."""

import hashlib
import hmac
from datetime import timedelta

from core.common.timeutil import now_utc
from core.conf import LOGIN_LOCK_MINUTES, RESET_REQUESTS_PER_IP, SIGNIN_FAILURES_PER_IP, SIGNUPS_PER_IP, jwt_signing_key
from core.models import RateEvent

SIGNIN_FAILED = "signin_failed"
RESET_REQUESTED = "reset_requested"
SIGNUP_REQUESTED = "signup_requested"

# kind -> (how many, within how long)
LIMITS = {
    SIGNIN_FAILED: (SIGNIN_FAILURES_PER_IP, timedelta(minutes=LOGIN_LOCK_MINUTES)),
    RESET_REQUESTED: (RESET_REQUESTS_PER_IP, timedelta(hours=1)),
    SIGNUP_REQUESTED: (SIGNUPS_PER_IP, timedelta(hours=1)),
}


def _hash(ip: str) -> str:
    return hmac.new(jwt_signing_key().encode(), f"ip:{ip}".encode(), hashlib.sha256).hexdigest()


def blocked(kind: str, ip: str) -> bool:
    """True when this address has reached the limit for this kind of attempt. No address: never blocked."""
    if not ip:
        return False
    limit, window = LIMITS[kind]
    since = now_utc() - window
    RateEvent.objects.filter(kind=kind, created_at__lt=since).delete()
    return RateEvent.objects.filter(kind=kind, ip_hash=_hash(ip), created_at__gte=since).count() >= limit


def record(kind: str, ip: str) -> None:
    if ip:
        RateEvent.objects.create(kind=kind, ip_hash=_hash(ip))

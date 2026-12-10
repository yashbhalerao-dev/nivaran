"""Sign-in throttling stored in the database, so it holds across serverless instances and restarts.

Two counters per attempt: one per email (so changing the claimed IP address does not reset it) and one per address
(which stops one machine from trying many different accounts). Keys are hashes; no raw email or IP is stored.
Trade-off: someone can lock a known email for 15 minutes by failing on purpose. We accept that over letting a
guessing attack through.
"""
from __future__ import annotations

import hashlib
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from .models import LoginThrottle

PER_ACCOUNT, PER_ADDRESS, LOCK_MINUTES = 8, 30, 15


def _keys(ip: str, email: str) -> list[tuple[str, int]]:
    h = lambda kind, v: hashlib.sha256(f"{kind}|{v}".encode()).hexdigest()[:40]  # noqa: E731
    return [(h("acct", email), PER_ACCOUNT), (h("addr", ip), PER_ADDRESS)]


def is_locked(ip: str, email: str) -> bool:
    now = timezone.now()
    return LoginThrottle.objects.filter(key__in=[k for k, _ in _keys(ip, email)], locked_until__gt=now).exists()


def register_failure(ip: str, email: str) -> None:
    now = timezone.now()
    for key, limit in _keys(ip, email):
        with transaction.atomic():
            row, _ = LoginThrottle.objects.select_for_update().get_or_create(key=key, defaults={"window_start": now})
            if now - row.window_start > timedelta(minutes=LOCK_MINUTES):
                row.attempts, row.window_start, row.locked_until = 0, now, None
            row.attempts += 1
            if row.attempts >= limit:
                row.locked_until = now + timedelta(minutes=LOCK_MINUTES)
            row.save()


def register_success(ip: str, email: str) -> None:
    LoginThrottle.objects.filter(key=_keys(ip, email)[0][0]).delete()  # the per-address counter is left alone on purpose

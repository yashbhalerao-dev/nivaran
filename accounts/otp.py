"""One-time codes that confirm a mobile number or an e-mail address.

Delivery is honest. With an SMS provider (Twilio) or an SMTP server configured, the code is really sent and never shown on
screen. Without one, and only while the site is in demo mode, the code is returned to the page and labelled "demo code";
nothing is claimed to have been sent. With neither (a real deployment that lacks a provider) no code is issued at all.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from agents import channels

from .models import OtpChallenge

TTL_MINUTES, MAX_ATTEMPTS, MAX_SENDS_PER_HOUR = 10, 5, 5


class OtpError(Exception):
    """``code`` is a catalogue key suffix (err.otp_<code>) so the page can show it in the reader's language."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _hash(salt: str, code: str) -> str:
    return hmac.new(settings.SECRET_KEY.encode(), f"{salt}:{code}".encode(), hashlib.sha256).hexdigest()


def sms_configured() -> bool:
    return channels.sms_configured()


def delivery_mode(channel: str) -> str:
    """live | demo | none. ``demo`` only while NIVARAN_DEMO_MODE is on and no real provider exists for that channel."""
    mode = settings.NIVARAN.get("OTP_MODE", "auto")
    live = channels.sms_configured() if channel == OtpChallenge.SMS else channels.email_configured()
    if mode == "demo" or (mode == "auto" and not live and settings.NIVARAN.get("DEMO_MODE")):
        return "demo"
    return "live" if live else "none"


def issue(user, channel: str) -> tuple[OtpChallenge, str | None]:
    """Send a new code. Returns (challenge, code_to_show): the code is not None only in demo delivery."""
    profile = user.profile
    dest = profile.phone if channel == OtpChallenge.SMS else user.email
    if not dest:
        raise OtpError("no_destination")
    mode = delivery_mode(channel)
    if mode == "none":
        raise OtpError("not_configured")
    now = timezone.now()
    with transaction.atomic():
        recent = OtpChallenge.objects.filter(user=user, channel=channel, created_at__gte=now - timedelta(hours=1)).count()
        if recent >= MAX_SENDS_PER_HOUR:
            raise OtpError("too_many")
        OtpChallenge.objects.filter(user=user, channel=channel, consumed_at__isnull=True).update(consumed_at=now)  # an older code stops working
        code = f"{secrets.randbelow(1_000_000):06d}"
        salt = secrets.token_hex(8)
        delivery = "demo"
        if mode == "live":
            text = f"Nivaran: your code is {code}. It works for {TTL_MINUTES} minutes. Do not share it."
            if channel == OtpChallenge.SMS:
                status, delivery = channels.send_sms(dest, text)
            else:
                status, delivery = channels.send_email(dest, "Your Nivaran code", text)
            if status != "SENT":
                raise OtpError("delivery_failed")
        ch = OtpChallenge.objects.create(user=user, channel=channel, salt=salt, code_hash=_hash(salt, code), created_at=now,
                                         expires_at=now + timedelta(minutes=TTL_MINUTES), delivery=delivery)
    return ch, (code if delivery == "demo" else None)


def check(user, channel: str, code: str) -> None:
    """Raises OtpError unless ``code`` is the live code. On success the matching contact is marked verified.

    A wrong guess must be counted even though it ends in an error: the error is raised after the transaction has committed,
    otherwise the rollback would also undo the counter and the five-attempt limit would never trigger.
    """
    code = (code or "").strip()
    now = timezone.now()
    failure = ""
    with transaction.atomic():
        ch = (OtpChallenge.objects.select_for_update().filter(user=user, channel=channel, consumed_at__isnull=True)
              .order_by("-created_at").first())
        if ch is None:
            failure = "none_pending"
        elif now > ch.expires_at:
            failure = "expired"
        elif ch.attempts >= MAX_ATTEMPTS:
            failure = "locked"
        else:
            ch.attempts += 1
            if not (code.isdigit() and len(code) == 6 and hmac.compare_digest(_hash(ch.salt, code), ch.code_hash)):
                ch.save(update_fields=["attempts"])
                failure = "wrong"
            else:
                ch.consumed_at = now
                ch.save(update_fields=["attempts", "consumed_at"])
                profile = user.profile
                if channel == OtpChallenge.SMS:
                    profile.phone_verified_at = now
                    profile.save(update_fields=["phone_verified_at"])
                else:
                    profile.email_verified_at = now
                    profile.save(update_fields=["email_verified_at"])
    if failure:
        raise OtpError(failure)

"""Outbound channels: email (SMTP), SMS and WhatsApp (Twilio REST API).

Both are optional. Without credentials a message is recorded as SIMULATED so the whole flow can be demonstrated
offline; with credentials it is really sent. A failure is recorded as FAILED and never breaks the pipeline.
Only citizens who ticked "you may contact me" ever reach this code (see actions.notify).
"""
from __future__ import annotations

import logging
import re

import requests
from django.conf import settings
from django.core.mail import send_mail

log = logging.getLogger(__name__)
SMTP_BACKEND = "django.core.mail.backends.smtp.EmailBackend"


def normalise_in_phone(raw: str) -> str | None:
    """Indian mobile number -> E.164 (+91XXXXXXXXXX), or None if it does not look like one."""
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    return f"+91{digits}" if re.fullmatch(r"[6-9]\d{9}", digits) else None


def mask_phone(e164: str) -> str:
    return f"{e164[:3]}******{e164[-4:]}" if e164 and len(e164) >= 8 else ""


def mask_phone_display(e164: str) -> str:
    """+919876543210 -> +91 98******10: enough to recognise your own number, not enough to call it."""
    return f"{e164[:3]} {e164[3:5]}******{e164[-2:]}" if e164 and len(e164) >= 10 else ""


def mask_name(name: str) -> str:
    """Rahul Sharma -> R**** S*****"""
    return " ".join(w[:1] + "*" * max(len(w) - 1, 2) for w in (name or "").split())[:60]


def email_configured() -> bool:
    return bool(getattr(settings, "EMAIL_HOST", "")) or getattr(settings, "EMAIL_BACKEND", SMTP_BACKEND) != SMTP_BACKEND


def whatsapp_configured() -> bool:
    cfg = settings.NIVARAN
    return bool(cfg.get("TWILIO_ACCOUNT_SID") and cfg.get("TWILIO_AUTH_TOKEN") and cfg.get("TWILIO_WHATSAPP_FROM"))


def sms_configured() -> bool:
    cfg = settings.NIVARAN
    return bool(cfg.get("TWILIO_ACCOUNT_SID") and cfg.get("TWILIO_AUTH_TOKEN") and cfg.get("TWILIO_SMS_FROM"))


def send_sms(to_e164: str, body: str) -> tuple[str, str]:
    """Twilio SMS. Returns (status, provider). A Twilio trial account can only text numbers verified in its console."""
    if not sms_configured():
        return "SIMULATED", "simulated"
    cfg = settings.NIVARAN
    sid = cfg["TWILIO_ACCOUNT_SID"]
    try:
        r = requests.post(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
                          data={"From": cfg["TWILIO_SMS_FROM"], "To": to_e164, "Body": body[:300]}, auth=(sid, cfg["TWILIO_AUTH_TOKEN"]), timeout=8)
        if r.status_code in (200, 201):
            return "SENT", "twilio-sms"
        log.warning("sms rejected: HTTP %s", r.status_code)
    except Exception as exc:
        log.warning("sms failed: %s", type(exc).__name__)
    return "FAILED", "twilio-sms"


def send_email(to: str, subject: str, body: str) -> tuple[str, str]:
    """Returns (status, provider)."""
    if not email_configured():
        return "SIMULATED", "simulated"
    try:
        send_mail(subject, body, getattr(settings, "DEFAULT_FROM_EMAIL", None), [to])
        return "SENT", "smtp"
    except Exception as exc:  # never let a mail failure break the pipeline
        log.warning("email failed: %s", type(exc).__name__)
        return "FAILED", "smtp"


def send_whatsapp(to_e164: str, body: str) -> tuple[str, str]:
    """Twilio WhatsApp. With the sandbox number the recipient must first send the join code to it."""
    if not whatsapp_configured():
        return "SIMULATED", "simulated"
    cfg = settings.NIVARAN
    sid = cfg["TWILIO_ACCOUNT_SID"]
    sender = cfg["TWILIO_WHATSAPP_FROM"]
    sender = sender if sender.startswith("whatsapp:") else f"whatsapp:{sender}"
    try:
        r = requests.post(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
                          data={"From": sender, "To": f"whatsapp:{to_e164}", "Body": body[:1500]},
                          auth=(sid, cfg["TWILIO_AUTH_TOKEN"]), timeout=8)
        if r.status_code in (200, 201):
            return "SENT", "twilio-whatsapp"
        log.warning("whatsapp rejected: HTTP %s", r.status_code)  # the body can echo the number, so it is not logged
    except Exception as exc:
        log.warning("whatsapp failed: %s", type(exc).__name__)
    return "FAILED", "twilio-whatsapp"

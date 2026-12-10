"""Email and WhatsApp delivery: simulated without credentials, real calls (mocked here) with them, never breaking the flow."""
import logging

import pytest
import requests
from django.core import mail

from agents import channels

from .conftest import ROUTINE, make_grievance

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("raw,expected", [
    ("9876543210", "+919876543210"), ("+91 98765 43210", "+919876543210"), ("098765-43210", "+919876543210"),
    ("919876543210", "+919876543210"), ("5876543210", None), ("12345", None), ("", None), ("not a number", None),
])
def test_indian_numbers_are_normalised_or_rejected(raw, expected):
    assert channels.normalise_in_phone(raw) == expected


def test_phone_is_masked_in_the_record():
    assert channels.mask_phone("+919876543210") == "+91******3210"


def test_email_is_sent_when_the_backend_exists_and_whatsapp_is_simulated_without_twilio():
    g = make_grievance(ROUTINE)
    assert [m.to for m in mail.outbox] == [["citizen@example.com"]]
    by = {n.channel: n for n in g.notifications.all() if "received" in n.subject.lower() or True}
    assert by["email"].status == "SENT" and by["email"].provider == "smtp"
    assert by["whatsapp"].status == "SIMULATED" and by["whatsapp"].provider == "simulated"
    assert "9876543210" not in by["whatsapp"].recipient_masked and by["whatsapp"].recipient_masked.endswith("3210")


def test_nothing_leaves_the_system_without_consent():
    g = make_grievance(ROUTINE, contact={"name": "Quiet", "email": "quiet@example.com", "phone": "9876543210", "consent": False})
    assert not mail.outbox
    assert set(g.notifications.values_list("channel", flat=True)) == {"inapp"}


def test_a_missing_phone_or_email_simply_skips_that_channel():
    g = make_grievance(ROUTINE, contact={"name": "No phone", "email": "a@example.com", "consent": True})
    assert set(g.notifications.values_list("channel", flat=True)) == {"inapp", "email"}
    g2 = make_grievance(ROUTINE + " again", contact={"name": "Bad phone", "phone": "12345", "consent": True})
    assert set(g2.notifications.values_list("channel", flat=True)) == {"inapp"}


@pytest.fixture
def twilio(settings, monkeypatch):
    settings.NIVARAN = {**settings.NIVARAN, "TWILIO_ACCOUNT_SID": "ACtest", "TWILIO_AUTH_TOKEN": "tok", "TWILIO_WHATSAPP_FROM": "+14155238886",
                        "LIVE_URL": "https://nivaran.example"}
    calls = []

    class R:
        status_code = 201
        text = "should-never-be-logged +919876543210"

    def fake_post(url, **kw):
        calls.append((url, kw))
        return R()

    monkeypatch.setattr(channels.requests, "post", fake_post)
    return calls


def test_whatsapp_goes_through_twilio_with_the_documented_shape(twilio):
    g = make_grievance(ROUTINE)
    url, kw = twilio[0]
    assert url == "https://api.twilio.com/2010-04-01/Accounts/ACtest/Messages.json"
    assert kw["auth"] == ("ACtest", "tok") and kw["timeout"] <= 10
    assert kw["data"]["From"] == "whatsapp:+14155238886" and kw["data"]["To"] == "whatsapp:+919876543210"
    assert g.reference_no in kw["data"]["Body"] and f"https://nivaran.example/track/{g.reference_no}/" in kw["data"]["Body"]  # an absolute link works outside the app
    n = g.notifications.get(channel="whatsapp")
    assert n.status == "SENT" and n.provider == "twilio-whatsapp"


@pytest.mark.parametrize("failure", ["http400", "timeout"])
def test_a_failing_provider_is_recorded_and_never_breaks_filing(twilio, monkeypatch, caplog, failure):
    if failure == "http400":
        class Bad:
            status_code = 400
            text = "To +919876543210 is not a valid WhatsApp number"
        monkeypatch.setattr(channels.requests, "post", lambda *a, **k: Bad())
    else:
        def boom(*a, **k):
            raise requests.Timeout("slow")
        monkeypatch.setattr(channels.requests, "post", boom)
    with caplog.at_level(logging.DEBUG):
        g = make_grievance(ROUTINE)
    assert g.status in {"ROUTED", "RESOLVED_PENDING", "UNDER_HUMAN_REVIEW"}  # the complaint was still filed and handled
    assert g.notifications.get(channel="whatsapp").status == "FAILED"
    assert "9876543210" not in caplog.text and "citizen@example.com" not in caplog.text  # no personal data in server logs
    assert g.notifications.get(channel="inapp").status == "SENT"


def test_smtp_without_a_host_is_simulated_not_pretend_sent(settings):
    settings.EMAIL_BACKEND = channels.SMTP_BACKEND
    settings.EMAIL_HOST = ""
    assert channels.send_email("a@example.com", "s", "b") == ("SIMULATED", "simulated")
    settings.EMAIL_HOST = "smtp.example.invalid"
    assert not mail.outbox
    assert channels.send_email("a@example.com", "s", "b")[0] == "FAILED"  # unreachable host: recorded, no exception

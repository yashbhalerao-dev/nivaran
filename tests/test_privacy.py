import pytest

from agents.tracing import masked_ref, redact, scrub

pytestmark = pytest.mark.django_db


def test_redaction_removes_contact_details_and_the_reference_secret():
    out = redact({"note": "mail me at a.b@example.com or call +91 98765 43210, ref NVR-2026-000004-TGYL", "token": "x", "password": "y"})
    assert "[email]" in out["note"] and "[phone]" in out["note"]
    assert "TGYL" not in out["note"] and "NVR-2026-000004-••••" in out["note"]
    assert out["token"] != "x" and out["password"] != "y"  # secret-looking keys are masked


def test_scrub_withholds_free_text_but_keeps_the_decision_fields():
    out = scrub({"text": "my words", "category_id": "C010", "nested": {"locality": "Gandhi Nagar", "confidence": 0.8}})
    assert out["text"] == "[withheld]" and out["nested"]["locality"] == "[withheld]"
    assert out["category_id"] == "C010" and out["nested"]["confidence"] == 0.8


def test_masked_reference_hides_the_suffix():
    assert masked_ref("NVR-2026-000123-AB12").endswith("-••••") and "AB12" not in masked_ref("NVR-2026-000123-AB12")

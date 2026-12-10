"""Staff notes and replies, feedback, hotspots, public figures, CSV export, privacy rights, speech, officer assignment."""
import csv
import io
import json
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIClient

from agents import privacy
from api import views_v3
from grievances.models import AuditLog, Grievance, Status

from .conftest import HARASSMENT, ROUTINE, SENSITIVE_WIRE, make_grievance

pytestmark = pytest.mark.django_db


def as_user(user):
    c = APIClient()
    c.force_login(user)
    return c


def close(g, days_ago=0):
    g.status = Status.CLOSED
    g.resolved_at = timezone.now() - timedelta(days=days_ago)
    g.save()
    return g


# ---------------- notes ----------------
def test_internal_notes_stay_internal(officer):
    g = make_grievance(ROUTINE)
    r = officer.post(f"/api/grievances/{g.reference_no}/notes/", {"body": "Contractor says the road is under his warranty"}, format="json")
    assert r.status_code == 201 and r.json()["notes"][0]["body"].startswith("Contractor")
    pub = json.dumps(APIClient().get(f"/api/track/{g.reference_no}/").json())
    assert "warranty" not in pub and "Contractor" not in pub
    log = AuditLog.objects.get(action="internal_note", target=g.reference_no)
    assert "warranty" not in (log.reasoning + json.dumps(log.payload))  # the audit log records that a note exists, not what it says


def test_note_needs_text_and_an_officer(officer):
    g = make_grievance(ROUTINE)
    assert officer.post(f"/api/grievances/{g.reference_no}/notes/", {"body": " "}, format="json").status_code == 400
    assert APIClient().post(f"/api/grievances/{g.reference_no}/notes/", {"body": "hello there"}, format="json").status_code == 403


def test_officer_of_another_department_cannot_write_notes(make_user):
    g = make_grievance(ROUTINE)  # Public Works
    other, _ = make_user("health@example.com", role="OFFICER", department="Health")
    assert as_user(other).post(f"/api/grievances/{g.reference_no}/notes/", {"body": "I should not be here"}, format="json").status_code == 404


# ---------------- reply ----------------
def test_reply_reaches_the_citizen_without_naming_the_officer(make_user, api):
    g = make_grievance(ROUTINE)
    me, _ = make_user("priya.officer@example.com", role="OFFICER", department="Public Works")
    r = as_user(me).post(f"/api/grievances/{g.reference_no}/reply/", {"message": "A repair crew is scheduled for Monday morning."}, format="json")
    assert r.status_code == 201
    t = api.get(f"/api/track/{g.reference_no}/").json()
    reply = [e for e in t["timeline"] if e["kind"] == "officer_reply"]
    assert len(reply) == 1 and "repair crew" in reply[0]["message"] and reply[0]["message"].startswith("Public Works Department")
    blob = json.dumps(t)
    assert "priya" not in blob.lower() and "example.com" not in blob.replace("citizen@example.com", "")
    assert g.notifications.filter(subject__icontains="message from the department").exists()
    assert AuditLog.objects.filter(action="officer_reply", actor="HUMAN_OFFICER", target=g.reference_no).exists()


def test_reply_rules(officer):
    g = make_grievance(ROUTINE)
    assert officer.post(f"/api/grievances/{g.reference_no}/reply/", {"message": "x"}, format="json").status_code == 400
    close(g)
    assert officer.post(f"/api/grievances/{g.reference_no}/reply/", {"message": "Anything at all"}, format="json").status_code == 409


# ---------------- feedback ----------------
def test_feedback_only_after_closure_once_and_in_range(api):
    g = make_grievance(ROUTINE)
    url = f"/api/track/{g.reference_no}/feedback/"
    assert api.post(url, {"rating": 5}, format="json").status_code == 409  # not closed yet
    close(g)
    for bad in (0, 6, "five", None, 2.5 if False else -1):
        assert api.post(url, {"rating": bad}, format="json").status_code == 400, bad
    r = api.post(url, {"rating": 4, "comment": "Fixed in three days"}, format="json")
    assert r.status_code == 200 and r.json()["feedback"] == {"rating": 4, "comment": "Fixed in three days"}
    assert r.json()["can_give_feedback"] is False
    assert api.post(url, {"rating": 1}, format="json").status_code == 409  # cannot be changed or stuffed
    assert AuditLog.objects.filter(action="citizen_feedback", actor="CITIZEN").count() == 1


def test_feedback_prompt_appears_on_closed_cases(api):
    g = make_grievance(ROUTINE)
    assert api.get(f"/api/track/{g.reference_no}/").json()["can_give_feedback"] is False
    close(g)
    assert api.get(f"/api/track/{g.reference_no}/").json()["can_give_feedback"] is True


def test_satisfaction_is_in_the_officer_stats(officer, api):
    for stars in (5, 3):
        g = close(make_grievance(ROUTINE))
        api.post(f"/api/track/{g.reference_no}/feedback/", {"rating": stars}, format="json")
    assert officer.get("/api/stats/").json()["satisfaction"] == {"ratings": 2, "average": 4.0}
    assert officer.get("/api/sla/insights/").json()["satisfaction"]["ratings"] == 2


# ---------------- hotspots ----------------
def test_hotspots_group_by_taluka_and_never_place_confidential_cases(officer):
    make_grievance(ROUTINE)  # Bhokar, Public Works
    make_grievance(ROUTINE)
    make_grievance(HARASSMENT)  # identity hiding
    make_grievance(SENSITIVE_WIRE)  # identity hiding
    data = officer.get("/api/hotspots/").json()
    names = [t["taluka"] for t in data["talukas"]]
    assert "Bhokar" in names and "Nanded" not in names and "Biloli" not in names
    bhokar = [t for t in data["talukas"] if t["taluka"] == "Bhokar"][0]
    assert bhokar["open"] == 2 and "lat" in bhokar and "lng" in bhokar
    assert data["not_shown_confidential"] == 2
    assert all(c["label"] for t in data["talukas"] for c in t["top_categories"])


def test_hotspot_heat_weights_urgency_over_volume(officer):
    a = make_grievance(ROUTINE, taluka="Bhokar")
    b = make_grievance(ROUTINE, taluka="Mukhed")
    Grievance.objects.filter(pk=a.pk).update(priority="LOW")
    Grievance.objects.filter(pk=b.pk).update(priority="CRITICAL")
    heat = {t["taluka"]: t["heat"] for t in officer.get("/api/hotspots/").json()["talukas"]}
    assert heat["Mukhed"] == 8 and heat["Bhokar"] == 1


def test_hotspots_are_scoped_to_the_officers_department(make_user):
    make_grievance(ROUTINE)  # Public Works, Bhokar
    health, _ = make_user("health2@example.com", role="OFFICER", department="Health")
    works, _ = make_user("works2@example.com", role="OFFICER", department="Public Works")
    assert as_user(health).get("/api/hotspots/").json()["talukas"] == []
    assert len(as_user(works).get("/api/hotspots/").json()["talukas"]) == 1


def test_unknown_taluka_is_listed_but_not_placed(officer):
    make_grievance(ROUTINE, taluka="Atlantis")
    data = officer.get("/api/hotspots/").json()
    assert [t["taluka"] for t in data["unplaced"]] == ["Atlantis"] and data["talukas"] == []


def test_hotspots_need_an_officer(api, make_user):
    assert api.get("/api/hotspots/").status_code == 403
    u, _ = make_user("cit@example.com")
    assert as_user(u).get("/api/hotspots/").status_code == 403


def test_every_taluka_in_the_dataset_has_a_position():
    from core import geo
    from agents import places

    missing = [t for t in places.talukas() if geo.position(t) is None]
    assert not missing, missing
    for lat, lng in geo.TALUKA_POSITIONS.values():
        assert 18.0 < lat < 20.2 and 76.8 < lng < 78.6  # inside Nanded district's bounding box


# ---------------- public figures ----------------
def test_public_stats_hide_small_groups_and_confidential_categories(api):
    for _ in range(5):
        make_grievance(ROUTINE)
    make_grievance(HARASSMENT)
    make_grievance(SENSITIVE_WIRE)
    data = api.get("/api/public/stats/").json()
    assert data["filed"] == 7
    assert [d["department"] for d in data["by_department"]] == ["Public Works Department"]
    assert data["other_departments_filed"] == 2
    listed = json.dumps(data)
    assert "Women" not in listed and "Electric" not in listed and "NVR-" not in listed
    assert all(c["filed"] >= 5 for c in data["by_category"])
    assert data["median_days_to_close"] is None and data["satisfaction"]["average"] is None  # too few to publish


def test_public_stats_show_closure_figures_once_there_are_enough(api):
    for _ in range(5):
        g = make_grievance(ROUTINE)
        close(g, days_ago=0)
        Grievance.objects.filter(pk=g.pk).update(created_at=timezone.now() - timedelta(days=4), due_at=timezone.now() + timedelta(days=1))
        api.post(f"/api/track/{g.reference_no}/feedback/", {"rating": 4}, format="json")
    data = api.get("/api/public/stats/").json()
    assert data["closed"] == 5 and data["median_days_to_close"] == 4.0
    assert data["closed_on_time_percent"] == 100 and data["satisfaction"]["average"] == 4.0


# ---------------- CSV ----------------
def rows(resp):
    return list(csv.DictReader(io.StringIO(resp.content.decode())))


def test_csv_export_has_no_text_or_contact_and_hides_confidential_places(officer):
    make_grievance(ROUTINE)
    make_grievance(HARASSMENT)
    r = officer.get("/api/export/grievances.csv")
    assert r.status_code == 200 and r["Content-Type"].startswith("text/csv") and "attachment" in r["Content-Disposition"] and r["Cache-Control"] == "no-store"
    body = r.content.decode()
    assert "citizen@example.com" not in body and "9876543210" not in body and "bus stand" not in body.lower() and "slipping" not in body.lower() and "following the girls" not in body
    data = rows(r)
    assert len(data) == 2
    sens = [d for d in data if d["sensitive"] == "1"][0]
    assert sens["taluka"] == "" and sens["locality"] == ""
    assert AuditLog.objects.filter(action="csv_export").count() == 1


def test_csv_guards_against_spreadsheet_formulas(officer):
    g = make_grievance(ROUTINE)
    Grievance.objects.filter(pk=g.pk).update(locality='=HYPERLINK("http://evil.example","click")')
    r = officer.get("/api/export/grievances.csv")
    cell = rows(r)[0]["locality"]
    assert cell.startswith("'=") and not cell.startswith("=")
    for risky in ("=1+1", "+1", "-1", "@SUM(A1)", "\tTAB", "\rCR"):
        assert views_v3.csv_safe(risky).startswith("'")
    assert views_v3.csv_safe("Plain text") == "Plain text" and views_v3.csv_safe(None) == "" and views_v3.csv_safe(7) == "7"


def test_csv_is_scoped_and_needs_an_officer(api, make_user):
    make_grievance(ROUTINE)
    health, _ = make_user("health3@example.com", role="OFFICER", department="Health")
    assert rows(as_user(health).get("/api/export/grievances.csv")) == []
    assert api.get("/api/export/grievances.csv").status_code == 403


# ---------------- my data ----------------
def test_citizen_can_download_only_their_own_data(make_user):
    me, _ = make_user("me@example.com")
    other, _ = make_user("other@example.com")
    mine = make_grievance(ROUTINE, citizen=me)
    make_grievance(ROUTINE, citizen=other)
    r = as_user(me).get("/api/me/export/")
    assert r.status_code == 200 and "attachment" in r["Content-Disposition"]
    data = json.loads(r.content)
    assert [c["reference_no"] for c in data["complaints"]] == [mine.reference_no]
    assert data["complaints"][0]["contact"]["email"] == "citizen@example.com"
    assert APIClient().get("/api/me/export/").status_code == 401


def test_deleting_my_account_removes_me_but_keeps_the_record(make_user):
    me, pw = make_user("gone@example.com")
    g = make_grievance(ROUTINE, citizen=me)
    key_before = g.reporter_key
    c = as_user(me)
    assert c.post("/api/me/delete/", {"password": "wrong"}, format="json").status_code == 400
    assert get_user_model().objects.filter(pk=me.pk).exists()
    r = c.post("/api/me/delete/", {"password": pw}, format="json")
    assert r.status_code == 200 and r.json()["complaints_anonymised"] == 1
    assert not get_user_model().objects.filter(pk=me.pk).exists()
    g.refresh_from_db()
    assert g.citizen is None and g.contact_email == "" and g.contact_phone == "" and g.contact_name == "" and not g.consent_to_contact
    assert g.reporter_key != key_before and g.description  # the civic record stays
    assert AuditLog.objects.filter(action="account_erased", target=g.reference_no).exists()
    assert c.get("/api/me/").json() == {"authenticated": False}  # signed out


def test_erasure_deletes_the_persons_photos(make_user):
    from django.core.files.uploadedfile import SimpleUploadedFile

    from .test_photos import picture

    me, pw = make_user("pics@example.com")
    g = make_grievance(ROUTINE, citizen=me)
    c = as_user(me)
    assert c.post(f"/api/track/{g.reference_no}/photos/", {"image": SimpleUploadedFile("a.jpg", picture(), content_type="image/jpeg")}, format="multipart").status_code == 201
    assert g.attachments.count() == 1
    c.post("/api/me/delete/", {"password": pw}, format="json")
    assert g.attachments.count() == 0


def test_staff_cannot_delete_themselves_through_the_api(make_user):
    off, pw = make_user("staff-del@example.com", role="OFFICER", department="Public Works")
    r = as_user(off).post("/api/me/delete/", {"password": pw}, format="json")
    assert r.status_code == 403 and get_user_model().objects.filter(pk=off.pk).exists()


def test_old_contact_details_are_purged_after_closure():
    old = close(make_grievance(ROUTINE), days_ago=120)
    recent = close(make_grievance(ROUTINE), days_ago=10)
    still_open = make_grievance(ROUTINE)
    assert privacy.purge_old_contacts(90) == 1
    for g in (old, recent, still_open):
        g.refresh_from_db()
    assert old.contact_email == "" and old.contact_phone == "" and not old.consent_to_contact
    assert recent.contact_email and still_open.contact_email
    assert privacy.purge_old_contacts(90) == 0  # idempotent
    assert AuditLog.objects.filter(action="contact_purged", target=old.reference_no).exists()


def test_purge_command_and_cron(settings, api):
    old = close(make_grievance(ROUTINE), days_ago=200)
    settings.NIVARAN = {**settings.NIVARAN, "CRON_SECRET": "s3cret"}
    assert api.get("/api/cron/sla/").status_code == 403
    r = api.get("/api/cron/sla/", HTTP_AUTHORIZATION="Bearer s3cret")
    assert r.status_code == 200 and r.json()["contacts_purged"] == 1
    old.refresh_from_db()
    assert old.contact_email == ""
    again = close(make_grievance(ROUTINE), days_ago=200)
    from django.core.management import call_command

    out = io.StringIO()
    call_command("purge_contacts", stdout=out)
    again.refresh_from_db()
    assert again.contact_email == "" and "1" in out.getvalue()


# ---------------- officer assignment ----------------
def test_new_cases_go_to_the_least_loaded_officer(make_user):
    a, _ = make_user("a.works@example.com", role="OFFICER", department="Public Works")
    b, _ = make_user("b.works@example.com", role="OFFICER", department="Public Works")
    first = make_grievance(ROUTINE)
    second = make_grievance(ROUTINE)
    third = make_grievance(ROUTINE)
    assert [g.assigned_to_id for g in (first, second, third)] == [a.id, b.id, a.id]
    assert first.status == Status.RESOLVED_PENDING  # routing never changes the decision
    log = AuditLog.objects.filter(action="auto_assign", target=first.reference_no).get()
    assert log.actor == "AI_SYSTEM" and log.model == "load-balance-v1" and "load" in log.reasoning.lower()


def test_closed_cases_do_not_count_as_load(make_user):
    a, _ = make_user("a2.works@example.com", role="OFFICER", department="Public Works")
    b, _ = make_user("b2.works@example.com", role="OFFICER", department="Public Works")
    g1 = make_grievance(ROUTINE)
    make_grievance(ROUTINE)
    close(g1)  # a is free again
    assert make_grievance(ROUTINE).assigned_to_id == a.id


def test_assignment_ignores_other_departments_and_inactive_staff(make_user):
    health, _ = make_user("h4@example.com", role="OFFICER", department="Health")
    gone, _ = make_user("gone-off@example.com", role="OFFICER", department="Public Works")
    get_user_model().objects.filter(pk=gone.pk).update(is_active=False)
    g = make_grievance(ROUTINE)
    assert g.assigned_to is None and health.id != g.assigned_to_id


def test_assignment_never_leaks_the_officers_name_to_the_citizen(make_user, api):
    make_user("secret.name@example.com", role="OFFICER", department="Public Works")
    g = make_grievance(ROUTINE)
    assert g.assigned_to is not None
    assert "secret" not in json.dumps(api.get(f"/api/track/{g.reference_no}/").json()).lower()


# ---------------- speech ----------------
def audio(name="a.webm", ctype="audio/webm", size=2000):
    from django.core.files.uploadedfile import SimpleUploadedFile

    return {"audio": SimpleUploadedFile(name, b"\x1a\x45\xdf\xa3" + b"0" * size, content_type=ctype), "language": "mr"}


def test_transcribe_is_501_without_a_key(api):
    r = api.post("/api/chat/transcribe/", audio(), format="multipart")
    assert r.status_code == 501 and "type" in r.json()["error"].lower()


def test_transcribe_with_a_key(settings, api, monkeypatch):
    settings.NIVARAN = {**settings.NIVARAN, "GEMINI_API_KEY": "k", "LLM_PROVIDER": "gemini"}
    seen = {}

    def fake(url, headers, payload, timeout):
        seen["payload"] = payload
        return {"candidates": [{"content": {"parts": [{"text": " रस्त्यावर खड्डा आहे \n"}]}}]}

    monkeypatch.setattr("agents.llm._post", fake)
    r = api.post("/api/chat/transcribe/", audio(), format="multipart")
    assert r.status_code == 200 and r.json() == {"text": "रस्त्यावर खड्डा आहे"}
    parts = seen["payload"]["contents"][0]["parts"]
    assert parts[1]["inline_data"]["mime_type"] == "audio/webm" and "Marathi" in parts[0]["text"]


def test_transcribe_validation(settings, api, monkeypatch):
    settings.NIVARAN = {**settings.NIVARAN, "GEMINI_API_KEY": "k", "LLM_PROVIDER": "gemini"}
    assert api.post("/api/chat/transcribe/", {}, format="multipart").status_code == 400
    assert api.post("/api/chat/transcribe/", audio("x.exe", "application/octet-stream"), format="multipart").status_code == 415
    assert api.post("/api/chat/transcribe/", audio(size=3 * 1024 * 1024), format="multipart").status_code == 413

    def down(*a, **k):
        raise views_v3.speech.llm.LLMUnavailable("quota")

    monkeypatch.setattr("agents.llm._post", down)
    assert api.post("/api/chat/transcribe/", audio(), format="multipart").status_code == 502


def test_public_figures_are_reused_for_the_configured_time(settings, api):
    from django.core.cache import cache

    cache.clear()
    settings.NIVARAN = {**settings.NIVARAN, "PUBLIC_STATS_TTL": 60}
    make_grievance(ROUTINE)
    assert api.get("/api/public/stats/").json()["filed"] == 1
    make_grievance(ROUTINE)
    assert api.get("/api/public/stats/").json()["filed"] == 1  # still the stored copy
    cache.clear()
    assert api.get("/api/public/stats/").json()["filed"] == 2
    cache.clear()


def test_sqlite_is_set_up_for_concurrent_writers():
    import importlib

    import config.settings as real

    importlib.reload(real)  # the real settings, not the test ones
    opts = real.DATABASES["default"].get("OPTIONS", {})
    if real.DATABASES["default"]["ENGINE"].endswith("sqlite3"):
        assert opts["timeout"] >= 20 and opts["transaction_mode"] == "IMMEDIATE" and "WAL" in opts["init_command"]

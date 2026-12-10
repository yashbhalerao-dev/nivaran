"""Accounts, roles and what each role may see."""
import pytest
from django.test import Client
from rest_framework.test import APIClient

from grievances.models import ContactMessage

from .conftest import HARASSMENT, ROUTINE, make_grievance

pytestmark = pytest.mark.django_db


def signin(client, email, password="correct-horse-9"):
    r = client.post("/accounts/login/", {"email": email, "password": password})
    assert r.status_code == 302, r.content[:300]
    return r


# ---------- sign up / sign in ----------
GOOD = {"name": "Asha Pawar", "email": "Asha@Example.com", "phone": "98765 11111", "password": "monsoon-2026-x", "password2": "monsoon-2026-x",
        "language": "mr", "consent": "on"}


def signup(client, **over):
    return client.post("/accounts/signup/", {**GOOD, **over})


def test_signup_creates_a_citizen_and_sends_them_to_confirm_their_mobile():
    c = Client()
    r = signup(c)
    assert r.status_code == 302 and r["Location"] == "/accounts/verify/"
    from accounts.models import profile_of
    from django.contrib.auth import get_user_model

    u = get_user_model().objects.get(username="asha@example.com")
    p = profile_of(u)
    assert p.role == "CITIZEN" and p.language == "mr" and p.phone == "+919876511111"
    assert p.consent_at is not None and not p.phone_verified and not p.email_verified
    assert c.get("/my/").status_code == 200  # signed in straight away; filing waits for the confirmed mobile
    assert c.get("/officer/").status_code == 403  # a citizen cannot reach the officer desk


@pytest.mark.parametrize("over,expect", [
    ({"password": "short", "password2": "short"}, b"stronger password"),
    ({"password2": "other-2026-xyz"}, b"do not match"),
    ({"password": "12345678", "password2": "12345678"}, b"stronger password"),
    ({"email": "not-an-email"}, b"valid email"),
    ({"phone": "12345"}, b"10-digit"),
    ({"name": " "}, b"Enter your name"),
    ({"consent": ""}, b"tick the box"),
])
def test_signup_rejects_bad_input(over, expect):
    from django.contrib.auth import get_user_model

    c = Client()
    r = signup(c, language="en", **over)
    assert r.status_code == 200 and expect in r.content
    assert not get_user_model().objects.filter(username__in=["asha@example.com", "not-an-email"]).exists()  # nothing half-created
    assert c.get("/my/").status_code == 302  # still signed out


def test_signup_rejects_duplicate_email_and_duplicate_mobile(make_user):
    make_user("dup@example.com")
    r = signup(Client(), email="DUP@example.com", language="en")
    assert r.status_code == 200 and b"already exists" in r.content
    assert signup(Client(), language="en").status_code == 302
    r = signup(Client(), email="second@example.com", phone="+91 98765-11111", language="en")  # the same mobile in another spelling
    assert r.status_code == 200 and b"mobile number already exists" in r.content


def test_signup_cannot_choose_a_role():
    from accounts.models import profile_of
    from django.contrib.auth import get_user_model

    c = Client()
    assert signup(c, role="ADMIN", is_staff="1", department="Public Works").status_code == 302
    assert profile_of(get_user_model().objects.get(username="asha@example.com")).role == "CITIZEN"
    assert c.get("/officer/").status_code == 403
    assert c.get("/admin/").status_code == 302  # the Django admin sends a non-staff user to its own login


def test_signup_is_shown_in_the_readers_language():
    c = Client()
    c.cookies["nv_lang"] = "hi"
    r = signup(c, language="hi", consent="", phone="1")
    assert r.status_code == 200 and "सही 10 अंकों" in r.content.decode()


def test_wrong_password_is_rejected_and_lockout_kicks_in(make_user):
    make_user("lock@example.com")
    c = Client()
    for _ in range(8):
        r = c.post("/accounts/login/", {"email": "lock@example.com", "password": "wrong-wrong"})
        assert r.status_code == 200 and b"not right" in r.content
    r = c.post("/accounts/login/", {"email": "lock@example.com", "password": "correct-horse-9"})
    assert r.status_code == 200 and b"Too many attempts" in r.content  # even the right password waits


def test_lockout_lives_in_the_database_not_in_one_servers_memory(make_user):
    from django.core.cache import cache

    from accounts.models import LoginThrottle

    make_user("db@example.com")
    c = Client()
    for _ in range(8):
        c.post("/accounts/login/", {"email": "db@example.com", "password": "bad-bad-bad"})
    cache.clear()  # a different serverless instance (or a restart) has an empty cache...
    r = Client().post("/accounts/login/", {"email": "db@example.com", "password": "correct-horse-9"})
    assert b"Too many attempts" in r.content  # ...and the lock still holds
    assert not any("db@example.com" in k.key or "127.0.0.1" in k.key for k in LoginThrottle.objects.all())  # only hashes are stored


def test_a_spoofed_forwarded_for_header_does_not_reset_the_lock(make_user):
    make_user("spoof@example.com")
    for i in range(8):
        Client().post("/accounts/login/", {"email": "spoof@example.com", "password": "bad-bad-bad"}, HTTP_X_FORWARDED_FOR=f"10.0.0.{i}")
    r = Client().post("/accounts/login/", {"email": "spoof@example.com", "password": "correct-horse-9"}, HTTP_X_FORWARDED_FOR="10.9.9.9")
    assert b"Too many attempts" in r.content


def test_one_address_cannot_sweep_many_accounts(make_user):
    for i in range(30):
        Client().post("/accounts/login/", {"email": f"victim{i}@example.com", "password": "bad-bad-bad"})
    make_user("innocent@example.com")
    r = Client().post("/accounts/login/", {"email": "innocent@example.com", "password": "correct-horse-9"})
    assert b"Too many attempts" in r.content  # same address, so it is slowed down too


def test_a_lock_expires_and_a_good_login_clears_the_counter(make_user):
    from datetime import timedelta

    from django.utils import timezone

    from accounts.models import LoginThrottle

    make_user("later@example.com")
    for _ in range(8):
        Client().post("/accounts/login/", {"email": "later@example.com", "password": "bad-bad-bad"})
    LoginThrottle.objects.update(locked_until=timezone.now() - timedelta(seconds=1), window_start=timezone.now() - timedelta(minutes=20))
    assert Client().post("/accounts/login/", {"email": "later@example.com", "password": "correct-horse-9"}).status_code == 302


def test_a_failed_login_keeps_the_email_so_only_the_password_is_retyped(make_user):
    make_user("keep@example.com")
    r = Client().post("/accounts/login/", {"email": "keep@example.com", "password": "nope-nope-1"})
    assert b'value="keep@example.com"' in r.content and b"not right" in r.content


def test_logout_needs_post_and_ends_the_session(make_user):
    make_user("out@example.com")
    c = Client()
    signin(c, "out@example.com")
    assert c.get("/accounts/logout/").status_code == 405
    assert c.get("/my/").status_code == 200
    assert c.post("/accounts/logout/").status_code == 302
    assert c.get("/my/").status_code == 302


# ---------- roles on the officer API ----------
def _work_and_power_cases():
    work = make_grievance(ROUTINE)  # pothole -> Public Works
    power = make_grievance("Street light has been off for a week near the bus stand in Hadgaon")
    return work, power


def test_officers_only_see_their_own_department(make_user):
    work, power = _work_and_power_cases()
    assert work.department_id != power.department_id
    officer, pw = make_user("officer@example.com", role="OFFICER", department=work.department.name)
    api = APIClient()
    api.login(username="officer@example.com", password=pw)
    refs = {r["reference_no"] for r in api.get("/api/grievances/").json()["results"]}
    assert work.reference_no in refs and power.reference_no not in refs
    assert api.get(f"/api/grievances/{work.reference_no}/").status_code == 200
    assert api.get(f"/api/grievances/{power.reference_no}/").status_code == 404  # not "forbidden": no hint that it exists
    assert api.post(f"/api/grievances/{power.reference_no}/status/", {"status": "CLOSED"}, format="json").status_code == 404
    assert api.get("/api/audit-logs/").status_code == 403  # the full log is for supervisors
    assert api.get("/api/audit-logs/", {"target": work.reference_no}).status_code == 200
    assert api.get("/api/audit-logs/", {"target": power.reference_no}).status_code == 404


def test_supervisor_sees_everything(make_user):
    work, power = _work_and_power_cases()
    make_user("boss@example.com", role="SUPERVISOR")
    api = APIClient()
    api.login(username="boss@example.com", password="correct-horse-9")
    refs = {r["reference_no"] for r in api.get("/api/grievances/", {"page_size": 100}).json()["results"]}
    assert {work.reference_no, power.reference_no} <= refs


def test_citizen_and_anonymous_cannot_use_officer_endpoints(make_user):
    g = make_grievance(ROUTINE)
    anon = APIClient()
    assert anon.get("/api/grievances/").status_code in (401, 403)
    make_user("cit@example.com")
    cit = APIClient()
    cit.login(username="cit@example.com", password="correct-horse-9")
    for url in ("/api/grievances/", f"/api/grievances/{g.reference_no}/", "/api/stats/", "/api/sla/insights/"):
        assert cit.get(url).status_code in (401, 403), url
    assert cit.post(f"/api/grievances/{g.reference_no}/status/", {"status": "CLOSED"}, format="json").status_code in (401, 403)
    g.refresh_from_db()
    assert g.status != "CLOSED"


def test_officer_cannot_run_the_sweep_but_supervisor_can(make_user):
    make_user("o@example.com", role="OFFICER", department="Public Works")
    make_user("s@example.com", role="SUPERVISOR")
    o, s = APIClient(), APIClient()
    o.login(username="o@example.com", password="correct-horse-9")
    s.login(username="s@example.com", password="correct-horse-9")
    assert o.post("/api/sla/run/", {}, format="json").status_code == 403
    r = s.post("/api/sla/run/", {}, format="json")
    assert r.status_code == 200 and {"checked", "alerts", "escalations"} <= set(r.json())


def test_signed_in_users_need_a_csrf_token_for_writes(make_user):
    g = make_grievance(ROUTINE)
    make_user("boss@example.com", role="SUPERVISOR")
    api = APIClient(enforce_csrf_checks=True)
    api.login(username="boss@example.com", password="correct-horse-9")
    r = api.post(f"/api/grievances/{g.reference_no}/status/", {"status": "ROUTED"}, format="json")
    assert r.status_code == 403  # session cookie alone is not enough
    # the service-key header carries no cookie, so no CSRF is needed for it
    key = APIClient(enforce_csrf_checks=True)
    key.credentials(HTTP_X_OFFICER_KEY="demo-officer")
    assert key.post(f"/api/grievances/{g.reference_no}/status/", {"status": "ROUTED"}, format="json").status_code == 200


def test_identity_stays_hidden_from_signed_in_officers(make_user):
    g = make_grievance(HARASSMENT)
    assert g.identity_hiding
    make_user("boss@example.com", role="SUPERVISOR")
    api = APIClient()
    api.login(username="boss@example.com", password="correct-horse-9")
    d = api.get(f"/api/grievances/{g.reference_no}/").json()
    assert d["contact"]["protected"] is True
    assert "citizen@example.com" not in str(d) and "9876543210" not in str(d)


def test_take_case_records_the_owner_and_mine_filter_works(make_user):
    g = make_grievance(ROUTINE)
    make_user("o@example.com", role="OFFICER", department=g.department.name)
    api = APIClient()
    api.login(username="o@example.com", password="correct-horse-9")
    csrf_off = api  # APIClient does not enforce CSRF by default
    assert csrf_off.get("/api/grievances/", {"mine": "1"}).json()["count"] == 0
    r = csrf_off.post(f"/api/grievances/{g.reference_no}/take/", {}, format="json")
    assert r.status_code == 200 and r.json()["assigned_to"] == "o"
    assert [x["reference_no"] for x in csrf_off.get("/api/grievances/", {"mine": "1"}).json()["results"]] == [g.reference_no]
    assert csrf_off.get("/api/grievances/", {"unassigned": "1"}).json()["count"] == 0
    audit = api.get(f"/api/grievances/{g.reference_no}/").json()["audit"]
    assert any(a["action"] == "human_take_case" and a["actor"] == "HUMAN_OFFICER" for a in audit)


def test_service_key_cannot_take_a_case():
    g = make_grievance(ROUTINE)
    api = APIClient()
    api.credentials(HTTP_X_OFFICER_KEY="demo-officer")
    assert api.post(f"/api/grievances/{g.reference_no}/take/", {}, format="json").status_code == 400


# ---------- My complaints ----------
def test_my_complaints_lists_only_my_own(make_user):
    mine_user, _ = make_user("mine@example.com")
    other_user, _ = make_user("other@example.com")
    mine = make_grievance(ROUTINE, citizen=mine_user)
    other = make_grievance("Street light has been off for a week near the bus stand in Hadgaon", citizen=other_user)
    anon = make_grievance("Drain is overflowing near the market in Kinwat")
    api = APIClient()
    assert api.get("/api/me/grievances/").status_code == 401
    api.login(username="mine@example.com", password="correct-horse-9")
    refs = [r["reference_no"] for r in api.get("/api/me/grievances/").json()["results"]]
    assert refs == [mine.reference_no]
    assert other.reference_no not in refs and anon.reference_no not in refs


def test_my_page_redirects_when_signed_out():
    r = Client().get("/my/")
    assert r.status_code == 302 and "/accounts/login/" in r["Location"]


# ---------- contact + static pages ----------
def test_contact_form_saves_a_message_and_ignores_bots():
    c = Client()
    r = c.post("/contact/", {"name": "Ravi", "email": "ravi@example.com", "subject": "Demo", "message": "The track page is very clear, thank you."})
    assert r.status_code == 200 and b"Message received" in r.content and ContactMessage.objects.count() == 1
    r = c.post("/contact/", {"name": "Bot", "email": "bot@example.com", "message": "buy cheap pills now please", "website": "http://spam.example"})
    assert r.status_code == 200 and ContactMessage.objects.count() == 1  # looks accepted, nothing stored
    r = c.post("/contact/", {"name": "R", "email": "bad", "message": "short"})
    assert b"valid email" in r.content and ContactMessage.objects.count() == 1


def test_contact_api_has_the_same_honeypot():
    api = APIClient()
    assert api.post("/api/contact/", {"name": "Bot", "email": "b@example.com", "message": "buy cheap pills now please", "website": "x"}, format="json").status_code == 200
    assert ContactMessage.objects.count() == 0
    assert api.post("/api/contact/", {"name": "Ravi", "email": "ravi@example.com", "message": "A real message with enough words."}, format="json").status_code in (200, 201)
    assert ContactMessage.objects.count() == 1


def test_about_page_states_the_guarantees():
    html = Client().get("/about/").content.decode()
    for phrase in ("Category Master", "cannot reject or close", "Sensitive complaints go to a person"):
        assert phrase in html


# ---------- scheduler endpoint ----------
def test_cron_endpoint_needs_the_secret(settings):
    api = APIClient()
    settings.NIVARAN = {**settings.NIVARAN, "CRON_SECRET": ""}
    assert api.get("/api/cron/sla/").status_code == 403
    assert api.get("/api/cron/sla/", HTTP_AUTHORIZATION="Bearer ").status_code == 403  # an empty secret never matches an empty header
    settings.NIVARAN = {**settings.NIVARAN, "CRON_SECRET": "s3cret-value"}
    assert api.get("/api/cron/sla/", HTTP_AUTHORIZATION="Bearer wrong").status_code == 403
    r = api.get("/api/cron/sla/", HTTP_AUTHORIZATION="Bearer s3cret-value")
    assert r.status_code == 200 and "checked" in r.json()


def test_officer_identity_never_reaches_the_citizens_tracking_page(make_user):
    """The timeline and status JSON on /api/track/ are public: they must not carry officer names, emails or internal notes."""
    g = make_grievance(ROUTINE)
    make_user("secret.officer@example.com", role="OFFICER", department=g.department.name)
    api = APIClient()
    api.login(username="secret.officer@example.com", password="correct-horse-9")
    assert api.post(f"/api/grievances/{g.reference_no}/take/", {}, format="json").status_code == 200
    assert api.post(f"/api/grievances/{g.reference_no}/status/", {"status": "ROUTED", "note": "internal: call contractor Patil on 9000000001"}, format="json").status_code == 200
    public = APIClient().get(f"/api/track/{g.reference_no}/").json()
    blob = str(public)
    assert "secret.officer" not in blob and "9000000001" not in blob and "Patil" not in blob
    assert "assignee" not in public
    assert any("took up your complaint" in e["message"] for e in public["timeline"])
    # ...while the audit log (officers only) keeps who did it and why
    audit = api.get(f"/api/grievances/{g.reference_no}/").json()["audit"]
    assert any(a["actor_name"] == "secret.officer@example.com" and "Patil" in a["reasoning"] for a in audit)

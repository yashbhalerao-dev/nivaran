"""Version 4: two separate experiences (citizen and officer), registration with a confirmed mobile number, owner-only complaints,
masked contact details with a logged reveal, the human-review step, photo origin signals and the device position.

These tests run with the real default for visitors (they may not file); only the older v1-v3 tests switch that on.
"""
import io
import random
import re

import pytest
from django.test import Client
from PIL import Image
from rest_framework.test import APIClient

from accounts.models import OtpChallenge, Profile
from grievances.models import Attachment, AuditLog, Grievance, Status

from .conftest import HARASSMENT, ROUTINE, SENSITIVE_WIRE, make_grievance

pytestmark = pytest.mark.django_db

PW = "correct-horse-9"
GOOD = {"name": "Asha Pawar", "email": "asha@example.com", "phone": "9876511111", "password": "monsoon-2026-x", "password2": "monsoon-2026-x",
        "language": "en", "consent": "on"}


@pytest.fixture(autouse=True)
def strict_filing(settings):
    """The real default: visitors cannot file."""
    settings.NIVARAN = {**settings.NIVARAN, "ALLOW_ANONYMOUS_COMPLAINTS": False}


def verified_citizen(make_user, email="cit@example.com", phone="+919876500010"):
    u, _ = make_user(email)
    from django.utils import timezone

    Profile.objects.filter(user=u).update(phone=phone, phone_verified_at=timezone.now(), consent_at=timezone.now())
    return u


def fresh(user):
    """The profile as stored now (profile_of(user) may hand back a copy cached before the change)."""
    return Profile.objects.get(user_id=user.pk)


def api_for(user):
    c = APIClient()
    c.force_login(user)
    return c


def noisy_jpeg(seed=1, size=(320, 240)):
    rnd = random.Random(seed)
    im = Image.new("RGB", size)
    im.putdata([(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256)) for _ in range(size[0] * size[1])])
    buf = io.BytesIO()
    im.save(buf, "JPEG")
    return buf.getvalue()


def send_photo(client, url, data, **extra):
    from django.core.files.uploadedfile import SimpleUploadedFile

    return client.post(url, {"image": SimpleUploadedFile("p.jpg", data, content_type="image/jpeg"), **extra}, format="multipart")


def chat_file(client, text=ROUTINE, **confirm):
    sid = client.post("/api/chat/session/", {"language": "en"}, format="json").json()["session_id"]
    m = client.post("/api/chat/message/", {"session_id": sid, "text": text}, format="json")
    assert m.status_code == 200, m.content
    done = client.post("/api/chat/confirm/", {"session_id": sid, "edits": {}, **confirm}, format="json")
    assert done.status_code == 200, done.content
    return done.json()["tracking"]


# ============================ registration and the one-time code ============================
@pytest.fixture(autouse=False)
def no_mail_server(settings):
    """Like a fresh install: no SMTP host, no SMS provider, so the codes are shown on the page and labelled as demo codes."""
    settings.EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    settings.EMAIL_HOST = ""


def _signup_and_get_codes():
    c = Client()
    assert c.post("/accounts/signup/", GOOD).status_code == 302
    return c, {"sms": c.session.get("otp_demo_sms"), "email": c.session.get("otp_demo_email")}


def test_demo_codes_are_labelled_and_confirm_the_mobile_and_email(no_mail_server):
    c, codes = _signup_and_get_codes()
    assert re.fullmatch(r"\d{6}", codes["sms"]) and re.fullmatch(r"\d{6}", codes["email"])
    page = c.get("/accounts/verify/").content.decode()
    assert "Demo mode: no real message was sent" in page and codes["sms"] in page
    u = Profile.objects.get(phone="+919876511111").user
    assert not fresh(u).phone_verified
    r = c.post("/accounts/verify/", {"channel": "sms", "action": "check", "code": codes["sms"]})
    assert r.status_code == 200 and fresh(u).phone_verified and not fresh(u).email_verified
    c.post("/accounts/verify/", {"channel": "email", "action": "check", "code": codes["email"]})
    assert fresh(u).email_verified
    assert AuditLog.objects.filter(action="contact_verified", target=u.get_username()[:40]).count() == 2
    assert "Demo mode" not in c.get("/accounts/verify/").content.decode()  # the demo code is gone once used


def test_a_wrong_code_does_not_verify_and_five_wrong_codes_lock_it(no_mail_server):
    c, codes = _signup_and_get_codes()
    u = Profile.objects.get(phone="+919876511111").user
    wrong = "000000" if codes["sms"] != "000000" else "111111"
    for _ in range(5):
        r = c.post("/accounts/verify/", {"channel": "sms", "action": "check", "code": wrong})
        assert r.status_code == 200 and not fresh(u).phone_verified
    assert OtpChallenge.objects.get(user=u, channel="sms", consumed_at__isnull=True).attempts == 5  # the count survives the error
    c.post("/accounts/verify/", {"channel": "sms", "action": "check", "code": codes["sms"]})  # even the right one is refused now
    assert not fresh(u).phone_verified


def test_a_new_code_replaces_the_old_one_and_codes_expire(no_mail_server):
    from datetime import timedelta

    from django.utils import timezone

    c, codes = _signup_and_get_codes()
    u = Profile.objects.get(phone="+919876511111").user
    c.post("/accounts/verify/", {"channel": "sms", "action": "send"})
    new_code = c.session["otp_demo_sms"]
    assert OtpChallenge.objects.filter(user=u, channel="sms", consumed_at__isnull=True).count() == 1
    OtpChallenge.objects.filter(user=u, channel="sms", consumed_at__isnull=True).update(expires_at=timezone.now() - timedelta(seconds=1))
    c.post("/accounts/verify/", {"channel": "sms", "action": "check", "code": new_code})
    assert not fresh(u).phone_verified  # expired


def test_codes_are_stored_hashed_and_sends_are_limited(no_mail_server):
    c, codes = _signup_and_get_codes()
    u = Profile.objects.get(phone="+919876511111").user
    ch = OtpChallenge.objects.filter(user=u, channel="sms").first()
    assert codes["sms"] not in (ch.code_hash, ch.salt) and len(ch.code_hash) == 64
    for _ in range(8):
        c.post("/accounts/verify/", {"channel": "sms", "action": "send"})
    assert OtpChallenge.objects.filter(user=u, channel="sms").count() <= 5  # five sends an hour


def test_verify_page_needs_a_signed_in_citizen(make_user):
    assert Client().get("/accounts/verify/").status_code == 302
    o, pw = make_user("off@example.com", role="OFFICER", department="Public Works")
    c = Client()
    c.login(username=o.username, password=pw)
    assert c.get("/accounts/verify/").status_code == 302 and "/officer/" in c.get("/accounts/verify/")["Location"]


def test_the_real_default_does_not_let_visitors_file():
    from config import settings as real

    assert real.NIVARAN["ALLOW_ANONYMOUS_COMPLAINTS"] is False or "NIVARAN_ALLOW_ANONYMOUS" in __import__("os").environ


# ============================ who may file ============================
def test_visitors_and_unverified_citizens_cannot_file(make_user):
    assert APIClient().post("/api/chat/session/", {}, format="json").status_code == 401
    u, _ = make_user("new@example.com")  # signed up but never confirmed the mobile number
    r = api_for(u).post("/api/chat/session/", {}, format="json")
    assert r.status_code == 403 and "confirm" in r.json()["error"].lower()
    assert Grievance.objects.count() == 0


def test_a_verified_citizen_can_file_and_the_account_supplies_the_contact_details(make_user):
    u = verified_citizen(make_user)
    c = api_for(u)
    tk = chat_file(c, contact={"name": "Someone Else", "phone": "9000000000", "email": "x@y.zz", "consent": True})  # a spoofed form is ignored
    g = Grievance.objects.get(reference_no=tk["reference_no"])
    assert g.citizen_id == u.pk and g.contact_phone.endswith("9876500010") and g.contact_email == "cit@example.com"
    assert "9000000000" not in g.contact_phone and g.contact_name != "Someone Else"


def test_staff_cannot_file_complaints_even_with_a_confirmed_mobile(make_user):
    from django.utils import timezone

    o, pw = make_user("off@example.com", role="OFFICER", department="Public Works")
    Profile.objects.filter(user=o).update(phone="+919876500099", phone_verified_at=timezone.now())  # would pass the citizen check
    c = api_for(o)
    for path in ("/api/chat/session/", "/api/grievances/submit/"):
        r = c.post(path, {"text": ROUTINE, "confirmed": True}, format="json")
        assert r.status_code == 403 and "Only citizens" in r.json()["error"], path
    assert Grievance.objects.count() == 0


def test_the_service_key_still_files_for_evaluators():
    c = APIClient()
    c.credentials(HTTP_X_OFFICER_KEY="demo-officer")
    assert c.post("/api/chat/session/", {}, format="json").status_code == 200


# ============================ citizen and officer see different things ============================
def test_a_citizen_gets_the_citizen_pages_and_none_of_the_officer_pages(make_user):
    u = verified_citizen(make_user)
    c = Client()
    c.force_login(u)
    for url in ("/", "/my/", "/about/", "/faq/", "/contact/", "/transparency/"):
        assert c.get(url).status_code == 200, url
    for url in ("/officer/", "/officer/map/", "/officer/insights/", "/officer/ai-activity/", "/officer/g/NVR-2026-000001-AB12/"):
        assert c.get(url).status_code == 403, url
    home = c.get("/").content.decode()
    assert 'href="/officer/' not in home  # no officer tabs in the citizen's navigation


def test_an_officer_gets_the_officer_pages_and_no_citizen_tabs(make_user):
    o, pw = make_user("off@example.com", role="OFFICER", department="Public Works")
    c = Client()
    c.force_login(o)
    assert c.get("/officer/").status_code == 200
    for url in ("/", "/my/", "/accounts/signup/"):
        r = c.get(url)
        assert r.status_code == 302 and r["Location"].startswith("/officer/"), url
    page = c.get("/officer/").content.decode()
    assert 'href="/my/"' not in page and 'href="/accounts/signup/"' not in page


def test_only_supervisors_see_the_ai_activity_and_the_whole_district(make_user):
    o, _ = make_user("off@example.com", role="OFFICER", department="Public Works")
    s, _ = make_user("sup@example.com", role="SUPERVISOR")
    co, cs = Client(), Client()
    co.force_login(o)
    cs.force_login(s)
    assert co.get("/officer/ai-activity/").status_code == 403 and cs.get("/officer/ai-activity/").status_code == 200
    assert api_for(o).get("/api/traces/").status_code == 403 and api_for(s).get("/api/traces/").status_code == 200
    assert b"ai-activity" not in co.get("/officer/").content and b"ai-activity" in cs.get("/officer/").content


def test_each_door_tells_the_wrong_person_where_to_go(make_user):
    verified_citizen(make_user)
    make_user("off@example.com", role="OFFICER", department="Public Works")
    r = Client().post("/officer/login/", {"email": "cit@example.com", "password": PW})
    assert r.status_code == 200 and b"citizen account" in r.content
    r = Client().post("/accounts/login/", {"email": "off@example.com", "password": PW})
    assert r.status_code == 200 and b"staff account" in r.content


def test_sign_in_lands_each_role_on_its_own_dashboard_and_accepts_the_mobile_number(make_user):
    verified_citizen(make_user)
    make_user("off@example.com", role="OFFICER", department="Public Works")
    assert Client().post("/accounts/login/", {"email": "cit@example.com", "password": PW})["Location"] == "/my/"
    assert Client().post("/accounts/login/", {"email": "98765 00010", "password": PW})["Location"] == "/my/"
    assert Client().post("/accounts/login/", {"email": "+91 9876500010", "password": PW})["Location"] == "/my/"
    assert Client().post("/officer/login/", {"email": "off@example.com", "password": PW})["Location"] == "/officer/"
    # a citizen cannot be sent to an officer page through ?next=
    assert Client().post("/accounts/login/", {"email": "cit@example.com", "password": PW, "next": "/officer/"})["Location"] == "/my/"


def test_logout_returns_each_role_to_its_own_front_door(make_user):
    verified_citizen(make_user)
    make_user("off@example.com", role="OFFICER", department="Public Works")
    c1, c2 = Client(), Client()
    c1.post("/accounts/login/", {"email": "cit@example.com", "password": PW})
    c2.post("/officer/login/", {"email": "off@example.com", "password": PW})
    assert c1.post("/accounts/logout/")["Location"] == "/"
    assert c2.post("/accounts/logout/")["Location"] == "/officer/login/"


# ============================ a complaint belongs to the citizen who filed it ============================
def test_only_the_owner_can_follow_or_change_a_complaint(make_user):
    a = verified_citizen(make_user, "a@example.com", "+919876500011")
    b = verified_citizen(make_user, "b@example.com", "+919876500012")
    ref = chat_file(api_for(a))["reference_no"]
    mine, other = api_for(a), api_for(b)
    assert mine.get(f"/api/track/{ref}/").status_code == 200
    for method, path, body in (("get", f"/api/track/{ref}/", None), ("post", f"/api/track/{ref}/confirm/", {}), ("post", f"/api/track/{ref}/dispute/", {"reason": "no"}),
                               ("post", f"/api/track/{ref}/feedback/", {"rating": 5})):
        assert getattr(other, method)(path, *( [body] if body is not None else [] ), format="json").status_code == 404, path
    assert send_photo(other, f"/api/track/{ref}/photos/", noisy_jpeg(2)).status_code == 404
    assert APIClient().get(f"/api/track/{ref}/").status_code == 404  # visitors look like strangers
    assert api_for(b).get("/api/me/grievances/").json()["results"] == []
    # the pages too
    cb, ca, cv = Client(), Client(), Client()
    cb.force_login(b)
    ca.force_login(a)
    assert cb.get(f"/track/{ref}/").status_code == 404 and ca.get(f"/track/{ref}/").status_code == 200
    assert cv.get(f"/track/{ref}/").status_code == 302 and "/accounts/login/" in cv.get(f"/track/{ref}/")["Location"]


def test_a_staff_member_opening_a_citizen_link_lands_on_the_officer_case_page(make_user):
    a = verified_citizen(make_user)
    ref = chat_file(api_for(a))["reference_no"]
    o, _ = make_user("off@example.com", role="OFFICER", department="Public Works")
    c = Client()
    c.force_login(o)
    r = c.get(f"/track/{ref}/")
    assert r.status_code == 302 and r["Location"] == f"/officer/g/{ref}/"


def test_photo_files_follow_the_same_rule(make_user):
    a = verified_citizen(make_user, "a@example.com", "+919876500011")
    b = verified_citizen(make_user, "b@example.com", "+919876500012")
    ref = chat_file(api_for(a))["reference_no"]
    assert send_photo(api_for(a), f"/api/track/{ref}/photos/", noisy_jpeg(3)).status_code in (200, 201)
    att = Attachment.objects.get(grievance__reference_no=ref)
    own, other, visitor = Client(), Client(), Client()
    own.force_login(a)
    other.force_login(b)
    assert own.get(f"/media/p/{att.token}/").status_code == 200
    assert other.get(f"/media/p/{att.token}/").status_code == 404 and visitor.get(f"/media/p/{att.token}/").status_code == 404


def test_the_citizens_own_data_carries_no_ai_scoring(make_user):
    u = verified_citizen(make_user)
    c = api_for(u)
    tk = chat_file(c)
    blob = str(tk) + str(c.get("/api/me/grievances/").json()) + str(c.get(f"/api/track/{tk['reference_no']}/").json())
    for word in ("confidence", "priority", "policy", "similar", "sentiment", "embedding", "trace", "audit", "method", "model"):
        assert word not in blob.lower(), word
    sid = c.post("/api/chat/session/", {"language": "en"}, format="json").json()["session_id"]
    draft = c.post("/api/chat/message/", {"session_id": sid, "text": ROUTINE}, format="json").json()["draft"]
    assert "confidence" not in draft and "alternatives" not in draft and "method" not in draft


# ============================ officers: masked contact, logged reveal ============================
def _officer_for(g, make_user, email="off@example.com"):
    o, _ = make_user(email, role="OFFICER", department=g.department.name)
    return o, api_for(o)


def test_officers_see_the_contact_masked_and_a_reveal_is_logged(make_user):
    u = verified_citizen(make_user)
    g = Grievance.objects.get(reference_no=chat_file(api_for(u))["reference_no"])
    o, c = _officer_for(g, make_user)
    contact = c.get(f"/api/grievances/{g.reference_no}/").json()["contact"]
    assert "9876500010" not in str(contact) and "cit@example.com" not in str(contact) and contact["can_reveal"]
    assert c.post(f"/api/grievances/{g.reference_no}/contact/", {}, format="json").status_code == 400  # a reason is needed
    assert c.post(f"/api/grievances/{g.reference_no}/contact/", {"reason": "ok"}, format="json").status_code == 400
    assert not AuditLog.objects.filter(action="contact_revealed").exists()
    r = c.post(f"/api/grievances/{g.reference_no}/contact/", {"reason": "Need the exact lane to send the repair crew"}, format="json")
    assert r.status_code == 200 and r.json()["phone"].endswith("9876500010") and r.json()["email"] == "cit@example.com"
    row = AuditLog.objects.get(action="contact_revealed")
    assert row.target == g.reference_no and row.actor_name == o.get_username() and "repair crew" in row.reasoning


def test_contact_is_not_revealed_for_confidential_complaints_or_without_consent(make_user):
    u = verified_citizen(make_user)
    c = api_for(u)
    sensitive = Grievance.objects.get(reference_no=chat_file(c, HARASSMENT)["reference_no"])
    assert sensitive.identity_hiding
    o, oc = _officer_for(sensitive, make_user)
    assert oc.post(f"/api/grievances/{sensitive.reference_no}/contact/", {"reason": "Need to call her"}, format="json").status_code == 403
    plain = Grievance.objects.get(reference_no=chat_file(c, consent=False)["reference_no"])
    assert not plain.consent_to_contact
    o2, oc2 = _officer_for(plain, make_user, "off2@example.com")
    assert oc2.post(f"/api/grievances/{plain.reference_no}/contact/", {"reason": "Need to call"}, format="json").status_code == 403
    assert not AuditLog.objects.filter(action="contact_revealed").exists()


def test_nothing_an_officer_can_open_gives_away_the_filers_identity_without_a_reveal(make_user):
    """Name, mobile number and e-mail must not turn up anywhere in the case detail: not in the audit trail, the timeline or the photos."""
    from django.contrib.auth import get_user_model

    u = verified_citizen(make_user, "zorro.quill@example.com", "+919876543217")
    get_user_model().objects.filter(pk=u.pk).update(first_name="Zorro", last_name="Quillfeather")
    c = api_for(u)
    ref = chat_file(c)["reference_no"]
    assert send_photo(c, f"/api/track/{ref}/photos/", noisy_jpeg(21)).status_code in (200, 201)
    g = Grievance.objects.get(reference_no=ref)
    o, oc = _officer_for(g, make_user)
    dump = str(oc.get(f"/api/grievances/{ref}/").json()) + str(oc.get("/api/grievances/", {"page_size": 100}).json())
    for secret in ("Zorro", "Quillfeather", "zorro.quill", "9876543217", "98765 43217"):
        assert secret not in dump, secret
    assert not AuditLog.objects.filter(target=ref, actor="CITIZEN").exclude(actor_name="").exists()


def test_an_officer_of_another_department_cannot_reveal_anything(make_user):
    g = make_grievance(ROUTINE)
    other, _ = make_user("health@example.com", role="OFFICER", department="Health")
    if g.department and "health" in g.department.name.lower():
        pytest.skip("same department")
    assert api_for(other).post(f"/api/grievances/{g.reference_no}/contact/", {"reason": "curious about this"}, format="json").status_code == 404


# ============================ the human-review step ============================
def _review_case(make_user):
    u = verified_citizen(make_user)
    g = Grievance.objects.get(reference_no=chat_file(api_for(u), SENSITIVE_WIRE)["reference_no"])
    assert g.status == Status.UNDER_HUMAN_REVIEW and g.requires_human_review
    return u, g


def test_accepting_the_routing_records_the_review_and_tells_the_citizen_without_naming_the_officer(make_user):
    u, g = _review_case(make_user)
    o, c = _officer_for(g, make_user)
    r = c.post(f"/api/grievances/{g.reference_no}/review/", {"decision": "ACCEPT", "note": "Looks right"}, format="json")
    assert r.status_code == 200
    g.refresh_from_db()
    assert g.reviewed_at and g.reviewed_by_id == o.pk and g.status == Status.ROUTED
    assert AuditLog.objects.filter(action="human_review_accept", target=g.reference_no, actor="HUMAN_OFFICER").exists()
    public = str(api_for(u).get(f"/api/track/{g.reference_no}/").json())
    assert "reviewed" in public.lower() or "checked" in public.lower()
    assert o.get_username() not in public and "Looks right" not in public


def test_reassigning_moves_the_case_and_a_bad_decision_is_refused(make_user):
    from core.models import Department

    u, g = _review_case(make_user)
    o, c = _officer_for(g, make_user)
    assert c.post(f"/api/grievances/{g.reference_no}/review/", {"decision": "MAYBE"}, format="json").status_code == 400
    target = Department.objects.exclude(pk=g.department_id).first()
    sup, _ = make_user("sup@example.com", role="SUPERVISOR")
    r = api_for(sup).post(f"/api/grievances/{g.reference_no}/review/", {"decision": "REASSIGN", "department_id": target.department_id}, format="json")
    assert r.status_code == 200
    g.refresh_from_db()
    assert g.department_id == target.pk and g.reviewed_at


def test_review_is_for_staff_of_that_department_only_and_not_for_closed_cases(make_user):
    u, g = _review_case(make_user)
    assert api_for(u).post(f"/api/grievances/{g.reference_no}/review/", {"decision": "ACCEPT"}, format="json").status_code in (401, 403)
    other, _ = make_user("other@example.com", role="OFFICER", department="Health" if "health" not in g.department.name.lower() else "Revenue")
    assert api_for(other).post(f"/api/grievances/{g.reference_no}/review/", {"decision": "ACCEPT"}, format="json").status_code == 404
    o, c = _officer_for(g, make_user)
    c.post(f"/api/grievances/{g.reference_no}/status/", {"status": "CLOSED", "note": "done"}, format="json")
    assert c.post(f"/api/grievances/{g.reference_no}/review/", {"decision": "ACCEPT"}, format="json").status_code == 409


def test_the_desk_counts_what_needs_a_person(make_user):
    u, g = _review_case(make_user)
    o, c = _officer_for(g, make_user)
    assert c.get("/api/stats/").json()["needs_review"] >= 1
    c.post(f"/api/grievances/{g.reference_no}/review/", {"decision": "ACCEPT"}, format="json")
    assert c.get("/api/stats/").json()["needs_review"] == 0


# ============================ where a photo came from ============================
def test_a_photo_reused_by_another_account_raises_a_signal_only_officers_see(make_user):
    a = verified_citizen(make_user, "a@example.com", "+919876500011")
    b = verified_citizen(make_user, "b@example.com", "+919876500012")
    ref_a = chat_file(api_for(a))["reference_no"]
    ref_b = chat_file(api_for(b))["reference_no"]
    data = noisy_jpeg(7)
    assert send_photo(api_for(a), f"/api/track/{ref_a}/photos/", data).status_code in (200, 201)
    assert send_photo(api_for(b), f"/api/track/{ref_b}/photos/", data).status_code in (200, 201)
    g = Grievance.objects.get(reference_no=ref_b)
    o, c = _officer_for(g, make_user)
    prov = c.get(f"/api/grievances/{ref_b}/").json()["photos"][0]["provenance"]
    codes = {s["code"] for s in prov["signals"]}
    assert "reused_other_account" in codes and prov["level"] == "alert"
    assert "cannot prove" in prov["note"].lower()  # signals, never a verdict
    citizen_view = str(api_for(b).get(f"/api/track/{ref_b}/").json()).lower()
    assert "provenance" not in citizen_view and "reused" not in citizen_view and ref_a not in citizen_view


def test_a_photo_without_camera_data_or_location_is_flagged_for_a_person_to_weigh(make_user):
    u = verified_citizen(make_user)
    ref = chat_file(api_for(u))["reference_no"]
    send_photo(api_for(u), f"/api/track/{ref}/photos/", noisy_jpeg(9))
    g = Grievance.objects.get(reference_no=ref)
    o, c = _officer_for(g, make_user)
    prov = c.get(f"/api/grievances/{ref}/").json()["photos"][0]["provenance"]
    codes = {s["code"] for s in prov["signals"]}
    assert {"no_camera_data", "location_not_shared"} <= codes and prov["level"] == "warn"
    assert c.get(f"/api/grievances/{ref}/").json()["photos"][0]["uploaded_by_verified"] is True


def test_a_device_far_from_the_complaint_is_flagged_and_a_near_one_is_not(make_user):
    u = verified_citizen(make_user)
    far = chat_file(api_for(u))["reference_no"]  # ROUTINE says Bhokar
    g = Grievance.objects.get(reference_no=far)
    assert g.taluka == "Bhokar"
    send_photo(api_for(u), f"/api/track/{far}/photos/", noisy_jpeg(11), lat="28.61", lng="77.20", accuracy="30")  # Delhi
    near = Attachment.objects.get(grievance=g).provenance
    assert "device_far_from_place" in {s["code"] for s in near["signals"]} or "device_outside_district" in {s["code"] for s in near["signals"]}
    ref2 = chat_file(api_for(u), "Big pothole on the main road near Bhokar bus stand, bikes are slipping every day")["reference_no"]
    send_photo(api_for(u), f"/api/track/{ref2}/photos/", noisy_jpeg(12), lat="19.2178", lng="77.6694", accuracy="20")
    ok = Attachment.objects.get(grievance__reference_no=ref2).provenance
    assert not ({"device_far_from_place", "device_outside_district", "location_not_shared"} & {s["code"] for s in ok["signals"]})


def test_staff_photos_are_never_scored_for_the_citizen(make_user):
    u = verified_citizen(make_user)
    ref = chat_file(api_for(u))["reference_no"]
    g = Grievance.objects.get(reference_no=ref)
    o, c = _officer_for(g, make_user)
    assert send_photo(c, f"/api/grievances/{ref}/photos/", noisy_jpeg(5), kind="AFTER").status_code in (200, 201)
    photo = api_for(u).get(f"/api/track/{ref}/").json()["photos"][0]
    assert not ({"check", "provenance"} & set(photo))


# ============================ device position ============================
def test_a_shared_position_is_stored_with_the_nearest_taluka_and_hidden_from_the_citizens_record(make_user):
    u = verified_citizen(make_user)
    tk = chat_file(api_for(u), location={"lat": 19.2178, "lng": 77.6694, "accuracy": 18})
    g = Grievance.objects.get(reference_no=tk["reference_no"])
    assert g.geo_lat == pytest.approx(19.2178, abs=1e-3) and g.nearest_taluka == "Bhokar" and g.geo_accuracy_m == 18
    o, c = _officer_for(g, make_user)
    loc = c.get(f"/api/grievances/{g.reference_no}/").json()["location"]
    assert loc["nearest_taluka"] == "Bhokar" and loc["matches_claim"] is True
    assert "geo" not in str(api_for(u).get(f"/api/track/{g.reference_no}/").json()).lower()


def test_no_position_is_fine_and_nonsense_is_ignored(make_user):
    u = verified_citizen(make_user)
    for bad in (None, {"lat": "abc", "lng": 1}, {"lat": 999, "lng": 5}, "here"):
        kw = {} if bad is None else {"location": bad}
        g = Grievance.objects.get(reference_no=chat_file(api_for(u), **kw)["reference_no"])
        assert g.geo_lat is None and g.nearest_taluka == ""


def test_a_confidential_complaint_never_exposes_a_position(make_user):
    u = verified_citizen(make_user)
    g = Grievance.objects.get(reference_no=chat_file(api_for(u), HARASSMENT, location={"lat": 19.2, "lng": 77.6})["reference_no"])
    o, c = _officer_for(g, make_user)
    assert c.get(f"/api/grievances/{g.reference_no}/").json()["location"] is None


def test_the_browser_may_use_location_for_this_site_only():
    pp = Client().get("/")["Permissions-Policy"]
    assert "geolocation=(self)" in pp and "camera=()" in pp


# ============================ language ============================
@pytest.mark.parametrize("lang,word", [("hi", "समस्या"), ("mr", "समस्या")])
def test_the_public_pages_follow_the_chosen_language(lang, word):
    c = Client()
    assert c.post("/lang/", {"lang": lang, "next": "/"}).status_code == 302
    html = c.get("/").content.decode()
    assert f'lang="{lang}"' in html and word in html
    assert "Create account" not in html  # navigation is translated too


def test_the_api_answers_in_the_chosen_language(make_user):
    u = verified_citizen(make_user)
    c = api_for(u)
    tk = chat_file(c)
    en = c.get(f"/api/track/{tk['reference_no']}/", {"lang": "en"}).json()
    hi = c.get(f"/api/track/{tk['reference_no']}/", {"lang": "hi"}).json()
    assert en["status_label"] != hi["status_label"] and en["category"] != hi["category"]
    cats_en = {x["category_id"]: x["label"] for x in c.get("/api/categories/", {"lang": "en"}).json()}
    cats_mr = {x["category_id"]: x["label"] for x in c.get("/api/categories/", {"lang": "mr"}).json()}
    assert len(cats_en) == len(cats_mr) == 30 and all(cats_en[k] != cats_mr[k] for k in cats_en)
    r = c.get("/i18n/hi.json")
    assert r.status_code == 200 and "nav.report" in r.json()
    # errors speak the reader's language too
    visitor = APIClient()
    msgs = {l: visitor.post("/api/chat/session/?lang=" + l, {}, format="json").json()["error"] for l in ("en", "hi", "mr")}
    assert len(set(msgs.values())) == 3 and "सा" in msgs["hi"] + msgs["mr"]


def test_codes_really_go_out_when_a_mail_server_exists(settings):
    """With an e-mail backend configured the code travels by e-mail and is never shown on the page."""
    from django.core import mail

    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    c = Client()
    c.post("/accounts/signup/", {**GOOD, "email": "mail@example.com", "phone": "9876522222"})
    assert c.session.get("otp_demo_email") is None
    sent = [m for m in mail.outbox if "mail@example.com" in m.to]
    assert sent and re.search(r"\b\d{6}\b", sent[0].body)
    page = c.get("/accounts/verify/").content.decode()
    assert sent[0].body.split("code is ")[1][:6] not in page
    u = Profile.objects.get(phone="+919876522222").user
    code = re.search(r"\b(\d{6})\b", sent[0].body).group(1)
    c.post("/accounts/verify/", {"channel": "email", "action": "check", "code": code})
    assert fresh(u).email_verified

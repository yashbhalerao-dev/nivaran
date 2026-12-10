"""Photos: what is accepted, what is removed, who may add them, and that the AI comparison never decides anything."""
import io
import random

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from rest_framework.test import APIClient

from agents import images, media, vision
from grievances.models import Attachment, AuditLog, Status

from .conftest import HARASSMENT, ROUTINE, make_grievance

pytestmark = pytest.mark.django_db


def picture(seed=1, size=(320, 240), fmt="JPEG", exif=False):
    """A noisy picture, so it is not 'blank'. With exif=True it carries GPS coordinates and a camera make."""
    rnd = random.Random(seed)
    im = Image.new("RGB", size)
    im.putdata([(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256)) for _ in range(size[0] * size[1])])
    buf = io.BytesIO()
    kwargs = {}
    if exif:
        ex = Image.Exif()
        ex[0x010F] = "TestCam"
        ex[0x8825] = {1: "N", 2: (19.0, 9.0, 0.0), 3: "E", 4: (77.0, 36.0, 0.0)}
        kwargs["exif"] = ex
    im.save(buf, fmt, **kwargs)
    return buf.getvalue()


def touched_up(seed):
    """The same scene with a patch changed, as if the work had been done in one corner."""
    im = Image.open(io.BytesIO(picture(seed)))
    im.paste((10, 10, 10), (0, 0, 120, 100))
    buf = io.BytesIO()
    im.save(buf, "JPEG")
    return buf.getvalue()


def upload(client, url, raw, name="p.jpg", ctype="image/jpeg", **extra):
    return client.post(url, {"image": SimpleUploadedFile(name, raw, content_type=ctype), **extra}, format="multipart")


@pytest.fixture
def case():
    return make_grievance(ROUTINE)


# ---------- the image pipeline ----------
def test_exif_gps_and_camera_make_are_removed():
    raw = picture(exif=True)
    assert Image.open(io.BytesIO(raw)).getexif().get_ifd(0x8825), "test photo should carry GPS"
    out = images.process(raw)
    ex = Image.open(io.BytesIO(out.jpeg)).getexif()
    assert not ex.get_ifd(0x8825) and 0x010F not in ex
    assert b"TestCam" not in out.jpeg and b"Exif" not in out.jpeg[:64]


def test_png_and_webp_become_jpeg():
    for fmt in ("PNG", "WEBP"):
        out = images.process(picture(fmt=fmt))
        assert Image.open(io.BytesIO(out.jpeg)).format == "JPEG"


def test_large_photos_are_shrunk():
    out = images.process(picture(size=(2400, 1800)))
    assert max(out.width, out.height) == images.MAX_SIDE


@pytest.mark.parametrize("raw,why", [
    (b"", "empty"),
    (b"GIF89a" + b"\x00" * 50, "not decodable"),
    (b"<?php system($_GET['c']); ?>", "script"),
    (b"%PDF-1.4 fake", "pdf"),
    (b"\xff\xd8\xff" + b"\x00" * 20, "truncated jpeg"),
])
def test_non_images_are_rejected(raw, why):
    with pytest.raises(images.ImageRejected):
        images.process(raw)


def test_php_with_a_jpeg_header_is_rejected_or_neutralised():
    # a valid image with script appended: it is re-encoded, so the script is gone
    raw = picture() + b"<?php echo 1; ?>"
    out = images.process(raw)
    assert b"<?php" not in out.jpeg


def test_blank_and_tiny_photos_are_rejected():
    buf = io.BytesIO()
    Image.new("RGB", (300, 300), (255, 255, 255)).save(buf, "JPEG")
    with pytest.raises(images.ImageRejected, match="blank"):
        images.process(buf.getvalue())
    with pytest.raises(images.ImageRejected, match="too small"):
        images.process(picture(size=(40, 40)))


def test_oversize_upload_is_rejected_by_size():
    with pytest.raises(images.ImageRejected, match="larger than"):
        images.process(b"\xff\xd8" + b"0" * (images.MAX_UPLOAD_BYTES + 1))


def test_pixel_bomb_is_refused():
    buf = io.BytesIO()
    Image.new("L", (7000, 7000), 7).save(buf, "PNG", optimize=True)  # a few KB on the wire, 49 million pixels once decoded
    assert len(buf.getvalue()) < images.MAX_UPLOAD_BYTES
    with pytest.raises(images.ImageRejected):
        images.process(buf.getvalue())


def test_dhash_is_stable_under_resize_and_differs_between_scenes():
    a = Image.open(io.BytesIO(picture(1, (400, 300))))
    small = a.resize((200, 150))
    other = Image.open(io.BytesIO(picture(2, (400, 300))))
    assert images.hamming(images.dhash(a), images.dhash(small)) < 10
    assert images.hamming(images.dhash(a), images.dhash(other)) > 20


# ---------- citizen upload ----------
def test_citizen_adds_a_photo_to_their_complaint(api, case):
    r = upload(api, f"/api/track/{case.reference_no}/photos/", picture(exif=True))
    assert r.status_code == 201, r.content
    photo = r.json()["photos"][0]
    assert photo["kind"] == "BEFORE" and photo["url"].startswith("/media/p/") and photo["by"] == "citizen"
    att = Attachment.objects.get()
    assert att.data and att.remote_url == ""
    assert AuditLog.objects.filter(action="photo_added", target=case.reference_no).exists()
    assert not Image.open(io.BytesIO(bytes(att.data))).getexif().get_ifd(0x8825)


def test_photo_bytes_are_served_with_safe_headers(api, case):
    upload(api, f"/api/track/{case.reference_no}/photos/", picture())
    att = Attachment.objects.get()
    r = api.get(f"/media/p/{att.token}/")
    assert r.status_code == 200 and r["Content-Type"] == "image/jpeg"
    assert r["X-Content-Type-Options"] == "nosniff" and "sandbox" in r["Content-Security-Policy"]
    assert Image.open(io.BytesIO(r.content)).format == "JPEG"
    assert api.get("/media/p/not-a-real-token/").status_code == 404


def test_non_image_upload_is_a_clear_400(api, case):
    r = upload(api, f"/api/track/{case.reference_no}/photos/", b"<?php evil ?>", name="x.php", ctype="application/x-php")
    assert r.status_code == 400 and "not a readable" in r.json()["error"]
    assert not Attachment.objects.exists()


def test_missing_file_is_a_400(api, case):
    assert api.post(f"/api/track/{case.reference_no}/photos/", {}, format="multipart").status_code == 400


def test_duplicate_photo_is_refused(api, case):
    raw = picture()
    assert upload(api, f"/api/track/{case.reference_no}/photos/", raw).status_code == 201
    r = upload(api, f"/api/track/{case.reference_no}/photos/", raw)
    assert r.status_code == 400 and "already" in r.json()["error"]


def test_at_most_four_photos_per_stage(api, case):
    for i in range(4):
        assert upload(api, f"/api/track/{case.reference_no}/photos/", picture(i + 10)).status_code == 201
    assert upload(api, f"/api/track/{case.reference_no}/photos/", picture(99)).status_code == 400


def test_confidential_complaints_accept_no_photos(api):
    g = make_grievance(HARASSMENT)
    assert g.identity_hiding
    r = upload(api, f"/api/track/{g.reference_no}/photos/", picture())
    assert r.status_code == 403 and "confidential" in r.json()["error"]
    assert api.get(f"/api/track/{g.reference_no}/").json()["can_add_photo"] is False


def test_closed_complaint_takes_no_new_photo(api, case):
    case.status = Status.CLOSED
    case.save()
    assert upload(api, f"/api/track/{case.reference_no}/photos/", picture()).status_code == 409


def test_unknown_reference_is_404(api):
    assert upload(api, "/api/track/NVR-2026-999999-ZZZZ/photos/", picture()).status_code == 404


# ---------- officer upload + the AI comparison ----------
def test_officer_after_photo_is_compared_but_nothing_is_closed(officer, case):
    before = picture(1)
    upload(officer, f"/api/track/{case.reference_no}/photos/", before)
    before_status, before_flag = case.status, case.requires_human_review
    r = upload(officer, f"/api/grievances/{case.reference_no}/photos/", touched_up(1), kind="AFTER")  # same place, slightly changed
    assert r.status_code == 201, r.content
    after = [p for p in r.json()["photos"] if p["kind"] == "AFTER"][0]
    assert after["check"]["scene"] == "same" and after["check"]["opinion"] == "needs_human_check"
    case.refresh_from_db()
    assert case.status == before_status and case.requires_human_review == before_flag  # advisory only
    log = AuditLog.objects.get(action="photo_comparison", target=case.reference_no)
    assert log.actor == "AI_SYSTEM" and "never closes" in log.policy_rule


def test_reusing_the_citizens_photo_as_proof_of_work_is_flagged(officer, case):
    raw = picture(1)
    upload(officer, f"/api/track/{case.reference_no}/photos/", raw)
    r = upload(officer, f"/api/grievances/{case.reference_no}/photos/", raw, kind="AFTER")
    after = [p for p in r.json()["photos"] if p["kind"] == "AFTER"][0]
    assert after["check"]["scene"] == "identical" and "again" in after["check"]["summary"]
    assert not case.notifications.filter(subject__icontains="photo of the work").exists()  # citizen is not asked to judge it


def test_a_different_place_is_flagged_for_a_person(officer, case):
    upload(officer, f"/api/track/{case.reference_no}/photos/", picture(1))
    r = upload(officer, f"/api/grievances/{case.reference_no}/photos/", picture(2), kind="AFTER")
    after = [p for p in r.json()["photos"] if p["kind"] == "AFTER"][0]
    assert after["check"]["scene"] == "different"
    assert after["check"]["opinion"] == "needs_human_check"


def test_after_photo_without_a_before_photo_says_so(officer, case):
    r = upload(officer, f"/api/grievances/{case.reference_no}/photos/", picture(3), kind="AFTER")
    after = r.json()["photos"][0]
    assert "no photo of the problem" in after["check"]["summary"].lower()


def test_citizen_view_hides_model_internals_but_officer_sees_them(officer, case):
    upload(officer, f"/api/track/{case.reference_no}/photos/", picture(1))
    upload(officer, f"/api/grievances/{case.reference_no}/photos/", picture(1), kind="AFTER")
    pub = APIClient().get(f"/api/track/{case.reference_no}/").json()["photos"][1]
    staff = officer.get(f"/api/grievances/{case.reference_no}/").json()["photos"][1]["check"]
    assert "check" not in pub and "provenance" not in pub  # the citizen sees the photo, never the AI's opinion of it
    assert staff["distance"] is not None and staff["model"]


def test_officer_photo_needs_an_officer(api, case):
    assert upload(api, f"/api/grievances/{case.reference_no}/photos/", picture()).status_code == 403


def test_officer_photo_kind_is_validated(officer, case):
    assert upload(officer, f"/api/grievances/{case.reference_no}/photos/", picture(), kind="SIDEWAYS").status_code == 400


def test_other_departments_cannot_add_photos(make_user, case):
    other, pw = make_user("roads-other@example.com", role="OFFICER", department="Health")
    from rest_framework.test import APIClient

    c = APIClient()
    c.force_login(other)
    if case.department and "health" in case.department.name.lower():
        pytest.skip("case already belongs to Health")
    assert upload(c, f"/api/grievances/{case.reference_no}/photos/", picture()).status_code == 404


def test_photo_event_on_the_public_timeline_has_no_personal_data(officer, case):
    upload(officer, f"/api/grievances/{case.reference_no}/photos/", picture(5), kind="AFTER")
    t = APIClient().get(f"/api/track/{case.reference_no}/").json()
    msgs = " ".join(e["message"] for e in t["timeline"] if e["kind"] == "photo")
    assert "photo" in msgs.lower() and "service-key" not in msgs and "@" not in msgs


# ---------- vision unit rules ----------
def test_local_verdicts():
    h = "0000000000000000"
    assert vision.local([(h, b"")], h)["scene"] == "identical"
    assert vision.local([(h, b"")], "00000000000000ff")["scene"] == "same"  # 8 bits apart
    assert vision.local([(h, b"")], "0000000000ffffff")["scene"] == "unclear"  # 24 bits apart: neither clearly same nor clearly different
    assert vision.local([(h, b"")], "ffffffffffffffff")["scene"] == "different"
    assert all(vision.local([(h, b"")], x)["opinion"] == "needs_human_check" for x in (h, "00000000000000ff", "ffffffffffffffff"))


def test_gemini_failure_falls_back_to_local(settings, monkeypatch):
    settings.NIVARAN = {**settings.NIVARAN, "GEMINI_API_KEY": "x", "LLM_PROVIDER": "gemini"}
    monkeypatch.setattr(vision, "gemini", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("quota")))
    res = vision.compare([("0" * 16, b"b")], b"a", "0" * 16, "Pothole")
    assert res["method"] == "local-dhash" and res["closes_nothing"] and "unavailable" in res["note"]


def test_gemini_verdict_about_a_different_place_is_not_a_fix_opinion(settings, monkeypatch):
    settings.NIVARAN = {**settings.NIVARAN, "GEMINI_API_KEY": "x", "LLM_PROVIDER": "gemini"}
    monkeypatch.setattr("agents.llm._post", lambda *a, **k: {"candidates": [{"content": {"parts": [{"text": '{"same_place":"no","looks_fixed":"yes","reason":"Different road."}'}]}}]})
    res = vision.gemini([("0" * 16, b"b")], b"a", "Pothole")
    assert res["scene"] == "different" and res["opinion"] == "needs_human_check" and res["closes_nothing"]


# ---------- storage ----------
def test_cloudinary_signature_matches_the_documented_algorithm():
    # Documented example: sign(sorted "k=v" joined by &, then append secret) with SHA-1
    import hashlib

    params = {"timestamp": "1315060510", "public_id": "sample", "eager": "w_400,h_300,c_pad|w_260,h_200,c_crop"}
    expected = hashlib.sha1(("eager=w_400,h_300,c_pad|w_260,h_200,c_crop&public_id=sample&timestamp=1315060510" + "secret").encode()).hexdigest()
    assert media.sign(params, "secret") == expected


def test_cloudinary_upload_is_used_when_configured(settings, monkeypatch, api, case):
    settings.NIVARAN = {**settings.NIVARAN, "CLOUDINARY_URL": "cloudinary://KEY:SECRET@democloud"}
    calls = {}

    class R:
        status_code = 200

        @staticmethod
        def json():
            return {"secure_url": "https://res.cloudinary.com/democloud/image/upload/v1/nivaran/x.jpg", "public_id": "nivaran/x"}

    def fake_post(url, data=None, files=None, timeout=None):
        calls.update(url=url, data=data, files=files)
        return R

    monkeypatch.setattr(media.requests, "post", fake_post)
    r = upload(api, f"/api/track/{case.reference_no}/photos/", picture())
    assert r.status_code == 201
    assert calls["url"] == "https://api.cloudinary.com/v1_1/democloud/image/upload"
    assert calls["data"]["api_key"] == "KEY" and "SECRET" not in str(calls["data"]) and len(calls["data"]["signature"]) == 40
    att = Attachment.objects.get()
    assert att.remote_url.startswith("https://res.cloudinary.com/") and att.data is None
    assert r.json()["photos"][0]["url"] == att.remote_url


def test_cloudinary_failure_falls_back_to_the_database(settings, monkeypatch, api, case):
    settings.NIVARAN = {**settings.NIVARAN, "CLOUDINARY_URL": "cloudinary://KEY:SECRET@democloud"}

    def boom(*a, **k):
        raise media.requests.ConnectionError("offline")

    monkeypatch.setattr(media.requests, "post", boom)
    assert upload(api, f"/api/track/{case.reference_no}/photos/", picture()).status_code == 201
    att = Attachment.objects.get()
    assert att.data and not att.remote_url


def test_upload_is_throttled(settings, api, case):
    from rest_framework.throttling import ScopedRateThrottle

    ScopedRateThrottle.THROTTLE_RATES = {**ScopedRateThrottle.THROTTLE_RATES, "upload": "2/min"}
    try:
        codes = [upload(api, f"/api/track/{case.reference_no}/photos/", picture(40 + i)).status_code for i in range(4)]
    finally:
        ScopedRateThrottle.THROTTLE_RATES = {**ScopedRateThrottle.THROTTLE_RATES, "upload": "100000/min"}
    assert codes[:2] == [201, 201] and 429 in codes[2:]

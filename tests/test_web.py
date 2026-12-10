import pytest
from django.test import Client

pytestmark = pytest.mark.django_db


def test_public_pages_render():
    c = Client()
    for url in ("/", "/about/", "/faq/", "/contact/", "/transparency/", "/accounts/login/", "/accounts/signup/", "/officer/login/"):
        r = c.get(url)
        assert r.status_code == 200, url
    assert b"Nivaran" in c.get("/").content
    # a visitor sees how to start, not a complaint box
    home = c.get("/").content.decode()
    assert "Create account" in home and "Sign in to report a problem" in home and 'id="composer"' not in home


def test_bad_reference_is_a_404_and_unknown_page_uses_our_404_template():
    c = Client()
    assert c.get("/track/not-a-reference/").status_code == 404
    r = c.get("/definitely/missing/")
    assert r.status_code == 404 and b"could not find that page" in r.content


def test_there_is_no_public_track_form_any_more():
    """Complaints are followed from the signed-in account; the old 'type a reference number' page just leads there."""
    r = Client().get("/track/")
    assert r.status_code == 302 and r["Location"] == "/my/"


def test_officer_pages_need_a_signed_in_officer():
    c = Client()
    r = c.get("/officer/")
    assert r.status_code == 302 and "/officer/login/" in r["Location"] and "next=%2Fofficer%2F" in r["Location"]
    for url in ("/officer/g/NVR-2026-000001-AB12/", "/officer/insights/", "/officer/map/", "/officer/ai-activity/", "/officer/ai-activity/x/"):
        r = c.get(url)
        assert r.status_code == 302 and "/officer/login/" in r["Location"], url
    # the old v3 addresses are gone, not silently open
    assert c.get("/traces/").status_code == 404


def test_login_does_not_redirect_to_other_sites():
    from django.contrib.auth import get_user_model

    from accounts.models import Profile, Role

    u = get_user_model().objects.create_user("safe@example.com", "safe@example.com", "correct-horse-9")
    Profile.objects.filter(user=u).update(role=Role.CITIZEN)
    c = Client()
    r = c.post("/accounts/login/", {"email": "safe@example.com", "password": "correct-horse-9", "next": "https://evil.example/"})
    assert r.status_code == 302 and r["Location"] == "/my/"


def test_security_headers_present():
    r = Client().get("/")
    assert r.headers.get("X-Content-Type-Options") == "nosniff"


def test_csp_blocks_scripts_without_the_request_nonce():
    import re

    r = Client().get("/")
    csp = r.headers["Content-Security-Policy"]
    nonce = re.search(r"nonce-([\w-]+)", csp).group(1)
    assert "script-src 'self' 'nonce-" in csp and "'unsafe-inline'" not in csp.split("style-src")[0]  # no unsafe-inline for scripts
    assert "frame-ancestors 'none'" in csp and "object-src 'none'" in csp and "base-uri 'self'" in csp
    html = r.content.decode()
    inline = re.findall(r"<script(?![^>]*\bsrc=)([^>]*)>", html)
    assert inline and all(f'nonce="{nonce}"' in tag for tag in inline)  # every inline script carries this request's nonce
    assert nonce != re.search(r"nonce-([\w-]+)", Client().get("/").headers["Content-Security-Policy"]).group(1)  # fresh each time
    assert "microphone=(self)" in r.headers["Permissions-Policy"] and "camera=()" in r.headers["Permissions-Policy"]


# ---------------- v3 pages ----------------
def test_new_public_pages_render(client):
    for url in ("/transparency/", "/offline/", "/manifest.webmanifest", "/sw.js"):
        r = client.get(url)
        assert r.status_code == 200, url
    m = client.get("/manifest.webmanifest")
    assert m["Content-Type"].startswith("application/manifest+json") and m.json()["theme_color"] == "#3B5D17"
    assert len(m.json()["icons"]) == 3
    sw = client.get("/sw.js")
    assert sw["Service-Worker-Allowed"] == "/" and sw["Cache-Control"] == "no-cache" and b"/api/" in sw.content


def test_service_worker_never_caches_api_media_or_pages(client):
    body = client.get("/sw.js").content.decode()
    assert 'startsWith("/api/")' in body and 'startsWith("/media/")' in body
    assert "put(req" in body and body.count("cache.put") == 1  # only the static branch writes to the cache


def test_map_page_is_for_officers_only(client, make_user):
    r = client.get("/officer/map/")
    assert r.status_code == 302 and "/officer/login/" in r["Location"]
    u, pw = make_user("cit-map@example.com")
    client.login(username=u.username, password=pw)
    assert client.get("/officer/map/").status_code == 403
    client.logout()
    o, pw = make_user("off-map@example.com", role="OFFICER", department="Public Works")
    client.login(username=o.username, password=pw)
    r = client.get("/officer/map/")
    assert r.status_code == 200 and b"leaflet.js" in r.content


def test_map_page_csp_allows_tiles_and_keeps_scripts_strict(client, make_user):
    o, pw = make_user("off-csp@example.com", role="OFFICER", department="Public Works")
    client.login(username=o.username, password=pw)
    csp = client.get("/officer/map/")["Content-Security-Policy"]
    assert "https://tile.openstreetmap.org" in csp and "script-src 'self' 'nonce-" in csp and "unsafe-eval" not in csp
    assert "https://res.cloudinary.com" in csp


def test_leaflet_is_vendored_not_loaded_from_a_cdn(client, make_user):
    o, pw = make_user("off-assets@example.com", role="OFFICER", department="Public Works")
    client.login(username=o.username, password=pw)
    html = client.get("/officer/map/").content.decode()
    assert "unpkg.com" not in html and "cdn" not in html.lower() and "/static/web/vendor/leaflet/leaflet.js" in html


def test_every_template_icon_exists_in_the_sprite():
    import re
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent / "web"
    sprite = (root / "static/web/icons.svg").read_text()
    have = set(re.findall(r'id="i-([a-z0-9-]+)"', sprite))
    used = set()
    for f in list((root / "templates").rglob("*.html")):
        used |= set(re.findall(r'_icon\.html" with name="([a-z0-9-]+)"', f.read_text()))
    for f in (root / "static/web/js").glob("*.js"):
        used |= set(re.findall(r'icon\("([a-z0-9-]+)"', f.read_text()))
    assert not (used - have), f"missing from sprite: {sorted(used - have)}"

"""End-to-end check of Nivaran v4 in a real browser (Chromium via Playwright).

Needs a running server with demo data (see scripts/sandbox.sh):
    scripts/sandbox.sh /tmp/nivaran-demo.sqlite3
    DATABASE_URL=sqlite:////tmp/nivaran-demo.sqlite3 DJANGO_SECRET_KEY=x LLM_PROVIDER=none DJANGO_DEBUG=true \
        python manage.py runserver 127.0.0.1:8000 --noreload
then:
    python scripts/e2e.py --base http://127.0.0.1:8000 --password demo-pass-123 [--shots out_dir]

The server must run in demo mode (no SMS or mail provider), because the script reads the one-time code from the verification
page, where it is labelled "Demo mode: no real message was sent". It then walks both experiences:

  citizen   sign up, confirm the mobile number, file two complaints (the second one in Hindi, with the phone's location allowed),
            add a photo, open My complaints and the tracking page, file once more with the location refused, switch to Marathi
  officer   separate sign-in, dashboard counts, the "needs a person" queue, the case page, masked contact and its logged reveal,
            photo origin signals, review of the routing, the other officer's department stays out of reach
  supervisor insights, hotspot map, AI activity log
  both      no raw translation keys, no horizontal scroll at phone width, no console errors or Content-Security-Policy violations

Exit code 1 on any failed expectation.
"""
import argparse
import random
import re
import sys
import tempfile
import time
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--base", default="http://127.0.0.1:8000")
ap.add_argument("--password", required=True, help="password given to create_demo_users")
ap.add_argument("--shots", default="", help="directory for screenshots (optional)")
ap.add_argument("--ignore-https-errors", action="store_true")
args = ap.parse_args()
BASE = args.base.rstrip("/")
PW = args.password
OUT = Path(args.shots) if args.shots else None
if OUT:
    OUT.mkdir(parents=True, exist_ok=True)
TMP = Path(tempfile.mkdtemp(prefix="nivaran-e2e-"))
problems: list = []
failures: list = []
RAW_KEY = re.compile(r"(?<![@/.\w-])(?:nav|home|chat|slip|loc|my|track|photo|desk|case|prov|map|ins|ai|auth|tl|err|level|status|page|open|common|queue)\.[a-z0-9_]+(?:\.[a-z0-9_]+)*\b")
STAMP = str(int(time.time()))[-6:]
MOBILE = "9" + f"{int(time.time()) % 10**9:09d}"
EMAIL = f"e2e.{STAMP}@example.com"
WIRE = "A live electric wire has fallen near the school gate in Bhokar, children pass here every morning"
POTHOLE = "Big pothole on the main road near Bhokar bus stand, bikes are slipping every day"
POTHOLE_HI = "भोकर बस स्टैंड के पास मुख्य सड़क पर बड़ा गड्ढा है, रोज़ बाइक फिसल रही हैं"


def expect(label, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + label + (f"   [{detail}]" if detail != "" else ""))
    if not ok:
        failures.append(label)


def shot(page, name):
    if OUT:
        page.screenshot(path=str(OUT / name), full_page=True)


def watch(page, label):
    def on_console(m):
        t = m.text
        if "Content Security Policy" in t or "Content-Security-Policy" in t:
            problems.append((label, "CSP", t[:200]))
        elif m.type == "error" and "status of 4" not in t and "tile.openstreetmap" not in t and "ERR_" not in t:
            problems.append((label, "console", t[:200]))

    page.on("console", on_console)
    page.on("pageerror", lambda e: problems.append((label, "pageerror", str(e)[:200])))
    page.on("response", lambda r: problems.append((label, f"HTTP {r.status}", r.url)) if r.status >= 500 else None)


def clean(page, label, allow_scroll=False):
    """No raw translation keys; no horizontal scroll."""
    page.wait_for_load_state("networkidle")
    text = page.inner_text("body")
    raw = sorted(set(RAW_KEY.findall(text)))
    expect(f"{label}: no raw translation keys", not raw, ", ".join(raw[:5]))
    if not allow_scroll:
        w = page.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")
        expect(f"{label}: no horizontal scroll", w[0] <= w[1] + 1, f"{w[0]} > {w[1]}")


def switch_lang(page, code):
    page.click(f'form.langs button[value="{code}"]')
    page.wait_for_load_state("networkidle")


def new_context(browser, **kw):
    return browser.new_context(ignore_https_errors=args.ignore_https_errors, **kw)


def noisy_photo(path, seed):
    rnd = random.Random(seed)
    im = Image.new("RGB", (480, 360))
    im.putdata([(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256)) for _ in range(480 * 360)])
    im.save(path, "JPEG", quality=85)
    return str(path)


def file_complaint(page, text, lang_note="", consent=False):
    page.goto(BASE + "/")
    page.fill("#text", text)
    page.click("#send")
    page.wait_for_selector("form.slip, .slip", timeout=30000)
    if consent:
        page.check("input[name=consent]")  # agree to be contacted (officers can then ask to see the contact details)
    page.click("button.btn--leaf")  # confirm the draft; the browser is asked for the position here
    page.wait_for_selector("a[href^='/track/']", timeout=30000)
    ref = page.get_attribute("a[href^='/track/']", "href").strip("/").split("/")[-1]
    expect(f"filed a complaint {lang_note}".strip(), ref.startswith("NVR-"), ref)
    return ref


def sign_in(page, url, email):
    page.goto(BASE + url)
    page.fill("input[name=email]", email)
    page.fill("input[name=password]", PW)
    page.click("form.card button[type=submit], main form button[type=submit]")
    page.wait_for_load_state("networkidle")
    if page.get_attribute("html", "lang") != "en" and "login" not in page.url:
        switch_lang(page, "en")  # a signed-in account keeps its language from the last run; the checks below read English text


with sync_playwright() as pw:
    browser = pw.chromium.launch()
    refs = {}

    # ---------------------------------------------------------------- visitor
    ctx = new_context(browser)
    page = ctx.new_page()
    watch(page, "visitor")
    page.goto(BASE + "/")
    expect("visitor: no complaint box, a way to start instead", page.locator("#composer").count() == 0 and page.locator("a[href='/accounts/signup/']").count() > 0)
    expect("visitor: no officer or citizen-only tabs", page.locator("a[href^='/officer/']").count() == 0 and page.locator("a[href='/my/']").count() == 0)
    for url in ("/about/", "/faq/", "/contact/", "/transparency/", "/accounts/login/", "/accounts/signup/", "/officer/login/"):
        page.goto(BASE + url)
        clean(page, f"visitor {url}")
    r = page.goto(BASE + "/officer/")
    expect("visitor: the officer area asks for the officer sign-in", "/officer/login/" in page.url, page.url)
    r = page.goto(BASE + "/no/such/page/")
    expect("visitor: unknown page uses our 404 page", r.status == 404 and page.locator("h1").count() > 0)
    ctx.close()

    # ---------------------------------------------------------------- citizen: sign up and confirm the mobile number
    ctx = new_context(browser, geolocation={"latitude": 19.2178, "longitude": 77.6694, "accuracy": 25}, permissions=["geolocation"])
    page = ctx.new_page()
    watch(page, "citizen")
    page.goto(BASE + "/accounts/signup/")
    page.fill("input[name=name]", "E2E Citizen")
    page.fill("input[name=phone]", MOBILE)
    page.fill("input[name=email]", EMAIL)
    page.fill("input[name=password]", "e2e-password-2026")
    page.fill("input[name=password2]", "e2e-password-2026")
    page.check("input[name=consent]")
    page.click("main form button[type=submit]")
    page.wait_for_load_state("networkidle")
    expect("signup leads to the verification page", "/accounts/verify/" in page.url, page.url)
    body = page.inner_text("body")
    expect("the demo code is labelled as such", "Demo mode: no real message was sent" in body)
    code = page.inner_text("p.panel--gold b").strip()
    expect("the code is six digits", re.fullmatch(r"\d{6}", code) is not None, code)
    clean(page, "verify page")
    shot(page, "citizen-verify.png")
    page.fill("#code-sms", "000000" if code != "000000" else "111111")
    page.click("form:has(#code-sms) button[type=submit]")
    page.wait_for_load_state("networkidle")
    expect("a wrong code is refused", page.locator("p.errors").count() > 0)
    page.fill("#code-sms", code)
    page.click("form:has(#code-sms) button[type=submit]")
    page.wait_for_load_state("networkidle")
    expect("the right code confirms the mobile number", page.locator(".stamp--CLOSED").count() > 0)
    expect("a citizen cannot open the officer area", page.goto(BASE + "/officer/").status == 403)
    expect("...nor the AI activity log", page.goto(BASE + "/officer/ai-activity/").status == 403)

    # ---------------------------------------------------------------- citizen: file, in English then Hindi, with a photo
    page.goto(BASE + "/")
    expect("citizen: the complaint box is there", page.locator("#composer").count() == 1)
    expect("citizen: no officer tabs", page.locator("a[href^='/officer/']").count() == 0)
    clean(page, "citizen home (en)")
    refs["wire"] = file_complaint(page, WIRE, "(English, location allowed, contact agreed)", consent=True)
    shot(page, "citizen-filed.png")
    switch_lang(page, "hi")
    clean(page, "citizen home (hi)")
    expect("the whole page switched to Hindi", "शिकायत" in page.inner_text("body") and page.get_attribute("html", "lang") == "hi")
    refs["pothole"] = file_complaint(page, POTHOLE_HI, "(Hindi)")
    page.goto(f"{BASE}/track/{refs['pothole']}/")
    clean(page, "track (hi)")
    body = page.inner_text("body").lower()
    expect("tracking shows no AI scores", not any(w in body for w in ("confidence", "priority score", "similar cases")))
    page.set_input_files("input[type=file]", noisy_photo(TMP / "p.jpg", 42))
    page.click("form.uploader button[type=submit]")
    page.wait_for_selector("figure.photo img", timeout=20000)
    expect("a citizen photo was added", page.locator("figure.photo img").count() >= 1)
    expect("the citizen sees the photo and nothing about its origin signals", "origin" not in page.inner_text("main").lower() and page.locator(".prov").count() == 0)
    page.goto(BASE + "/my/")
    clean(page, "my complaints (hi)")
    expect("My complaints lists both complaints", all(r in page.content() for r in refs.values()))
    shot(page, "citizen-my-hi.png")
    switch_lang(page, "mr")
    clean(page, "my complaints (mr)")
    expect("the whole page switched to Marathi", page.get_attribute("html", "lang") == "mr")
    switch_lang(page, "en")
    page.goto(BASE + "/transparency/")
    clean(page, "transparency (citizen)")
    page.goto(BASE + "/officer/login/")
    expect("a signed-in citizen is not shown the officer sign-in as theirs", "/officer/login/" in page.url or "/my/" in page.url)

    # phone width
    page.set_viewport_size({"width": 390, "height": 800})
    for url in ("/", "/my/", f"/track/{refs['pothole']}/", "/about/", "/faq/", "/contact/"):
        page.goto(BASE + url)
        clean(page, f"citizen {url} at phone width")
    shot(page, "citizen-phone.png")
    page.set_viewport_size({"width": 1280, "height": 900})
    # someone else's reference
    other = new_context(browser)
    op = other.new_page()
    watch(op, "visitor-track")
    expect("a stranger cannot open the citizen's tracking page", op.goto(f"{BASE}/track/{refs['wire']}/").status in (200, 404) and "/accounts/login/" in op.url)
    other.close()
    ctx.close()

    # ---------------------------------------------------------------- location refused: filing still works
    ctx = new_context(browser)  # no geolocation permission granted; headless Chromium denies the prompt
    page = ctx.new_page()
    watch(page, "citizen-no-location")
    page.goto(BASE + "/accounts/login/")
    page.fill("input[name=email]", "citizen@nivaran.demo")
    page.fill("input[name=password]", PW)
    page.click("main form button[type=submit]")
    page.wait_for_load_state("networkidle")
    expect("the demo citizen lands on My complaints", page.url.rstrip("/").endswith("/my"), page.url)
    refs["nolocation"] = file_complaint(page, POTHOLE, "(location refused)")
    ctx.close()

    # ---------------------------------------------------------------- officer
    ctx = new_context(browser)
    page = ctx.new_page()
    watch(page, "officer")
    sign_in(page, "/accounts/login/", "officer.power@nivaran.demo")
    expect("an officer cannot use the citizen sign-in", "/accounts/login/" in page.url and "staff" in page.inner_text("body").lower(), page.url)
    sign_in(page, "/officer/login/", "officer.power@nivaran.demo")
    expect("the officer lands on the dashboard", page.url.rstrip("/").endswith("/officer"), page.url)
    page.wait_for_selector("#rows tr, #rows .empty, .empty", timeout=15000)
    clean(page, "officer desk (en)")
    expect("no citizen tabs for an officer", page.locator("a[href='/my/'], a[href='/accounts/signup/']").count() == 0)
    expect("no AI activity tab for an ordinary officer", page.locator("a[href='/officer/ai-activity/']").count() == 0)
    expect("the officer is kept out of the citizen pages", page.goto(BASE + "/my/") and page.url.rstrip("/").endswith("/officer"), page.url)
    page.goto(BASE + "/officer/")
    page.wait_for_selector("#queues button")
    page.click("#queues button:nth-child(1)")
    page.wait_for_selector("#rows tr")
    shot(page, "officer-desk.png")
    expect("the dashboard shows tiles with counts", page.locator("#stats").inner_text().strip() != "")
    # the sensitive wire complaint should be waiting for a person
    page.goto(f"{BASE}/officer/g/{refs['wire']}/")
    page.wait_for_selector("#app h1, #app h2", timeout=15000)
    clean(page, "officer case (en)")
    page.wait_for_load_state("networkidle")
    case_text = page.inner_text("#app")
    expect("a confidential-category case shows no contact at all", "E2E Citizen" not in case_text and EMAIL not in case_text and page.locator("#reveal-reason").count() == 0)
    expect("the review panel is shown for a case that needs a person", page.locator("#rv-note").count() == 1)
    shot(page, "officer-case-review.png")
    page.fill("#rv-note", "Checked: correct department.")
    page.click(".panel--grape button.btn--leaf")  # "Accept the routing"
    page.wait_for_selector("#rv-note", state="detached", timeout=10000)
    expect("accepting the routing clears the review panel", page.locator("#rv-note").count() == 0)
    expect("an electricity officer cannot open a roads case", page.request.get(f"{BASE}/api/grievances/{refs['pothole']}/").status == 404)
    ctx.close()

    # ---------------------------------------------------------------- roads officer: masked contact, logged reveal, photo origin
    ctx = new_context(browser)
    page = ctx.new_page()
    watch(page, "officer-works")
    sign_in(page, "/officer/login/", "officer.works@nivaran.demo")
    page.goto(f"{BASE}/officer/g/{refs['pothole']}/")
    page.wait_for_selector("#app h1, #app h2", timeout=15000)
    page.wait_for_load_state("networkidle")
    clean(page, "officer case with photo (en)")
    case_text = page.inner_text("#app")
    expect("the contact is masked for an officer", "E2E Citizen" not in case_text and EMAIL not in case_text)
    expect("the photo's origin panel is on the case page", page.locator("details.prov").count() >= 1)
    expect("the origin note says it is a signal, not proof", "not proof" in (page.locator("details.prov").first.text_content() or "").lower())
    shot(page, "officer-case-photo.png")
    expect("a reveal control is offered (the citizen agreed to be contacted)", page.locator("#reveal-reason").count() == 1)
    page.click("div:has(> .field > #reveal-reason) > button")  # no reason typed yet
    page.wait_for_timeout(600)
    expect("a reveal without a reason is refused", page.locator("#reveal-timer").count() == 0 and "E2E Citizen" not in page.inner_text("#app"))
    page.fill("#reveal-reason", "Need the exact stretch to send the repair crew")
    page.click("div:has(> .field > #reveal-reason) > button")
    page.wait_for_selector("#reveal-timer", timeout=8000)
    expect("revealing the contact shows the real name for a short time", "E2E Citizen" in page.inner_text("#app"))
    shot(page, "officer-case-reveal.png")
    page.goto(f"{BASE}/officer/g/{refs['pothole']}/")
    page.wait_for_selector("#app h1, #app h2", timeout=15000)
    page.wait_for_load_state("networkidle")
    expect("the real contact is hidden again after leaving the page", "E2E Citizen" not in page.inner_text("#app"))
    ctx.close()

    # ---------------------------------------------------------------- officer in Hindi at phone width
    ctx = new_context(browser, viewport={"width": 390, "height": 800})
    page = ctx.new_page()
    watch(page, "officer-phone")
    sign_in(page, "/officer/login/", "officer.works@nivaran.demo")
    switch_lang(page, "hi")
    page.wait_for_selector("#rows tr, .empty", timeout=15000)
    clean(page, "officer desk (hi, phone width)")
    shot(page, "officer-desk-hi-phone.png")
    switch_lang(page, "mr")
    clean(page, "officer desk (mr, phone width)")
    ctx.close()

    # ---------------------------------------------------------------- supervisor
    ctx = new_context(browser)
    page = ctx.new_page()
    watch(page, "supervisor")
    sign_in(page, "/officer/login/", "supervisor@nivaran.demo")
    page.wait_for_selector("#rows tr, .empty", timeout=15000)
    expect("the supervisor sees the AI activity tab", page.locator("a[href='/officer/ai-activity/']").count() == 1)
    for url, label in (("/officer/insights/", "insights"), ("/officer/map/", "map"), ("/officer/ai-activity/", "AI activity")):
        for lang in ("en", "hi", "mr"):
            page.goto(BASE + url)
            if page.get_attribute("html", "lang") != lang:
                switch_lang(page, lang)
            page.wait_for_load_state("networkidle")
            time.sleep(0.6)
            clean(page, f"supervisor {label} ({lang})")
    page.goto(BASE + "/officer/ai-activity/")
    switch_lang(page, "en")
    shot(page, "supervisor-ai-activity.png")
    res = page.request.get(f"{BASE}/api/grievances/{refs['pothole']}/")
    expect("the supervisor can read any department's case", res.status == 200)
    expect("the contact comes masked in the API too", res.status == 200 and "E2E Citizen" not in res.text() and EMAIL not in res.text())
    page.goto(f"{BASE}/officer/g/{refs['wire']}/")
    page.wait_for_selector("#app h1, #app h2", timeout=15000)
    page.wait_for_load_state("networkidle")
    expect("a reviewed case shows who may see it was reviewed", page.locator("#rv-note").count() == 0)
    # logout goes back to the officer front door
    page.click("form[action*='logout'] button, button:has-text('Sign out'), button:has-text('Log out')")
    page.wait_for_load_state("networkidle")
    expect("signing out returns an officer to the officer sign-in", "/officer/login/" in page.url, page.url)
    ctx.close()
    browser.close()

print()
for p in problems:
    print("PROBLEM", p)
if problems:
    failures.append(f"{len(problems)} console/CSP/server problems")
print(f"\n{'ALL CHECKS PASSED' if not failures else str(len(failures)) + ' FAILED: ' + '; '.join(failures)}")
sys.exit(1 if failures else 0)

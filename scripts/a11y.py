#!/usr/bin/env python3
"""Accessibility scan with axe-core (WCAG 2.1 A and AA rules) over the pages of every role and language, in a real browser.

    npm install axe-core                      # once, anywhere
    python scripts/a11y.py --base http://127.0.0.1:8000 --axe node_modules/axe-core/axe.min.js --password demo-pass-123

Needs a running server with the demo data (scripts/sandbox.sh). Scans visitor pages, the signed-in citizen's pages, the officer
and supervisor pages (each in English, Hindi and Marathi) and the main pages at phone width.
Exit code 1 if any violation is found. Axe covers roughly a third of WCAG; keyboard and screen-reader testing is still needed.
"""
import argparse
import sys

from playwright.sync_api import sync_playwright

LANGS = ("en", "hi", "mr")
PUBLIC = [("/", "Home (visitor)"), ("/transparency/", "Open figures"), ("/about/", "About"), ("/faq/", "Help"), ("/contact/", "Contact"),
          ("/accounts/login/", "Citizen sign in"), ("/accounts/signup/", "Sign up"), ("/officer/login/", "Officer sign in"), ("/offline/", "Offline page")]
CITIZEN = [("/", "Home (citizen, chat)"), ("/my/", "My complaints"), ("/accounts/verify/", "Verify mobile")]
STAFF = [("/officer/", "Officer dashboard"), ("/officer/map/", "Hotspot map"), ("/officer/insights/", "Deadlines and bottlenecks"), ("/officer/ai-activity/", "AI activity")]


def scan(page, axe_src, url, label, tags):
    page.goto(url)
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(600)
    page.add_script_tag(content=axe_src)
    result = page.evaluate("(tags) => axe.run(document, { runOnly: { type: 'tag', values: tags } })", tags)
    bad = result["violations"]
    print(f"{'FAIL' if bad else 'ok  '} {label} ({len(result['passes'])} rules passed)")
    for v in bad:
        print(f"    {v['impact']}: {v['id']} - {v['help']}")
        for n in v["nodes"][:3]:
            print(f"       {n['target']}")
    return len(bad)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8000")
    ap.add_argument("--axe", default="node_modules/axe-core/axe.min.js")
    ap.add_argument("--password", required=True, help="password given to create_demo_users")
    args = ap.parse_args()
    base = args.base.rstrip("/")
    axe_src = open(args.axe, encoding="utf-8").read()
    tags = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"]
    total = 0
    with sync_playwright() as p:
        browser = p.chromium.launch()

        def context(lang, **kw):
            ctx = browser.new_context(bypass_csp=True, **kw)  # CSP off only so axe can be injected
            ctx.add_cookies([{"name": "nv_lang", "value": lang, "url": base}])
            return ctx

        def sign_in(page, url, email):
            page.goto(base + url)
            page.fill("input[name=email]", email)
            page.fill("input[name=password]", args.password)
            page.click("main form button[type=submit]")
            page.wait_for_load_state("networkidle")

        ref = ""
        for lang in LANGS:
            page = context(lang, viewport={"width": 1280, "height": 900}).new_page()
            for path, label in PUBLIC:
                total += scan(page, axe_src, base + path, f"[{lang}] {label}", tags)
            page = context(lang, viewport={"width": 1280, "height": 900}).new_page()
            sign_in(page, "/accounts/login/", "citizen@nivaran.demo")
            if not ref:
                ref = (page.request.get(f"{base}/api/me/grievances/").json().get("results") or [{}])[0].get("reference_no", "")
            pages = [x for x in CITIZEN if x[0] != "/accounts/verify/"] + ([(f"/track/{ref}/", "Tracking page")] if ref else [])
            for path, label in pages:
                total += scan(page, axe_src, base + path, f"[{lang}] {label}", tags)
            page = context(lang, viewport={"width": 1280, "height": 900}).new_page()
            sign_in(page, "/officer/login/", "supervisor@nivaran.demo")
            pages = list(STAFF) + ([(f"/officer/g/{ref}/", "Officer case page")] if ref else [])
            for path, label in pages:
                total += scan(page, axe_src, base + path, f"[{lang}] {label}", tags)
        for lang in LANGS:
            page = context(lang, viewport={"width": 390, "height": 844}, is_mobile=True).new_page()
            total += scan(page, axe_src, base + "/", f"[{lang}] Home on a phone", tags)
            sign_in(page, "/officer/login/", "officer.works@nivaran.demo")
            total += scan(page, axe_src, base + "/officer/", f"[{lang}] Officer dashboard on a phone", tags)
        browser.close()
    print(f"\n{total} violation type(s).")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())

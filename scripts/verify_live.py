#!/usr/bin/env python3
"""Check every external service Nivaran can use, with your own keys, and say plainly what works.

    python scripts/verify_live.py                 # reads the environment, and .env if present
    python scripts/verify_live.py --env /path/to/private.env

Nothing is written to your accounts except one small test trace in Langfuse (named "verify_live"). Secrets are never printed.
A service whose keys are not set is skipped. The exit code is 1 if any configured service fails.
"""
from __future__ import annotations

import argparse
import os
import smtplib
import ssl
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import requests

RESULTS: list[tuple[str, str, str]] = []


def record(name: str, status: str, detail: str = "") -> None:
    RESULTS.append((name, status, detail))
    mark = {"PASS": "PASS", "FAIL": "FAIL", "SKIP": "skip"}[status]
    print(f"[{mark}] {name}" + (f": {detail}" if detail else ""), flush=True)


def load_env(path: str | None) -> None:
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    if path:
        load_dotenv(path, override=True)
    elif Path(".env").exists():
        load_dotenv(".env")


def get(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def short(exc: Exception) -> str:
    """A message safe to print: the exception type and status, never a URL that might carry a key."""
    resp = getattr(exc, "response", None)
    return f"{type(exc).__name__}" + (f" (HTTP {resp.status_code})" if resp is not None else "")


# ---------------------------------------------------------------------------------------------------
def check_gemini() -> None:
    key = get("GEMINI_API_KEY")
    if not key:
        return record("Gemini text model", "SKIP", "GEMINI_API_KEY not set"), record("Gemini embeddings", "SKIP", "GEMINI_API_KEY not set")
    model = get("GEMINI_MODEL", "gemini-2.5-flash")
    base = "https://generativelanguage.googleapis.com/v1beta/models"
    t = time.time()
    try:
        r = requests.post(f"{base}/{model}:generateContent", headers={"x-goog-api-key": key}, timeout=30,
                          json={"contents": [{"role": "user", "parts": [{"text": "Reply with the single word OK."}]}], "generationConfig": {"temperature": 0}})
        r.raise_for_status()
        text = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
        record("Gemini text model", "PASS", f"{model} answered {text[:20]!r} in {time.time() - t:.1f}s")
    except Exception as exc:
        detail = short(exc)
        resp = getattr(exc, "response", None)
        if resp is not None:
            try:
                detail += f" - {resp.json()['error']['message'][:160]}"
            except Exception:
                pass
        record("Gemini text model", "FAIL", f"{model}: {detail}")
    emodel, dim = get("GEMINI_EMBED_MODEL", "gemini-embedding-001"), int(get("GEMINI_EMBED_DIM", "768"))
    try:
        r = requests.post(f"{base}/{emodel}:batchEmbedContents", headers={"x-goog-api-key": key}, timeout=30,
                          json={"requests": [{"model": f"models/{emodel}", "content": {"parts": [{"text": "pothole on the main road"}]}, "outputDimensionality": dim}]})
        r.raise_for_status()
        n = len(r.json()["embeddings"][0]["values"])
        record("Gemini embeddings", "PASS" if n == dim else "FAIL", f"{emodel} returned {n} numbers (expected {dim})")
    except Exception as exc:
        record("Gemini embeddings", "FAIL", f"{emodel}: {short(exc)}")


def check_langfuse() -> None:
    pk, sk = get("LANGFUSE_PUBLIC_KEY"), get("LANGFUSE_SECRET_KEY")
    host = (get("LANGFUSE_HOST") or "https://cloud.langfuse.com").rstrip("/")
    if not (pk and sk):
        return record("Langfuse keys", "SKIP", "LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY not set")
    auth = (pk, sk)
    project = get("LANGFUSE_PROJECT_ID")
    try:
        r = requests.get(f"{host}/api/public/projects", auth=auth, timeout=15)
        r.raise_for_status()
        data = r.json().get("data") or []
        found = data[0]["id"] if data else ""
        name = data[0].get("name", "") if data else ""
        record("Langfuse login", "PASS", f"project {name!r}, id {found}")
        project = project or found
        if found and get("LANGFUSE_PROJECT_ID") and get("LANGFUSE_PROJECT_ID") != found:
            record("Langfuse project id", "FAIL", f"LANGFUSE_PROJECT_ID is {get('LANGFUSE_PROJECT_ID')} but these keys belong to {found}")
        else:
            print(f"      LANGFUSE_PROJECT_ID is optional: the app finds {found or 'it'} by itself.")
    except Exception as exc:
        return record("Langfuse login", "FAIL", short(exc))
    tid = uuid.uuid4().hex
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    batch = [{"id": uuid.uuid4().hex, "type": "trace-create", "timestamp": now,
              "body": {"id": tid, "name": "verify_live", "timestamp": now, "input": {"check": "connectivity"}, "output": {"ok": True}, "tags": ["nivaran", "verify"], "public": True}}]
    try:
        r = requests.post(f"{host}/api/public/ingestion", json={"batch": batch}, auth=auth, timeout=15)
        body = r.json() if r.content else {}
        ok = r.status_code in (200, 201, 207) and not body.get("errors")
        record("Langfuse trace upload", "PASS" if ok else "FAIL", f"HTTP {r.status_code}" + ("" if ok else f" {str(body.get('errors'))[:150]}"))
        if ok and project:
            print(f"      Public trace link (works once the trace is processed, a few seconds): {host}/project/{project}/traces/{tid}")
    except Exception as exc:
        record("Langfuse trace upload", "FAIL", short(exc))


def check_database() -> None:
    url = get("DATABASE_URL")
    if not url:
        return record("Database", "SKIP", "DATABASE_URL not set (the app uses SQLite)")
    if not url.startswith(("postgres://", "postgresql://")):
        return record("Database", "SKIP", "not a PostgreSQL URL")
    try:
        import psycopg
    except ImportError:
        return record("Database", "FAIL", "psycopg is not installed (pip install 'psycopg[binary]')")
    host = url.split("@")[-1].split("/")[0]
    pooled = "-pooler" in host
    try:
        with psycopg.connect(url, connect_timeout=15, prepare_threshold=None) as conn, conn.cursor() as cur:
            cur.execute("select version(), current_database()")
            version, dbname = cur.fetchone()
            cur.execute("select count(*) from information_schema.tables where table_schema = 'public'")
            tables = cur.fetchone()[0]
        record("Database", "PASS", f"{version.split(',')[0]}, database {dbname}, {tables} tables, {'pooled' if pooled else 'direct'} connection")
        if tables == 0:
            print("      The database is empty. Run: python manage.py migrate && python manage.py load_seed_data")
        if not pooled:
            print("      Tip: on Vercel use the pooled (-pooler) URL for the app and the direct URL for migrations.")
    except Exception as exc:
        record("Database", "FAIL", short(exc))


def check_cloudinary() -> None:
    url = get("CLOUDINARY_URL")
    cloud, key, secret = get("CLOUDINARY_CLOUD_NAME"), get("CLOUDINARY_API_KEY"), get("CLOUDINARY_API_SECRET")
    if url.startswith("cloudinary://"):
        creds, _, cloud = url[len("cloudinary://"):].partition("@")
        key, _, secret = creds.partition(":")
    if not (cloud and key and secret):
        return record("Cloudinary", "SKIP", "not configured (photos are stored in the database instead)")
    try:
        r = requests.get(f"https://api.cloudinary.com/v1_1/{cloud}/ping", auth=(key, secret), timeout=15)
        record("Cloudinary", "PASS" if r.status_code == 200 else "FAIL", f"cloud {cloud!r}: HTTP {r.status_code}")
    except Exception as exc:
        record("Cloudinary", "FAIL", short(exc))


def check_email() -> None:
    host = get("EMAIL_HOST")
    if not host:
        return record("Email (SMTP)", "SKIP", "EMAIL_HOST not set (messages are recorded in the app only)")
    port = int(get("EMAIL_PORT", "587"))
    try:
        if get("EMAIL_USE_SSL").lower() in ("1", "true", "yes"):
            s = smtplib.SMTP_SSL(host, port, timeout=15, context=ssl.create_default_context())
        else:
            s = smtplib.SMTP(host, port, timeout=15)
            s.ehlo()
            if get("EMAIL_USE_TLS", "true").lower() in ("1", "true", "yes"):
                s.starttls(context=ssl.create_default_context())
                s.ehlo()
        if get("EMAIL_HOST_USER"):
            s.login(get("EMAIL_HOST_USER"), get("EMAIL_HOST_PASSWORD"))
        s.quit()
        record("Email (SMTP)", "PASS", f"logged in to {host}:{port} (no mail sent)")
    except Exception as exc:
        record("Email (SMTP)", "FAIL", short(exc))


def check_twilio() -> None:
    sid, token = get("TWILIO_ACCOUNT_SID"), get("TWILIO_AUTH_TOKEN")
    if not (sid and token):
        return record("WhatsApp (Twilio)", "SKIP", "not configured (WhatsApp messages are recorded as simulated)")
    try:
        r = requests.get(f"https://api.twilio.com/2010-04-01/Accounts/{sid}.json", auth=(sid, token), timeout=15)
        record("WhatsApp (Twilio)", "PASS" if r.status_code == 200 else "FAIL", f"account {r.json().get('status', '?') if r.status_code == 200 else 'HTTP ' + str(r.status_code)}")
    except Exception as exc:
        record("WhatsApp (Twilio)", "FAIL", short(exc))


def check_app(url: str) -> None:
    try:
        r = requests.get(url.rstrip("/") + "/api/health/", timeout=20)
        r.raise_for_status()
        j = r.json()
        record("Deployed app", "PASS", f"{url} is up; llm={j.get('llm_provider')}, embeddings={j.get('embedder')}, langfuse={j.get('langfuse')}")
    except Exception as exc:
        record("Deployed app", "FAIL", short(exc))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--env", help="path of an env file with your keys")
    ap.add_argument("--app-url", help="also check a deployed copy, e.g. https://your-app.vercel.app")
    args = ap.parse_args()
    load_env(args.env)
    check_gemini()
    check_langfuse()
    check_database()
    check_cloudinary()
    check_email()
    check_twilio()
    if args.app_url:
        check_app(args.app_url)
    failed = [n for n, s, _ in RESULTS if s == "FAIL"]
    print(f"\n{sum(s == 'PASS' for _, s, _ in RESULTS)} passed, {len(failed)} failed, {sum(s == 'SKIP' for _, s, _ in RESULTS)} skipped.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

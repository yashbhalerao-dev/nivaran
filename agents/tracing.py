"""Lightweight tracing: spans per agent step, stored in our DB and mirrored to Langfuse.

Personal data is redacted *before* anything is stored or exported (emails, phone numbers, contact fields),
so the public trace viewer and a public Langfuse link never expose complainant identities.
"""
from __future__ import annotations

import logging
import re
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone

from django.conf import settings

log = logging.getLogger(__name__)

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PHONE = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)")
# The reference number's secret suffix is the key to the public tracking page, so it must never reach a trace.
_REF = re.compile(r"(NVR-\d{4}-\d{6})-[A-Za-z0-9]{4}")
_SENSITIVE_KEYS = {"contact_name", "contact_phone", "contact_email", "name", "phone", "email", "password", "token", "secret", "api_key", "authorization"}


def redact(obj, depth: int = 0):
    if depth > 8:
        return "…"
    if isinstance(obj, str):
        return _REF.sub(r"\1-••••", _PHONE.sub("[phone]", _EMAIL.sub("[email]", obj)))[:4000]
    if isinstance(obj, dict):
        return {k: ("[redacted]" if k in _SENSITIVE_KEYS else redact(v, depth + 1)) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [redact(v, depth + 1) for v in obj][:60]
    if isinstance(obj, (int, float, bool)) or obj is None:
        return obj
    return str(obj)[:500]


def _now() -> datetime:
    return datetime.now(timezone.utc)


# Fields that carry the complainant's own words / place. Scrubbed from traces of sensitive cases, and from all
# traces when NIVARAN_PUBLIC_TRACE_TEXT=0, so a public trace link never exposes personal content.
SCRUB_KEYS = {"text", "query", "description", "original_text", "summary", "locality", "taluka", "rationale"}


def scrub(obj, depth: int = 0):
    if depth > 8:
        return obj
    if isinstance(obj, dict):
        return {k: ("[withheld]" if k in SCRUB_KEYS and v else scrub(v, depth + 1)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [scrub(v, depth + 1) for v in obj]
    return obj


def masked_ref(ref: str) -> str:
    return ref.rsplit("-", 1)[0] + "-••••" if ref.count("-") >= 3 else ref


class SpanHandle:
    def __init__(self, record: dict):
        self.rec = record

    def output(self, value) -> None:
        self.rec["output"] = redact(value)

    def meta(self, **kw) -> None:
        self.rec["metadata"].update(redact(kw))

    def level(self, level: str) -> None:
        self.rec["level"] = level


class Tracer:
    """Usage::

        tr = Tracer("grievance_pipeline", grievance_ref="NVR-2026-000001")
        with tr.span("policy_agent", agent="PolicyAgent", input={...}) as sp:
            ...
            sp.output({...})
        tr.finish(output={...})
    """

    def __init__(self, name: str, grievance_ref: str = "", session_id: str = "", input=None, metadata=None):
        self.trace_id = uuid.uuid4().hex
        self.name = name
        self.grievance_ref = grievance_ref
        self.session_id = session_id
        self.input = redact(input)
        self.metadata = redact(metadata or {})
        self.started = _now()
        self.spans: list[dict] = []
        self._stack: list[str] = []
        self.status = "ok"
        self.protect = False  # set True for sensitive / identity-hiding cases -> free text is withheld

    @contextmanager
    def span(self, name: str, agent: str = "", input=None, kind: str = "span"):
        rec = {
            "span_id": uuid.uuid4().hex[:16], "parent_id": self._stack[-1] if self._stack else "",
            "seq": len(self.spans), "name": name, "agent": agent, "kind": kind, "started_at": _now(),
            "ended_at": None, "level": "DEFAULT", "input": redact(input), "output": None, "metadata": {},
        }
        self.spans.append(rec)
        self._stack.append(rec["span_id"])
        try:
            yield SpanHandle(rec)
        except Exception as exc:
            rec["level"] = "ERROR"
            rec["metadata"]["error"] = str(exc)[:300]
            self.status = "error"
            raise
        finally:
            rec["ended_at"] = _now()
            self._stack.pop()

    def finish(self, output=None, status: str | None = None) -> str:
        from .models import SpanRecord, TraceRecord

        ended = _now()
        self.status = status or self.status
        if self.protect or not settings.NIVARAN.get("PUBLIC_TRACE_TEXT", True):
            self.input = scrub(self.input)
            output = scrub(output)
            for s in self.spans:
                s["input"], s["output"] = scrub(s["input"]), scrub(s["output"])
        try:
            trace = TraceRecord.objects.create(
                trace_id=self.trace_id, name=self.name, grievance_ref=self.grievance_ref, session_id=self.session_id,
                started_at=self.started, ended_at=ended, status=self.status, input=self.input,
                output=redact(output), metadata=self.metadata,
            )
            SpanRecord.objects.bulk_create([SpanRecord(trace=trace, **s) for s in self.spans])
        except Exception:  # tracing must never break the request
            log.exception("could not persist trace")
            return self.trace_id
        try:
            if _export_langfuse(self, ended, redact(output)):
                TraceRecord.objects.filter(trace_id=self.trace_id).update(langfuse_exported=True)
        except Exception:
            log.exception("langfuse export failed")
        return self.trace_id


def langfuse_enabled() -> bool:
    cfg = settings.NIVARAN
    return bool(cfg["LANGFUSE_PUBLIC_KEY"] and cfg["LANGFUSE_SECRET_KEY"])


_PROJECT = {"id": "", "tried_at": float("-inf")}  # -inf: never tried (time.monotonic() starts at boot, so 0.0 would mean "tried just now" on a fresh machine)


def langfuse_project_id() -> str:
    """LANGFUSE_PROJECT_ID if set, otherwise asked from Langfuse once with the project's own keys (and remembered).

    A failed lookup is not repeated for a minute, so an outage cannot slow every page down."""
    cfg = settings.NIVARAN
    if cfg["LANGFUSE_PROJECT_ID"]:
        return cfg["LANGFUSE_PROJECT_ID"]
    if _PROJECT["id"] or not langfuse_enabled() or time.monotonic() - _PROJECT["tried_at"] < 60:
        return _PROJECT["id"]
    _PROJECT["tried_at"] = time.monotonic()
    try:
        import requests

        r = requests.get(cfg["LANGFUSE_HOST"].rstrip("/") + "/api/public/projects", auth=(cfg["LANGFUSE_PUBLIC_KEY"], cfg["LANGFUSE_SECRET_KEY"]), timeout=5)
        if r.status_code == 200:
            data = r.json().get("data") or []
            if data and data[0].get("id"):
                _PROJECT["id"] = str(data[0]["id"])
    except Exception as exc:
        log.warning("could not look up the langfuse project id: %s", type(exc).__name__)
    return _PROJECT["id"]


def langfuse_trace_url(trace_id: str) -> str:
    pid = langfuse_project_id()
    return f"{settings.NIVARAN['LANGFUSE_HOST'].rstrip('/')}/project/{pid}/traces/{trace_id}" if pid else ""


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def build_langfuse_batch(tr: Tracer, ended: datetime, output) -> list[dict]:
    cfg = settings.NIVARAN
    batch = [{
        "id": uuid.uuid4().hex, "type": "trace-create", "timestamp": _iso(tr.started),
        "body": {
            "id": tr.trace_id, "name": tr.name, "timestamp": _iso(tr.started), "input": tr.input, "output": output,
            "metadata": {**tr.metadata, "grievance_ref": masked_ref(tr.grievance_ref)}, "sessionId": tr.session_id or None,
            "tags": ["nivaran"], "public": bool(cfg["LANGFUSE_PUBLIC_TRACES"]),
        },
    }]
    for s in tr.spans:
        body = {
            "id": s["span_id"], "traceId": tr.trace_id, "name": s["name"], "startTime": _iso(s["started_at"]),
            "endTime": _iso(s["ended_at"] or ended), "input": s["input"], "output": s["output"],
            "metadata": {**s["metadata"], "agent": s["agent"]}, "level": s["level"],
        }
        if s["parent_id"]:
            body["parentObservationId"] = s["parent_id"]
        if s["kind"] == "generation":
            body["model"] = s["metadata"].get("model")
            etype = "generation-create"
        else:
            etype = "span-create"
        batch.append({"id": uuid.uuid4().hex, "type": etype, "timestamp": _iso(s["started_at"]), "body": body})
    return batch


def _export_langfuse(tr: Tracer, ended: datetime, output) -> bool:
    if not langfuse_enabled():
        return False
    import requests

    cfg = settings.NIVARAN
    resp = requests.post(
        cfg["LANGFUSE_HOST"].rstrip("/") + "/api/public/ingestion",
        json={"batch": build_langfuse_batch(tr, ended, output)},
        auth=(cfg["LANGFUSE_PUBLIC_KEY"], cfg["LANGFUSE_SECRET_KEY"]),
        timeout=8,
    )
    if resp.status_code == 207:  # multi-status: accepted unless the body lists errors
        try:
            errors = resp.json().get("errors") or []
        except ValueError:
            errors = []
        if errors:
            log.warning("langfuse rejected %d event(s): %s", len(errors), str(errors[0])[:200])
            return False
        return True
    if resp.status_code >= 300:
        log.warning("langfuse ingestion returned %s: %s", resp.status_code, resp.text[:200])
        return False
    return True

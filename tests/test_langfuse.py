"""Langfuse export: payload shape, the 207 multi-status reply, and finding the project id from the keys alone."""
import pytest

from agents import tracing

pytestmark = pytest.mark.django_db


class Resp:
    def __init__(self, status, body=None):
        self.status_code, self._body, self.text = status, body if body is not None else {}, str(body)

    def json(self):
        if self._body is None:
            raise ValueError
        return self._body


@pytest.fixture(autouse=True)
def fresh_cache():
    tracing._PROJECT.update(id="", tried_at=float("-inf"))
    yield
    tracing._PROJECT.update(id="", tried_at=float("-inf"))


@pytest.fixture
def keys(settings):
    settings.NIVARAN = {**settings.NIVARAN, "LANGFUSE_PUBLIC_KEY": "pk-test", "LANGFUSE_SECRET_KEY": "sk-test", "LANGFUSE_PROJECT_ID": "", "LANGFUSE_HOST": "https://lf.example"}


def tracer():
    tr = tracing.Tracer("grievance_pipeline", grievance_ref="NVR-2026-000009-ABCD", input={"text": "hello"})
    with tr.span("intake_agent", agent="IntakeAgent", kind="generation") as sp:
        sp.meta(model="gemini-test")
        sp.output({"category": "C001"})
    with tr.span("policy_agent", agent="PolicyAgent"):
        pass
    return tr


def test_batch_has_trace_and_typed_spans_and_never_the_reference_secret():
    batch = tracing.build_langfuse_batch(tracer(), tracing._now(), {"ok": True})
    kinds = [e["type"] for e in batch]
    assert kinds == ["trace-create", "generation-create", "span-create"]
    body = batch[0]["body"]
    assert body["public"] is True and "ABCD" not in str(batch) and body["metadata"]["grievance_ref"].endswith("••••")
    assert batch[1]["body"]["model"] == "gemini-test" and batch[1]["body"]["traceId"] == body["id"]


def test_project_id_from_settings_needs_no_call(settings, monkeypatch):
    settings.NIVARAN = {**settings.NIVARAN, "LANGFUSE_PUBLIC_KEY": "pk", "LANGFUSE_SECRET_KEY": "sk", "LANGFUSE_PROJECT_ID": "proj1", "LANGFUSE_HOST": "https://lf.example/"}
    monkeypatch.setattr("requests.get", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no network call expected")))
    assert tracing.langfuse_trace_url("t1") == "https://lf.example/project/proj1/traces/t1"


def test_project_id_is_discovered_once_and_remembered(keys, monkeypatch):
    calls = []

    def fake_get(url, auth=None, timeout=None):
        calls.append((url, auth))
        return Resp(200, {"data": [{"id": "cm123", "name": "x"}]})

    monkeypatch.setattr("requests.get", fake_get)
    assert tracing.langfuse_trace_url("t9") == "https://lf.example/project/cm123/traces/t9"
    assert tracing.langfuse_trace_url("t10").endswith("/project/cm123/traces/t10")
    assert len(calls) == 1 and calls[0][0] == "https://lf.example/api/public/projects" and calls[0][1] == ("pk-test", "sk-test")


def test_failed_lookup_is_not_retried_for_a_minute(keys, monkeypatch):
    calls = []
    monkeypatch.setattr("requests.get", lambda *a, **k: calls.append(1) or (_ for _ in ()).throw(ConnectionError("down")))
    assert tracing.langfuse_trace_url("t") == "" and tracing.langfuse_trace_url("t") == ""
    assert len(calls) == 1


def test_no_keys_means_no_lookup_and_no_link(settings, monkeypatch):
    settings.NIVARAN = {**settings.NIVARAN, "LANGFUSE_PUBLIC_KEY": "", "LANGFUSE_SECRET_KEY": "", "LANGFUSE_PROJECT_ID": ""}
    monkeypatch.setattr("requests.get", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no call")))
    assert tracing.langfuse_trace_url("t") == "" and not tracing.langfuse_enabled()


@pytest.mark.parametrize("status,body,ok", [
    (201, {}, True), (200, {}, True), (207, {"successes": [{"id": "1"}], "errors": []}, True),
    (207, {"successes": [], "errors": [{"id": "1", "status": 400, "message": "bad"}]}, False),
    (401, {"message": "unauthorized"}, False), (500, {}, False),
])
def test_export_result_follows_the_reply(keys, monkeypatch, status, body, ok):
    monkeypatch.setattr("requests.post", lambda *a, **k: Resp(status, body))
    assert tracing._export_langfuse(tracer(), tracing._now(), {"ok": 1}) is ok


def test_export_sends_basic_auth_to_the_ingestion_endpoint(keys, monkeypatch):
    seen = {}

    def fake_post(url, json=None, auth=None, timeout=None):
        seen.update(url=url, auth=auth, n=len(json["batch"]))
        return Resp(207, {"successes": [], "errors": []})

    monkeypatch.setattr("requests.post", fake_post)
    assert tracing._export_langfuse(tracer(), tracing._now(), None)
    assert seen == {"url": "https://lf.example/api/public/ingestion", "auth": ("pk-test", "sk-test"), "n": 3}


def test_finish_marks_the_trace_exported_only_on_success(keys, monkeypatch):
    from agents.models import TraceRecord

    monkeypatch.setattr("requests.post", lambda *a, **k: Resp(207, {"errors": []}))
    tr = tracer()
    tr.finish(output={"ok": 1})
    assert TraceRecord.objects.get(trace_id=tr.trace_id).langfuse_exported is True
    monkeypatch.setattr("requests.post", lambda *a, **k: Resp(401, {}))
    tr2 = tracer()
    tr2.finish(output={"ok": 1})
    assert TraceRecord.objects.get(trace_id=tr2.trace_id).langfuse_exported is False

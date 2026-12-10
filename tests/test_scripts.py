"""The helper scripts and the demonstration-data command."""
import importlib.util
import os
from pathlib import Path

import pytest
import requests

from grievances.models import AuditLog, Grievance, IncidentGroup, Status

ROOT = Path(__file__).resolve().parent.parent
SECRETS = ["AIzaSy-test-gemini-SECRET-1", "sk-lf-test-langfuse-SECRET-2", "pk-lf-test-public-3", "pa55w0rd-test-database-SECRET-4",
           "cloudinary-test-SECRET-5", "twilio-test-SECRET-6", "smtp-test-SECRET-7"]


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_verify_live_skips_what_is_not_configured(monkeypatch, capsys):
    for var in ("GEMINI_API_KEY", "LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY", "DATABASE_URL", "CLOUDINARY_URL", "CLOUDINARY_CLOUD_NAME",
                "EMAIL_HOST", "TWILIO_ACCOUNT_SID"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr("sys.argv", ["verify_live.py", "--env", str(ROOT / "does-not-exist.env")])
    mod = load_script("verify_live")
    assert mod.main() == 0
    out = capsys.readouterr().out
    assert "0 failed" in out and "[FAIL]" not in out


def test_verify_live_never_prints_a_key_even_when_every_call_fails(monkeypatch, capsys):
    env = {"GEMINI_API_KEY": SECRETS[0], "LANGFUSE_SECRET_KEY": SECRETS[1], "LANGFUSE_PUBLIC_KEY": SECRETS[2],
           "DATABASE_URL": f"postgresql://user:{SECRETS[3]}@ep-test-pooler.example.com/db", "CLOUDINARY_URL": f"cloudinary://key:{SECRETS[4]}@cloud",
           "TWILIO_ACCOUNT_SID": "ACtest", "TWILIO_AUTH_TOKEN": SECRETS[5], "EMAIL_HOST": "smtp.example.invalid", "EMAIL_HOST_USER": "u", "EMAIL_HOST_PASSWORD": SECRETS[6]}
    for k, v in env.items():
        monkeypatch.setenv(k, v)

    def boom(*a, **k):  # an error text that carries every secret, as a careless library might
        raise requests.ConnectionError("failed: " + " ".join(SECRETS) + " " + " ".join(str(x) for x in a))

    monkeypatch.setattr(requests, "post", boom)
    monkeypatch.setattr(requests, "get", boom)
    import psycopg

    monkeypatch.setattr(psycopg, "connect", boom)
    import smtplib

    monkeypatch.setattr(smtplib, "SMTP", boom)
    monkeypatch.setattr(smtplib, "SMTP_SSL", boom)
    monkeypatch.setattr("sys.argv", ["verify_live.py", "--env", str(ROOT / "does-not-exist.env")])
    mod = load_script("verify_live")
    assert mod.main() == 1  # failing services give a failing exit code
    captured = capsys.readouterr()
    text = captured.out + captured.err
    leaked = [s for s in SECRETS if s in text]
    assert not leaked, f"printed a secret: {leaked}"
    assert "[FAIL]" in text


@pytest.mark.django_db
def test_the_demonstration_data_shows_every_behaviour(settings):
    from django.core.management import call_command

    call_command("create_demo_cases", stdout=open(os.devnull, "w"))
    assert Grievance.objects.count() >= 12
    assert Grievance.objects.filter(auto_resolved=True, status=Status.RESOLVED_PENDING).exists()  # a routine case handled end to end, pending the citizen
    sensitive = Grievance.objects.filter(sensitive=True)
    assert sensitive.exists() and not sensitive.filter(auto_resolved=True).exists() and all(g.requires_human_review for g in sensitive)
    assert IncidentGroup.objects.filter(members__isnull=False).distinct().exists()  # duplicate reports grouped
    assert Grievance.objects.filter(recurrence_count__gte=3).exists()  # a recurring problem
    assert Grievance.objects.filter(sla_alerted_at__isnull=False).exists()  # a deadline alert
    assert AuditLog.objects.filter(action__icontains="escalat").exists()
    assert not Grievance.objects.filter(status__in=["REJECTED"]).exists()


@pytest.mark.django_db
def test_load_seed_data_if_empty_loads_into_an_empty_database_and_skips_a_loaded_one(monkeypatch, capsys):
    from django.core.management import call_command

    from core.management.commands import load_seed_data as cmd
    from core.models import Category

    calls = []
    monkeypatch.setattr(cmd, "load_all", lambda *a, **k: calls.append((a, k)) or {"categories": 0})
    assert Category.objects.exists()  # the test database is seeded
    call_command("load_seed_data", "--if-empty")
    assert calls == [] and "already loaded" in capsys.readouterr().out
    monkeypatch.setattr(Category.objects, "exists", lambda: False)  # as in a brand-new database
    call_command("load_seed_data", "--if-empty")
    assert len(calls) == 1


def test_the_container_entrypoint_migrates_and_loads_data_before_starting_the_server():
    text = (ROOT / "scripts" / "docker-entrypoint.sh").read_text().splitlines()
    commands = [ln.strip() for ln in text if ln.strip() and not ln.startswith(("#", "set "))]
    assert commands == ["python manage.py migrate --noinput", "python manage.py load_seed_data --if-empty", 'exec "$@"']

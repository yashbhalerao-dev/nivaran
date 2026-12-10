import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse

from accounts.models import Profile, Role
from grievances.models import Grievance, Status

pytestmark = pytest.mark.django_db


def enable_demo_login(settings):
    settings.NIVARAN = {**settings.NIVARAN, "DEMO_LOGIN_ENABLED": True}


def test_seed_demo_data_is_additive_and_idempotent():
    from django.core.management import call_command

    existing = Grievance.objects.create(
        channel="api",
        original_text="A water pipe is leaking near our lane.",
        description="A water pipe is leaking near our lane.",
    )
    call_command("seed_demo_data")
    call_command("seed_demo_data")

    users = get_user_model().objects.filter(username__endswith="@nivaran.demo")
    assert users.filter(profile__role=Role.CITIZEN).count() == 15
    assert users.filter(profile__role=Role.OFFICER).count() == 3
    assert users.filter(profile__role=Role.SUPERVISOR).count() == 2
    assert Grievance.objects.filter(channel="demo_seed").count() == 40
    assert Grievance.objects.filter(channel="demo_seed").values("category_id").distinct().count() > 1
    assert set(Grievance.objects.filter(channel="demo_seed").values_list("status", flat=True)) == {
        Status.SUBMITTED, Status.UNDER_HUMAN_REVIEW, Status.ROUTED, Status.RESOLVED_PENDING, Status.CLOSED,
    }
    assert Grievance.objects.filter(pk=existing.pk).exists()


def test_demo_cards_are_opt_in_and_signed_in_users_do_not_see_them(client, settings, make_user):
    response = client.get("/")
    assert b"Explore the Live Demo" not in response.content

    enable_demo_login(settings)
    response = client.get("/")
    html = response.content.decode()
    assert html.count('action="/accounts/demo-login/"') == 4
    assert "Water Supply Officer" in html and "Public Works Officer" in html

    citizen, _ = make_user("already-signed-in@example.com")
    client.force_login(citizen)
    assert b"Explore the Live Demo" not in client.get("/").content


@pytest.mark.parametrize(
    ("account", "username", "role", "location"),
    [
        ("citizen", "demo.citizen.01@nivaran.demo", Role.CITIZEN, "/my/"),
        ("water", "demo.officer.water@nivaran.demo", Role.OFFICER, "/officer/"),
        ("works", "demo.officer.works@nivaran.demo", Role.OFFICER, "/officer/"),
        ("supervisor", "demo.supervisor.01@nivaran.demo", Role.SUPERVISOR, "/officer/"),
    ],
)
def test_demo_login_uses_django_session_and_routes_to_role_dashboard(settings, account, username, role, location):
    from django.core.management import call_command

    call_command("seed_demo_data")
    enable_demo_login(settings)
    client = Client()
    response = client.post(reverse("demo_login"), {"account": account})

    assert response.status_code == 302 and response["Location"] == location
    user = get_user_model().objects.get(pk=client.session["_auth_user_id"])
    assert user.username == username
    assert user.profile.role == role


def test_demo_login_requires_csrf_and_is_disabled_by_default(settings):
    client = Client(enforce_csrf_checks=True)
    response = client.get("/")
    token = client.cookies["csrftoken"].value
    assert b"Explore the Live Demo" not in response.content
    assert client.post(reverse("demo_login"), {"account": "citizen"}).status_code == 403
    assert client.post(
        reverse("demo_login"), {"account": "citizen"}, HTTP_X_CSRFTOKEN=token,
    ).status_code == 404

    enable_demo_login(settings)
    assert client.post(
        reverse("demo_login"), {"account": "not-a-demo-user"}, HTTP_X_CSRFTOKEN=token,
    ).status_code == 404


def test_seeded_citizens_are_verified_but_demo_passwords_cannot_be_guessed():
    from django.core.management import call_command

    call_command("seed_demo_data")
    citizen = get_user_model().objects.get(username="demo.citizen.01@nivaran.demo")
    assert citizen.profile.phone_verified
    assert not citizen.has_usable_password()
    assert Profile.objects.filter(user=citizen, role=Role.CITIZEN).exists()


def test_demo_staff_are_scoped_to_synthetic_grievances_and_sla_sweep(settings):
    from datetime import timedelta

    from django.core.management import call_command
    from django.utils import timezone
    from rest_framework.test import APIClient

    from agents.models import TraceRecord
    from core.models import Category
    from grievances.models import AuditLog, DEMO_CHANNEL

    call_command("seed_demo_data")
    enable_demo_login(settings)
    category = Category.objects.filter(department__name__icontains="Water Supply").first()
    now = timezone.now()
    real_grievance = Grievance.objects.create(
        channel="api",
        original_text="A real water complaint that must not appear in the demo.",
        description="A real water complaint that must not appear in the demo.",
        category=category,
        department=category.department,
        status=Status.ROUTED,
        created_at=now - timedelta(days=10),
        due_at=now - timedelta(days=1),
    )
    AuditLog.objects.create(actor="SYSTEM", action="real_case", target=real_grievance.reference_no)
    TraceRecord.objects.create(
        trace_id="real-case-trace",
        name="real case trace",
        grievance_ref=real_grievance.reference_no,
        started_at=now,
    )
    supervisor = get_user_model().objects.get(username="demo.supervisor.01@nivaran.demo")
    api = APIClient()
    api.force_authenticate(supervisor)

    listed = api.get("/api/grievances/").json()
    assert all(row["reference_no"] != real_grievance.reference_no for row in listed["results"])
    assert api.get(f"/api/grievances/{real_grievance.reference_no}/").status_code == 404
    assert api.get("/api/stats/").json()["total"] == 40
    assert api.get("/api/audit-logs/").json()["count"] == 0
    assert api.get("/api/traces/").json()["count"] == 0
    assert api.get("/api/traces/real-case-trace/").status_code == 404

    expected_open = Grievance.objects.filter(channel=DEMO_CHANNEL).exclude(status=Status.CLOSED).count()
    result = api.post("/api/sla/run/", {}, format="json")
    assert result.status_code == 200 and result.json()["checked"] == expected_open
    real_grievance.refresh_from_db()
    assert real_grievance.escalated_at is None


def test_demo_citizen_cannot_file_or_view_non_demo_complaints(settings):
    from django.core.management import call_command
    from rest_framework.test import APIClient

    call_command("seed_demo_data")
    enable_demo_login(settings)
    real_grievance = Grievance.objects.create(
        channel="api",
        original_text="A real unowned complaint hidden from the demo account.",
        description="A real unowned complaint hidden from the demo account.",
    )
    citizen = get_user_model().objects.get(username="demo.citizen.01@nivaran.demo")
    api = APIClient()
    api.force_authenticate(citizen)

    assert api.get(f"/api/track/{real_grievance.reference_no}/").status_code == 404
    response = api.post("/api/chat/session/", {}, format="json")
    assert response.status_code == 403 and "read-only" in response.json()["error"]
    assert api.post("/api/me/delete/", {}, format="json").status_code == 403
    page = Client()
    page.force_login(citizen)
    home = page.get("/").content.decode()
    assert 'id="composer"' not in home and "read only" in home

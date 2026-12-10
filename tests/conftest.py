import pytest
from rest_framework.test import APIClient


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup, django_db_blocker):
    """Create the test DB once and load the official seed (30 categories, 800 historical cases, embeddings)."""
    with django_db_blocker.unblock():
        from core.seed import load_all

        load_all()


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def officer(api):
    api.credentials(HTTP_X_OFFICER_KEY="demo-officer")
    return api


@pytest.fixture(autouse=True)
def _clean_cache():
    from django.core.cache import cache

    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def make_user(db):
    """make_user("a@b.c", role="OFFICER", department="Public Works") -> (user, password)."""
    from django.contrib.auth import get_user_model

    from accounts.models import Profile
    from core.models import Department

    def _make(email, role="CITIZEN", department=None, password="correct-horse-9"):
        u = get_user_model().objects.create_user(email, email, password, first_name=email.split("@")[0])
        dept = Department.objects.filter(name__icontains=department).first() if department else None
        Profile.objects.filter(user=u).update(role=role, department=dept)
        return u, password

    return _make


@pytest.fixture(autouse=True)
def _officer_key(settings):
    settings.NIVARAN = {**settings.NIVARAN, "OFFICER_KEY": "demo-officer"}


ROUTINE = "Big pothole on the main road near Bhokar bus stand since last week, many bikes are slipping"
SENSITIVE_WIRE = "A live electric wire is lying open near the school in Biloli"
HARASSMENT = "Some men keep following the girls near the college in Nanded and passing comments every day"


def make_grievance(text, *, session_id="", citizen=None, contact=None, **overrides):
    """Run intake + the whole pipeline exactly as the citizen flow does (after the citizen confirmed the draft)."""
    from agents import intake, orchestrator

    d = intake.analyze(text).as_dict()
    d.update(overrides)
    contact = contact if contact is not None else {"name": "Test Citizen", "email": "citizen@example.com", "phone": "9876543210", "consent": True}
    return orchestrator.create_grievance(d, contact=contact, channel="api", citizen=citizen, session_id=session_id)

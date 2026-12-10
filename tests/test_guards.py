"""Hard guarantees that hold even if an agent misbehaves: enforced in the action layer AND on the model."""
import pytest
from django.utils import timezone

from agents import actions, chat
from grievances.models import AuditLog, PolicyViolation, Status

from .conftest import HARASSMENT, ROUTINE, SENSITIVE_WIRE, make_grievance

pytestmark = pytest.mark.django_db


def test_there_is_no_rejected_status():
    assert not any("REJECT" in v for v in Status.values)


def test_model_refuses_a_sensitive_auto_resolved_grievance():
    g = make_grievance(ROUTINE)
    g.sensitive, g.auto_resolved = True, True
    with pytest.raises(PolicyViolation):
        g.save()


def test_ai_can_never_close_anything():
    g = make_grievance(ROUTINE)
    with pytest.raises(PolicyViolation):
        actions.set_status(g, Status.CLOSED, actor="AI_SYSTEM", message="closing")
    g.refresh_from_db()
    assert g.status != Status.CLOSED


def test_ai_can_never_mark_a_sensitive_case_resolved():
    g = make_grievance(SENSITIVE_WIRE)
    with pytest.raises(PolicyViolation):
        actions.set_status(g, Status.RESOLVED_PENDING, actor="AI_SYSTEM", message="done")


def test_audit_log_is_append_only():
    entry = AuditLog.objects.create(actor="AI_SYSTEM", action="x", target="T")
    entry.reasoning = "tampered"
    with pytest.raises(PolicyViolation):
        entry.save()
    with pytest.raises(PolicyViolation):
        entry.delete()


@pytest.mark.parametrize("text", [SENSITIVE_WIRE, HARASSMENT])
def test_sensitive_complaints_stay_with_a_human_and_hide_identity(text):
    g = make_grievance(text)
    assert g.sensitive and g.requires_human_review and g.identity_hiding
    assert not g.auto_resolved
    assert g.status == Status.UNDER_HUMAN_REVIEW
    assert g.priority in {"HIGH", "CRITICAL"}
    assert not g.events.filter(to_status=Status.CLOSED).exists()


def test_routine_complaint_is_resolved_by_the_ai_but_only_pending_confirmation():
    g = make_grievance(ROUTINE, confidence=0.95)
    assert g.auto_resolved and g.status == Status.RESOLVED_PENDING
    assert g.work_orders.count() == 1 and g.work_orders.first().status == "MOCK_DISPATCHED"
    assert g.notifications.filter(channel="inapp").exists()
    assert g.ai_resolution_note.startswith("Routed to")


def test_low_confidence_goes_to_the_coordination_cell_for_human_triage():
    g = make_grievance("hmm something is wrong somewhere please look", category_id=None, confidence=0.2)
    assert g.requires_human_review and g.status == Status.UNDER_HUMAN_REVIEW and not g.auto_resolved
    assert "coordination" in g.department.name.lower()


def test_only_the_citizen_closes_and_it_is_recorded_as_the_citizen():
    g = make_grievance(ROUTINE, confidence=0.95)
    chat.citizen_confirm_resolution(g)
    g.refresh_from_db()
    assert g.status == Status.CLOSED
    assert g.events.filter(to_status=Status.CLOSED, actor="CITIZEN").exists()
    assert not g.events.filter(to_status=Status.CLOSED, actor="AI_SYSTEM").exists()


def test_a_case_that_is_not_waiting_for_confirmation_cannot_be_confirmed():
    g = make_grievance(SENSITIVE_WIRE)
    with pytest.raises(PolicyViolation):
        chat.citizen_confirm_resolution(g)


def test_dispute_reopens_for_a_human_and_dispatches_a_reopen_work_order():
    g = make_grievance(ROUTINE, confidence=0.95)
    chat.citizen_dispute_resolution(g, "Pothole is still there")
    g.refresh_from_db()
    assert g.status == Status.UNDER_HUMAN_REVIEW and g.requires_human_review and not g.auto_resolved
    assert g.work_orders.filter(kind="REOPEN").exists()
    assert g.events.filter(kind="dispute", actor="CITIZEN").exists()
    assert g.due_at > timezone.now()


def test_every_ai_audit_row_has_the_required_fields():
    g = make_grievance(ROUTINE, confidence=0.95)
    rows = AuditLog.objects.filter(target=g.reference_no, actor="AI_SYSTEM")
    assert rows.count() >= 4
    for r in rows:
        spec = r.as_spec()
        assert set(spec) == {"actor", "model", "confidence", "timestamp", "reasoning"}
        assert spec["reasoning"]


def test_reference_numbers_are_unguessable_and_unique():
    import re

    refs = {make_grievance(ROUTINE, confidence=0.95).reference_no for _ in range(5)}
    assert len(refs) == 5
    assert all(re.fullmatch(r"NVR-\d{4}-\d{6}-[A-Z0-9]{4}", r) for r in refs)

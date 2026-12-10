"""Duplicate grouping, distinct reporters, the volume cap and recurrence."""
import pytest

from agents import grouping, priority
from grievances.models import AuditLog, Grievance, IncidentGroup, Status

from .conftest import SENSITIVE_WIRE, make_grievance

pytestmark = pytest.mark.django_db

POTHOLE_A = "Big pothole on the main road near Bhokar bus stand since last week, many bikes are slipping"
POTHOLE_B = "There is a big pothole on the main road near the Bhokar bus stand, bikes are slipping every day"


def test_two_people_reporting_the_same_pothole_become_one_incident_with_two_references():
    a = make_grievance(POTHOLE_A, session_id="s1", contact={})
    b = make_grievance(POTHOLE_B, session_id="s2", contact={})
    a.refresh_from_db()
    assert a.group_id and a.group_id == b.group_id
    assert a.reference_no != b.reference_no  # nobody loses their own reference number
    assert a.group.members.count() == 2
    assert "Same incident as" in b.duplicate_note
    assert grouping.distinct_reporters(a.group) == 2
    assert b.status == a.status or {a.status, b.status} <= {Status.ROUTED, Status.RESOLVED_PENDING, Status.UNDER_HUMAN_REVIEW}
    assert AuditLog.objects.filter(target=b.reference_no, action="duplicate_grouping").exists()


def test_a_different_place_or_category_is_not_grouped():
    a = make_grievance(POTHOLE_A, session_id="s1", contact={})
    far = make_grievance("Big pothole on the main road near Kinwat bus stand since last week, many bikes are slipping", session_id="s2", contact={})
    other = make_grievance("Street light has been off for a week near Bhokar bus stand", session_id="s3", contact={})
    a.refresh_from_db()
    assert far.group_id is None and other.group_id is None and a.group_id is None


def test_the_same_person_reporting_twice_does_not_look_like_two_people(make_user):
    user, _ = make_user("repeat@example.com")
    first = make_grievance(POTHOLE_A, citizen=user, contact={})
    second = make_grievance(POTHOLE_B, citizen=user, contact={})
    first.refresh_from_db()
    assert second.group_id == first.group_id  # still the same incident...
    assert grouping.distinct_reporters(first.group) == 1  # ...but one reporter
    assert second.priority_breakdown["components"]["distinct reporters (capped)"] == 0
    assert second.priority_score == pytest.approx(first.priority_score, abs=0.1)


def test_priority_rises_with_distinct_reporters_but_volume_is_capped():
    base = make_grievance(POTHOLE_A, session_id="s0", contact={})
    first_score = base.priority_score
    last = None
    for i in range(1, 25):
        last = make_grievance(POTHOLE_B, session_id=f"s{i}", contact={})
    base.refresh_from_db()
    assert base.priority_score >= first_score  # the early reports were re-scored upward, never down
    bd = last.priority_breakdown["components"]
    assert 0 < bd["distinct reporters (capped)"] <= priority.GROUP_CAP
    # 25 reports of a pothole must not outrank a single critical safety case
    wire = make_grievance(SENSITIVE_WIRE, session_id="w", contact={})
    assert priority.RANK[wire.priority] >= priority.RANK[last.priority]
    assert wire.priority_score > last.priority_score


def test_grouping_never_changes_what_the_policy_decides():
    wire_a = make_grievance(SENSITIVE_WIRE, session_id="a", contact={})
    wire_b = make_grievance("A live electric wire is hanging open near the school in Biloli, children pass here", session_id="b", contact={})
    for g in (wire_a, wire_b):
        g.refresh_from_db()
        assert g.sensitive and g.requires_human_review and not g.auto_resolved
        assert g.status == Status.UNDER_HUMAN_REVIEW


def test_recurrence_after_three_closed_reports_escalates_to_the_coordination_cell():
    seed = make_grievance(POTHOLE_A, session_id="old", contact={})
    for i in range(3):
        old = make_grievance(POTHOLE_A, session_id=f"old{i}", contact={})
        Grievance.objects.filter(pk=old.pk).update(status=Status.CLOSED, group=None)
    Grievance.objects.filter(pk=seed.pk).update(status=Status.CLOSED, group=None)
    IncidentGroup.objects.all().delete()
    new = make_grievance(POTHOLE_A, session_id="new", contact={})
    new.refresh_from_db()
    assert new.recurrence_count >= grouping.CHRONIC_AT
    kinds = list(new.work_orders.values_list("kind", flat=True))
    assert "ESCALATION" in kinds
    assert AuditLog.objects.filter(target=new.reference_no, action="recurrence_escalation").exists()
    assert new.status != Status.CLOSED  # an escalation informs people; it never closes anything


def test_reporter_key_is_a_pseudonym_not_contact_data():
    k = grouping.reporter_key({"phone": "98765 43210", "email": "x@example.com", "consent": True})
    assert "9876543210" not in k and "x@example.com" not in k and len(k) == 20
    assert grouping.reporter_key({"phone": "9876543210", "email": "X@example.com", "consent": True}) == k  # normalised
    assert grouping.reporter_key({"phone": "9876543210", "consent": False}, "sess") != k  # no consent: falls back to the session


def test_incident_codes_never_collide_even_when_two_requests_pick_the_same_one(monkeypatch):
    from grievances.models import IncidentGroup

    first = IncidentGroup.create_next(taluka="Bhokar")
    real = IncidentGroup.next_code
    calls = []

    def stale(cls=None):  # a competing request already took the code this one computed
        calls.append(1)
        return first.code if len(calls) == 1 else real()

    monkeypatch.setattr(IncidentGroup, "next_code", classmethod(lambda cls: stale()))
    second = IncidentGroup.create_next(taluka="Bhokar")
    assert second.code != first.code and len(calls) == 2


def test_incident_code_follows_the_highest_number_not_the_count():
    from grievances.models import IncidentGroup

    a, b, c = (IncidentGroup.create_next(taluka="X") for _ in range(3))
    b.delete()  # a gap must not make the next code collide with c
    assert IncidentGroup.next_code() == f"INC-{c.code.split('-')[1]}-{int(c.code[-4:]) + 1:04d}"


def test_a_report_still_in_memory_cannot_undo_its_incident_when_it_saves_later():
    a = make_grievance(POTHOLE_A, session_id="s1", contact={})
    stale = Grievance.objects.get(pk=a.pk)  # loaded before anyone grouped it
    b = make_grievance(POTHOLE_B, session_id="s2", contact={})  # joins a's incident
    assert Grievance.objects.get(pk=a.pk).group_id == b.group_id
    stale.status = Status.UNDER_HUMAN_REVIEW
    stale.save()  # a full save with the old (empty) group value
    fresh = Grievance.objects.get(pk=a.pk)
    assert fresh.group_id == b.group_id and fresh.status == Status.UNDER_HUMAN_REVIEW  # other changes still saved, the incident kept


def test_joining_finds_a_report_that_only_became_visible_after_the_first_search():
    a = make_grievance(POTHOLE_A, session_id="s1", contact={})
    Grievance.objects.filter(pk=a.pk).update(group=None)
    b = make_grievance(POTHOLE_B, session_id="s2", contact={})
    b.refresh_from_db()
    assert grouping.join_incident(b, None)[0].pk == b.group_id  # the repeated search under the lock finds a
    assert Grievance.objects.get(pk=a.pk).group_id == b.group_id


def test_two_incident_groups_started_for_one_incident_are_merged_into_the_older():
    a = make_grievance(POTHOLE_A, session_id="s1", contact={})
    b = make_grievance(POTHOLE_B, session_id="s2", contact={})
    a.refresh_from_db()
    older = a.group
    stray = IncidentGroup.create_next(category_id=a.category_id, taluka=a.taluka)  # as if a simultaneous report had made its own group
    c = make_grievance(POTHOLE_B + " please fix", session_id="s3", contact={})
    Grievance.objects.filter(pk=c.pk).update(group=stray)
    c.refresh_from_db()
    group, _, _ = grouping.join_incident(c, a, 0.9)
    assert group.pk == older.pk
    assert set(Grievance.objects.filter(pk__in=[a.pk, b.pk, c.pk]).values_list("group_id", flat=True)) == {older.pk}
    assert not IncidentGroup.objects.filter(pk=stray.pk).exists()
    assert AuditLog.objects.filter(action="incident_merge", target=older.code).exists()

"""SLA prediction (Kaplan-Meier), early alerts, escalation and insights."""
from datetime import timedelta

import pytest
from django.utils import timezone

from agents import sla
from grievances.models import AuditLog, Grievance, Status

from .conftest import ROUTINE, SENSITIVE_WIRE, make_grievance

pytestmark = pytest.mark.django_db


# ---------- the survival maths, checked by hand ----------
def test_kaplan_meier_matches_a_hand_calculation_with_censoring():
    # days: 1 (resolved), 2 (resolved), 2 (still open = censored), 3 (resolved)
    c = sla.Curve([(1, True), (2, True), (2, False), (3, True)])
    assert c.S(0.5) == 1.0
    assert c.S(1) == pytest.approx(0.75)            # 1 of 4 resolved
    assert c.S(2) == pytest.approx(0.75 * 2 / 3)    # 3 still at risk at day 2, one resolved
    assert c.S(3) == pytest.approx(0.0)             # the last one at risk resolved
    # P(still open at day 2.5 | open at day 1) = S(2.5)/S(1) = 0.5/0.75
    assert c.breach_probability(1, 2.5) == pytest.approx(0.5 / 0.75)
    assert c.breach_probability(5, 2) == 1.0        # already past the deadline
    # given open at day 1 (S=0.75) the conditional survival must fall to 0.5, i.e. S <= 0.375: that first happens at day 3
    assert c.median_remaining(1) == pytest.approx(2.0)


def test_all_open_cases_are_right_censored_never_treated_as_resolved():
    c = sla.Curve([(10, False)] * 8)  # nothing ever resolved: no evidence of a resolution time
    assert c.S(100) == 1.0 and c.breach_probability(1, 5) == 1.0


# ---------- assessing one case ----------
def _age(g, days, due_in_days):
    now = timezone.now()
    Grievance.objects.filter(pk=g.pk).update(created_at=now - timedelta(days=days), due_at=now + timedelta(days=due_in_days))
    g.refresh_from_db()
    return g


def test_assess_reports_overdue_and_missing_data():
    g = _age(make_grievance(ROUTINE), 10, -2)
    a = sla.assess(g)
    assert a["breached"] and a["risk"] == 1.0
    g.due_at = None
    assert sla.assess(g)["risk"] is None


def test_assess_risk_uses_history_and_is_a_probability(monkeypatch):
    slow = sla.Curve([(30, True)] * 20)  # this kind of case always takes 30 days
    g = _age(make_grievance(ROUTINE), 3, 2)
    monkeypatch.setattr(sla, "_curves", lambda: {g.category_id: slow})
    a = sla.assess(g)
    assert 0.9 <= a["risk"] <= 1.0 and not a["breached"]
    fast = sla.Curve([(4, True)] * 20)  # history says these are always done by day 4, deadline is day 5
    monkeypatch.setattr(sla, "_curves", lambda: {g.category_id: fast})
    assert sla.assess(g)["risk"] < 0.1
    # a case that has outlived everything in the history is treated as high risk, not as unknowable
    gone = sla.Curve([(1, True)] * 20)
    monkeypatch.setattr(sla, "_curves", lambda: {g.category_id: gone})
    assert sla.assess(g)["risk"] > 0.9


def test_backlog_factor_is_bounded():
    swamped = {"D1": 1000, "D2": 0, "D3": 0, "D4": 0, "D5": 0}
    assert sla._backlog_factor("D1", swamped) == pytest.approx(1.3)  # capped
    assert sla._backlog_factor("D2", swamped) == pytest.approx(0.9)  # an idle desk helps a little
    assert all(0.8 <= sla._backlog_factor(d, swamped) <= 1.3 for d in swamped)
    assert sla._backlog_factor(None, {"D1": 5}) == 1.0 and sla._backlog_factor("D1", {}) == 1.0


# ---------- the sweep ----------
def test_sweep_escalates_after_a_breach_exactly_once_and_never_closes(monkeypatch):
    g = _age(make_grievance(ROUTINE), 20, -3)
    before_status = g.status
    r1 = sla.run_checks()
    g.refresh_from_db()
    assert r1["escalations"] >= 1 and g.escalated_at
    assert g.status == before_status and g.status != Status.CLOSED  # nothing was closed or rejected
    wo = list(g.work_orders.filter(kind="ESCALATION"))
    assert len(wo) == 1 and "Coordination" in wo[0].department.name
    aud = AuditLog.objects.filter(target=g.reference_no, action="sla_escalation").first()
    assert aud and aud.actor == "AI_SYSTEM" and aud.model and aud.reasoning
    assert g.notifications.filter(subject__icontains="").exists()
    assert sla.run_checks()["escalations"] == 0  # idempotent
    assert g.work_orders.filter(kind="ESCALATION").count() == 1


def test_sweep_sends_an_early_alert_before_the_deadline_once(monkeypatch):
    base = make_grievance(ROUTINE)
    monkeypatch.setattr(sla, "_curves", lambda: {base.category_id: sla.Curve([(30, True)] * 20)})
    g = _age(base, 3, 2)  # 60% of the window used, history says it will not make it
    r = sla.run_checks()
    g.refresh_from_db()
    assert r["alerts"] >= 1 and g.sla_alerted_at and g.sla_risk >= sla.ALERT_RISK
    assert g.escalated_at is None  # an alert is not an escalation
    assert g.work_orders.filter(kind="SLA_ALERT").count() == 1
    ev = g.events.filter(kind="sla_alert").first()
    assert ev and ev.actor == "AI_SYSTEM"
    assert sla.run_checks()["alerts"] == 0 and g.work_orders.filter(kind="SLA_ALERT").count() == 1


def test_no_alert_too_early_in_the_window(monkeypatch):
    base = make_grievance(ROUTINE)
    monkeypatch.setattr(sla, "_curves", lambda: {base.category_id: sla.Curve([(30, True)] * 20)})
    g = _age(base, 0.5, 4.5)  # only 10% of the window used
    assert sla.run_checks()["alerts"] == 0
    g.refresh_from_db()
    assert g.sla_alerted_at is None and g.sla_risk is not None  # risk is still refreshed for the desk


def test_sweep_skips_closed_cases():
    g = _age(make_grievance(ROUTINE), 20, -3)
    Grievance.objects.filter(pk=g.pk).update(status=Status.CLOSED)
    sla.run_checks()
    g.refresh_from_db()
    assert g.escalated_at is None


def test_sensitive_case_escalation_keeps_it_with_a_human():
    g = _age(make_grievance(SENSITIVE_WIRE), 5, -1)
    sla.run_checks()
    g.refresh_from_db()
    assert g.escalated_at and g.requires_human_review and not g.auto_resolved and g.status == Status.UNDER_HUMAN_REVIEW


# ---------- insights ----------
def test_insights_summarise_departments_and_are_scoped():
    a = _age(make_grievance(ROUTINE), 20, -3)
    make_grievance("Street light has been off for a week near the bus stand in Hadgaon")
    sla.run_checks()
    full = sla.insights()
    assert full["totals"]["overdue"] >= 1 and full["totals"]["open"] >= 2
    assert all(0 <= (c["breach_rate"]) <= 1 for c in full["slowest_categories"])
    scoped = sla.insights(Grievance.objects.filter(department_id=a.department_id))
    assert scoped["totals"]["open"] < full["totals"]["open"]
    assert {d["department_id"] for d in scoped["departments"]} == {a.department_id}
    assert any("overdue" in line for line in full["attention"])


def test_the_ais_own_administrative_step_is_not_counted_as_a_real_resolution():
    """RESOLVED_PENDING takes seconds; only cases a citizen or officer really closed may teach the curve."""
    g = make_grievance(ROUTINE)
    assert g.status == Status.RESOLVED_PENDING and g.resolved_at
    n_before = sla._curves()[g.category_id].n
    # a second AI-resolved case must not grow the sample
    make_grievance(ROUTINE)
    assert sla._curves()[g.category_id].n == n_before
    # once it is really closed it does
    Grievance.objects.filter(pk=g.pk).update(status=Status.CLOSED, resolved_at=timezone.now() + timedelta(days=4))
    assert sla._curves()[g.category_id].n == n_before + 1


def test_a_new_case_gets_a_deadline_risk_immediately_but_is_not_called_at_risk(make_user):
    from rest_framework.test import APIClient

    g = make_grievance(ROUTINE)
    assert g.sla_risk is not None and g.sla_risk_note
    make_user("s@example.com", role="SUPERVISOR")
    api = APIClient()
    api.login(username="s@example.com", password="correct-horse-9")
    assert api.get("/api/grievances/", {"at_risk": "1"}).json()["count"] == 0  # a brand-new case has not used up its window
    assert sla.insights()["totals"]["at_risk"] == 0
    Grievance.objects.filter(pk=g.pk).update(sla_alerted_at=timezone.now())  # the early warning has gone out
    assert [r["reference_no"] for r in api.get("/api/grievances/", {"at_risk": "1"}).json()["results"]] == [g.reference_no]
    assert api.get("/api/stats/").json()["at_risk"] == 1 and sla.insights()["totals"]["at_risk"] == 1

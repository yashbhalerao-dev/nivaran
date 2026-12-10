"""SLA breach prediction, early alerts, escalation and supervisor insights.

Prediction method (kept simple enough to explain on one slide):
  * For every category we build a Kaplan-Meier survival curve S(t) = P(case still unresolved after t days) from the
    historical cases (resolved cases are events; still-open cases are right-censored at the dataset's last date) plus
    every case this system has closed itself.
  * For an open case that is `elapsed` days old with an SLA of `sla` days:
        P(breach) = S(sla) / S(elapsed)            (probability it is still open at the deadline, given it is open now)
  * The odds are then nudged by the department's current backlog relative to other departments (a heuristic, capped at
    +/-30%), because a swamped desk resolves slower than the historical average.
Alerts fire BEFORE the deadline (risk >= ALERT_RISK and at least half of the SLA window used); escalation fires once
the deadline has passed. Neither action closes or rejects anything.
"""
from __future__ import annotations

import statistics
from collections import defaultdict

from django.db.models import Count
from django.utils import timezone

from core import i18n
from core.models import Category, Department, HistoricalCase
from grievances.models import OPEN_STATUSES, Grievance, Status

from . import actions

ALERT_RISK = 0.70
ALERT_AFTER_FRACTION = 0.5
_cache: dict = {"key": None, "curves": {}}


class Curve:
    """Kaplan-Meier survival curve over whole days."""

    def __init__(self, observations: list[tuple[float, bool]]):
        self.n = len(observations)
        times = sorted({t for t, ev in observations if ev})
        self.steps: list[tuple[float, float]] = []
        s = 1.0
        for t in times:
            at_risk = sum(1 for ot, _ in observations if ot >= t)
            deaths = sum(1 for ot, ev in observations if ev and ot == t)
            if at_risk:
                s *= 1 - deaths / at_risk
            self.steps.append((t, s))

    def S(self, t: float) -> float:
        s = 1.0
        for ti, si in self.steps:
            if ti <= t:
                s = si
            else:
                break
        return s

    def breach_probability(self, elapsed: float, sla: float) -> float:
        if elapsed >= sla:
            return 1.0
        s_now = self.S(elapsed)
        if s_now <= 1e-6:
            return 1.0
        return min(1.0, max(0.0, self.S(sla) / s_now))

    def median_remaining(self, elapsed: float) -> float | None:
        s_now = self.S(elapsed)
        if s_now <= 1e-6:
            return None
        for ti, si in self.steps:
            if ti > elapsed and si / s_now <= 0.5:
                return ti - elapsed
        return None


def _curves(grievances=None) -> dict[str, Curve]:
    grievance_qs = grievances if grievances is not None else Grievance.objects.all()
    key = (grievances is not None, HistoricalCase.objects.count(),
           grievance_qs.filter(status=Status.CLOSED, resolved_at__isnull=False).count())
    if _cache["key"] == key:
        return _cache["curves"]
    rows = list(HistoricalCase.objects.values("category_id", "submission_date", "resolution_date"))
    end = max([r["resolution_date"] or r["submission_date"] for r in rows] or [timezone.now().date()])
    obs: dict[str, list[tuple[float, bool]]] = defaultdict(list)
    for r in rows:
        if r["resolution_date"]:
            obs[r["category_id"]].append(((r["resolution_date"] - r["submission_date"]).days, True))
        else:
            obs[r["category_id"]].append(((end - r["submission_date"]).days, False))
    # Only cases a citizen or officer really closed count as resolutions. The AI's own "administrative step"
    # (RESOLVED_PENDING) takes seconds and says nothing about how long the real problem takes to fix.
    for cid, created, done in grievance_qs.filter(status=Status.CLOSED, resolved_at__isnull=False, category__isnull=False).values_list("category_id", "created_at", "resolved_at"):
        obs[cid].append(((done - created).total_seconds() / 86400, True))
    _cache.update(key=key, curves={cid: Curve(o) for cid, o in obs.items()})
    return _cache["curves"]


def backlog_map(grievances=None) -> dict[str, int]:
    qs = grievances if grievances is not None else Grievance.objects.all()
    return dict(qs.filter(status__in=OPEN_STATUSES).values_list("department_id").annotate(n=Count("id")))


def _backlog_factor(department_id: str | None, open_by_dept: dict[str, int]) -> float:
    if not department_id or not open_by_dept:
        return 1.0
    avg = sum(open_by_dept.values()) / len(open_by_dept)
    mine = open_by_dept.get(department_id, 0)
    return max(0.8, min(1.3, 1 + 0.1 * (mine - avg) / max(avg, 1)))


def assess(g: Grievance, now=None, backlog: dict[str, int] | None = None, grievances=None) -> dict:
    """Breach risk for one open grievance. Pure read: nothing is saved."""
    now = now or timezone.now()
    category = g.category
    if not category or not g.due_at:
        return {"risk": None, "note": "No category or deadline yet.", "breached": False, "hours_left": None, "expected_days_left": None}
    elapsed = (now - g.created_at).total_seconds() / 86400
    sla = (g.due_at - g.created_at).total_seconds() / 86400
    curves = _curves(grievances) if grievances is not None else _curves()
    curve = curves.get(category.category_id)
    hours_left = (g.due_at - now).total_seconds() / 3600
    if hours_left <= 0:
        return {"risk": 1.0, "note": "Deadline has passed.", "breached": True, "hours_left": hours_left, "expected_days_left": None}
    if curve is None or curve.n < 5:
        return {"risk": None, "note": "Not enough history for this category.", "breached": False, "hours_left": hours_left, "expected_days_left": None}
    p = curve.breach_probability(elapsed, sla)
    f = _backlog_factor(g.department_id, backlog if backlog is not None else backlog_map(grievances))
    odds = (p / (1 - p) if p < 0.999 else 999.0) * f
    risk = round(odds / (1 + odds), 3)
    med = curve.median_remaining(elapsed)
    note = (f"{curve.n} similar past cases: historically {p:.0%} of cases like this were still open at day {sla:.0f} given they were open at day {elapsed:.1f}"
            + (f"; the department backlog moves this to {risk:.0%}" if abs(f - 1) > 0.01 else "") + ".")
    return {"risk": risk, "note": note, "breached": False, "hours_left": hours_left,
            "expected_days_left": round(med, 1) if med is not None else None, "backlog_factor": round(f, 2)}


def coordination_department() -> Department | None:
    cat = Category.objects.filter(subcategory__icontains="wrong department").select_related("department").first()
    return cat.department if cat else Department.objects.filter(name__icontains="Coordination").first()


def _raise_priority(g: Grievance) -> str | None:
    order = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    i = order.index(g.priority) if g.priority in order else 1
    if i < 3:
        g.priority = order[i + 1]
        return g.priority
    return None


def run_checks(now=None, grievances=None) -> dict:
    """Idempotent sweep: refresh risk on every open case, alert before breach, escalate after breach."""
    now = now or timezone.now()
    out = {"checked": 0, "alerts": 0, "escalations": 0}
    coord = coordination_department()
    grievance_qs = grievances if grievances is not None else Grievance.objects.all()
    backlog = backlog_map(grievances)
    for g in grievance_qs.filter(status__in=OPEN_STATUSES).select_related("category", "department", "group"):
        out["checked"] += 1
        a = assess(g, now, backlog, grievances)
        g.sla_risk, g.sla_risk_note = a["risk"], a["note"][:300]
        changed = ["sla_risk", "sla_risk_note"]
        if a["breached"] and not g.escalated_at and coord:
            g.escalated_at = now
            new_p = _raise_priority(g)
            changed += ["escalated_at", "priority"] if new_p else ["escalated_at"]
            g.save(update_fields=changed)
            reason = f"Deadline passed on {g.due_at:%d %b %Y}; escalated to {coord.name}" + (f"; priority raised to {new_p}" if new_p else "")
            actions.add_event(g, "AI_SYSTEM", "escalation", reason)
            actions.audit(action="sla_escalation", target=g.reference_no, agent="SLAAgent", model="km-survival+backlog", confidence=1.0,
                          tool="escalate", reasoning=reason + ". The case stays with its current handler; nothing was closed or rejected.",
                          payload={"to_department": coord.department_id, "risk": a["risk"]})
            actions.create_work_order(g, "ESCALATION", department=coord, model="km-survival+backlog", note="SLA breached")
            actions.notify(g, "escalated")
            out["escalations"] += 1
            continue
        if (not a["breached"] and a["risk"] is not None and a["risk"] >= ALERT_RISK and not g.sla_alerted_at
                and g.due_at and (now - g.created_at) >= ALERT_AFTER_FRACTION * (g.due_at - g.created_at)):
            g.sla_alerted_at = now
            g.save(update_fields=changed + ["sla_alerted_at"])
            hrs = a["hours_left"]
            reason = f"Predicted {a['risk']:.0%} chance of missing the deadline with {hrs:.0f} hours left. {a['note']}"
            actions.add_event(g, "AI_SYSTEM", "sla_alert", f"Early warning: {a['risk']:.0%} risk of missing the deadline ({hrs:.0f} h left); {g.department.name} supervisor alerted")
            actions.audit(action="sla_breach_prediction", target=g.reference_no, agent="SLAAgent", model="km-survival+backlog", confidence=a["risk"],
                          tool="alert", reasoning=reason, payload={"hours_left": round(hrs, 1), "expected_days_left": a["expected_days_left"]})
            actions.create_work_order(g, "SLA_ALERT", model="km-survival+backlog", confidence=a["risk"], note=f"{a['risk']:.0%} predicted breach")
            out["alerts"] += 1
            continue
        g.save(update_fields=changed)
    return out


def insights(grievances=None, lang: str = "en") -> dict:
    """Supervisor view: where is work piling up, and why."""
    now = timezone.now()
    qs = (grievances if grievances is not None else Grievance.objects.all()).filter(status__in=OPEN_STATUSES).select_related("department", "category")
    depts: dict[str, dict] = {}
    for g in qs:
        d = depts.setdefault(g.department_id or "-", {"department_id": g.department_id, "name": i18n.department_name(g.department, lang) if g.department else "",
                                                      "open": 0, "overdue": 0, "at_risk": 0, "ages": [], "unassigned": 0})
        d["open"] += 1
        d["ages"].append((now - g.created_at).total_seconds() / 86400)
        if g.due_at and now > g.due_at:
            d["overdue"] += 1
        elif g.sla_alerted_at:  # the early warning has been issued: predicted to miss it AND half the window is gone
            d["at_risk"] += 1
        if not g.assigned_to_id:
            d["unassigned"] += 1
    hist = defaultdict(list)
    for h in HistoricalCase.objects.exclude(resolution_date=None).select_related("category"):
        hist[h.department_id].append((h.days_to_resolve, h.sla_days))
    rows = []
    for d in depts.values():
        past = hist.get(d["department_id"], [])
        d["hist_breach_rate"] = round(sum(1 for days, sla in past if days > sla) / len(past), 2) if past else None
        d["hist_median_days"] = statistics.median(days for days, _ in past) if past else None
        d["oldest_days"] = round(max(d["ages"]), 1) if d["ages"] else 0
        d["avg_age_days"] = round(statistics.mean(d["ages"]), 1) if d["ages"] else 0
        d["pressure"] = d["overdue"] * 2 + d["at_risk"] + d["unassigned"] * 0.5
        del d["ages"]
        rows.append(d)
    rows.sort(key=lambda r: (-r["pressure"], -r["open"]))
    cats = []
    by_cat = defaultdict(list)
    for h in HistoricalCase.objects.exclude(resolution_date=None).select_related("category"):
        by_cat[h.category_id].append((h.days_to_resolve, h.sla_days, i18n.category_label(h.category, lang)))
    for cid, items in by_cat.items():
        if len(items) >= 10:
            cats.append({"category_id": cid, "label": items[0][2], "sla_days": items[0][1], "n": len(items),
                         "breach_rate": round(sum(1 for d, s, _ in items if d > s) / len(items), 2),
                         "median_days": statistics.median(d for d, _, _ in items)})
    cats.sort(key=lambda c: -c["breach_rate"])
    workload = list(qs.filter(assigned_to__isnull=False).values("assigned_to__first_name", "assigned_to__username").annotate(n=Count("id")).order_by("-n")[:8])
    attention, attention_rows = [], []
    for r in rows[:3]:
        if r["overdue"] or r["at_risk"]:
            attention_rows.append({k: r[k] for k in ("department_id", "name", "overdue", "at_risk", "unassigned", "hist_breach_rate", "hist_median_days")})
            hist_part = f" Historically {r['hist_breach_rate']:.0%} of its cases miss the deadline (median {r['hist_median_days']:.0f} days)." if r["hist_breach_rate"] is not None else ""
            attention.append(f"{r['name']}: {r['overdue']} overdue, {r['at_risk']} at risk, {r['unassigned']} not yet taken by an officer.{hist_part}")
    return {"departments": rows, "slowest_categories": cats[:6], "workload": workload, "attention": attention, "attention_rows": attention_rows,
            "totals": {"open": sum(r["open"] for r in rows), "overdue": sum(r["overdue"] for r in rows), "at_risk": sum(r["at_risk"] for r in rows)}}

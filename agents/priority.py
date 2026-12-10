"""Holistic priority scoring: severity + urgency + affected population (+ vulnerability, recurrence).

Raw complaint volume is deliberately *not* a driver: the number of distinct reporters in a group can add at
most ``GROUP_CAP`` points, and the affected-population term is capped too.
"""
from __future__ import annotations

import math

SEVERITY = {"LOW": 12, "MEDIUM": 28, "HIGH": 44, "CRITICAL": 60}  # from the Category Master default_priority
URGENCY = {"LOW": 0, "MEDIUM": 6, "HIGH": 14, "CRITICAL": 22}
AFFECTED_CAP = 14.0
GROUP_CAP = 6.0
RECURRENCE_CAP = 4.0
VULNERABILITY = 8.0
THRESHOLDS = [(70, "CRITICAL"), (50, "HIGH"), (30, "MEDIUM"), (0, "LOW")]
RANK = {"LOW": 1, "MEDIUM": 2, "HIGH": 3, "CRITICAL": 4}


def score(default_priority: str, urgency: str, people_affected: int | None, sensitive: bool,
          distinct_reporters: int = 1, recurrence: int = 0) -> dict:
    sev = SEVERITY.get(default_priority, 28)
    urg = URGENCY.get(urgency, 6)
    aff = min(AFFECTED_CAP, 7 * math.log10(1 + people_affected)) if people_affected else 0.0
    vul = VULNERABILITY if sensitive else 0.0
    grp = min(GROUP_CAP, 2.5 * math.log2(distinct_reporters)) if distinct_reporters > 1 else 0.0
    rec = min(RECURRENCE_CAP, 1.5 * recurrence)
    total = min(100.0, sev + urg + aff + vul + grp + rec)
    label = next(lbl for limit, lbl in THRESHOLDS if total >= limit)
    floor_note = ""
    if default_priority == "CRITICAL" and RANK[label] < RANK["CRITICAL"]:
        label, floor_note = "CRITICAL", "raised to the Category Master default (CRITICAL)"
    if sensitive and RANK[label] < RANK["HIGH"]:
        label, floor_note = "HIGH", "sensitive cases are at least HIGH"
    return {
        "score": round(total, 1), "label": label, "floor_note": floor_note,
        "components": {
            "severity (category default)": round(sev, 1), "urgency (from text)": round(urg, 1),
            "affected population (capped)": round(aff, 1), "vulnerability (sensitive)": round(vul, 1),
            "distinct reporters (capped)": round(grp, 1), "recurrence (capped)": round(rec, 1),
        },
        "note": "Priority reflects severity, urgency and affected population, not the raw number of submissions.",
    }

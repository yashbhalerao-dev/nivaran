"""Duplicate grouping and recurrence detection.

Two reports are treated as the same incident when ALL of these hold (so every grouping decision can be explained):
  1. same category,  2. same taluka,  3. same locality unless one of them is missing,
  4. reported within WINDOW_DAYS of each other and the earlier one is still open,
  5. the complaint texts are semantically close (embedding cosine above a threshold that depends on the embedder).

Each report keeps its own reference number, status, policy decision and audit trail. The group only shares evidence:
the number of *distinct* reporters feeds the priority score (capped, so volume alone cannot dominate), and officers see
one incident instead of ten tickets. Recurrence (the same problem keeps coming back after earlier ones were fixed)
is counted separately and can trigger an escalation to the District Grievance Coordination Cell.
"""
from __future__ import annotations

import hashlib
import re
import zlib
from datetime import timedelta

import numpy as np
from django.db import connection, transaction
from django.utils import timezone

from grievances.models import OPEN_STATUSES, Grievance, IncidentGroup, Status

from . import actions, priority

WINDOW_DAYS = 14
RECURRENCE_DAYS = 90
CHRONIC_AT = 3  # earlier fixed-then-returned reports needed to call a problem chronic
THRESHOLD = {"local": 0.42, "remote": 0.72}


def _norm_place(value: str) -> str:
    return re.sub(r"\b(town|nagar|gaon|wadi|camp)\b", "", (value or "").lower()).strip()


def same_place(a: Grievance, b: Grievance) -> bool:
    if (a.taluka or "") != (b.taluka or ""):
        return False
    la, lb = _norm_place(a.locality), _norm_place(b.locality)
    return not la or not lb or la == lb or la in lb or lb in la


def reporter_key(contact: dict | None, session_id: str = "", user=None) -> str:
    """A stable pseudonym for 'who reported', used only to count distinct reporters (never shown)."""
    contact = contact or {}
    if user is not None and getattr(user, "is_authenticated", False):
        raw = f"user:{user.pk}"
    elif contact.get("consent") and (contact.get("phone") or contact.get("email")):
        raw = "contact:" + re.sub(r"\D", "", contact.get("phone", "")) + (contact.get("email", "") or "").lower()
    else:
        raw = f"session:{session_id}"
    return hashlib.sha256(raw.encode()).hexdigest()[:20]


def _threshold(model_name: str) -> float:
    return THRESHOLD["local"] if model_name.startswith("local-hash") else THRESHOLD["remote"]


def find_match(g: Grievance):
    """Return (best_existing_grievance, similarity) or (None, 0.0). Does not write anything."""
    if not g.category_id or not g.embedding:
        return None, 0.0
    since = timezone.now() - timedelta(days=WINDOW_DAYS)
    candidates = (Grievance.objects.filter(category_id=g.category_id, taluka=g.taluka, created_at__gte=since,
                                           status__in=OPEN_STATUSES, embedding_model=g.embedding_model)
                  .exclude(pk=g.pk).select_related("group"))
    mine = np.asarray(g.embedding, dtype=np.float32)
    best, best_sim = None, 0.0
    for c in candidates:
        if not c.embedding or not same_place(g, c):
            continue
        sim = float(np.dot(mine, np.asarray(c.embedding, dtype=np.float32)))
        if sim > best_sim:
            best, best_sim = c, sim
    if best is not None and best_sim >= _threshold(g.embedding_model):
        return best, best_sim
    return None, 0.0


def _key(g: Grievance) -> str:
    return g.reporter_key or f"g{g.pk}"  # a report without a pseudonym counts as its own reporter


def distinct_reporters(group: IncidentGroup) -> int:
    return len({_key(m) for m in group.members.all()}) or 1


def reporters_if_joined(g: Grievance, match: Grievance) -> int:
    """How many different people would be behind the incident once g joins match's incident."""
    keys = {_key(m) for m in match.group.members.all()} if match.group_id else {_key(match)}
    keys.add(_key(g))
    return len(keys)


def recurrence(g: Grievance, match: Grievance | None = None) -> int:
    """Earlier, already-handled reports of the same problem at the same place in the last RECURRENCE_DAYS days.

    Reports that belong to the incident g is joining (the matched report and its group) are the *same* problem, not a
    return of an old one, so they are never counted here.
    """
    if not g.category_id:
        return 0
    since = timezone.now() - timedelta(days=RECURRENCE_DAYS)
    earlier = (Grievance.objects.filter(category_id=g.category_id, taluka=g.taluka, created_at__gte=since,
                                        status__in=[Status.CLOSED, Status.RESOLVED_PENDING]).exclude(pk=g.pk))
    if match is not None:
        earlier = earlier.exclude(pk=match.pk)
        if match.group_id:
            earlier = earlier.exclude(group_id=match.group_id)
    if g.group_id:
        earlier = earlier.exclude(group_id=g.group_id)
    return sum(1 for e in earlier if same_place(g, e))


LOCK_NAMESPACE = 7311  # arbitrary key space for PostgreSQL advisory locks


def _serialize(category_id, taluka) -> None:
    """Make everyone who groups reports for the same category and taluka take turns.

    On PostgreSQL this is a transaction-scoped advisory lock (released at commit, safe behind a connection pooler).
    SQLite already runs write transactions one at a time (BEGIN IMMEDIATE), so nothing more is needed there.
    """
    if connection.vendor != "postgresql":
        return
    key = zlib.crc32(f"{category_id}:{taluka}".encode())
    key = key - 2**32 if key >= 2**31 else key
    with connection.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(%s, %s)", [LOCK_NAMESPACE, key])


def _merge(source: IncidentGroup, target: IncidentGroup) -> None:
    """Two simultaneous reports can each have started a group for the same incident; fold the younger into the older."""
    for m in list(source.members.all()):
        m.group = target
        m.duplicate_note = m.duplicate_note.replace(source.code, target.code)
        m.save(update_fields=["group", "duplicate_note"])
    actions.audit(action="incident_merge", target=target.code, agent="GroupingAgent", tool="grouping.merge", confidence=None,
                  reasoning=f"{source.code} and {target.code} were started by reports filed at the same moment about one incident; merged into {target.code}.")
    source.delete()


def join_incident(g: Grievance, match: Grievance | None, similarity: float = 0.0):
    """Put g into the incident of the report it duplicates. Returns (group, match, similarity), or (None, None, 0.0) if g stands alone.

    Everything happens while holding a lock for this category and taluka, and the search for a duplicate is repeated
    under that lock. So two reports filed at the same moment either find each other or queue up and join one group;
    they never end up in separate groups for one incident.
    """
    if not g.category_id:
        return None, None, 0.0
    with transaction.atomic():
        _serialize(g.category_id, g.taluka)
        g.refresh_from_db(fields=["group"])
        if match is not None:
            match = Grievance.objects.get(pk=match.pk)  # fresh: someone else may have grouped it a moment ago
        else:
            match, similarity = find_match(g)  # a report filed at the same moment becomes visible only now
            if match is None:
                return None, None, 0.0
        mg, gg = match.group, g.group
        if mg and gg and mg.pk != gg.pk:
            keep, drop = sorted((mg, gg), key=lambda x: (x.created_at, x.pk))
            _merge(drop, keep)
            group = keep
        else:
            group = mg or gg or IncidentGroup.create_next(category_id=match.category_id, taluka=match.taluka, locality=match.locality or g.locality)
        for member in (match, g):
            if member.group_id != group.pk:
                member.group = group
                member.save(update_fields=["group"])
        g.duplicate_note = f"Same incident as {group.code}: same category, place and a similar description (similarity {similarity:.2f})."
        g.save(update_fields=["duplicate_note"])
        group.last_report_at = timezone.now()
        group.save(update_fields=["last_report_at"])
    return group, match, similarity


def rescore_group(group: IncidentGroup, trace_id: str = "") -> int:
    """After a new independent report joins, recompute the priority of the other open members. Only ever raises it."""
    reporters = distinct_reporters(group)
    raised = 0
    for m in group.members.filter(status__in=OPEN_STATUSES).select_related("category"):
        if not m.category:
            continue
        pr = priority.score(m.category.default_priority, m.urgency, m.people_affected, m.sensitive, distinct_reporters=reporters, recurrence=m.recurrence_count)
        if pr["score"] > m.priority_score + 0.01:
            old = m.priority
            m.priority_score, m.priority_breakdown = pr["score"], pr
            if priority.RANK[pr["label"]] > priority.RANK.get(old, 0):
                m.priority = pr["label"]
            m.save(update_fields=["priority", "priority_score", "priority_breakdown"])
            actions.add_event(m, "AI_SYSTEM", "priority", f"Priority score rose to {pr['score']:.0f} ({m.priority}) because {reporters} different people reported this incident")
            actions.audit(action="priority_rescore", target=m.reference_no, agent="PriorityAgent", tool="priority.score", confidence=None,
                          reasoning=f"{reporters} distinct reporters in {group.code}; priority {old} -> {m.priority} (group effect is capped so volume alone cannot dominate)",
                          trace_id=trace_id, payload={"score": pr["score"], "reporters": reporters})
            raised += 1
    return raised


def escalate_chronic(g: Grievance, coord, trace_id: str = "", model: str = "") -> None:
    """The same problem keeps coming back at the same place: tell the District Grievance Coordination Cell."""
    reason = f"Recurring problem: {g.recurrence_count} earlier reports of the same issue at this place in the last {RECURRENCE_DAYS} days were closed or marked resolved"
    actions.add_event(g, "AI_SYSTEM", "recurrence", reason + f"; flagged to {coord.name}")
    actions.audit(action="recurrence_escalation", target=g.reference_no, agent="GroupingAgent", model=model, tool="escalate", trace_id=trace_id,
                  reasoning=reason + ". The case keeps its normal handler; the coordination cell is informed.", payload={"recurrence": g.recurrence_count})
    actions.create_work_order(g, "ESCALATION", department=coord, trace_id=trace_id, model=model, note="chronic recurring issue")

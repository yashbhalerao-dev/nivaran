"""Turns stored timeline events into one readable line in the reader's language.

The citizen sees only what concerns them (no AI scoring, work orders or notification bookkeeping). Staff see every event; where
an event has a standard meaning it is translated, and the rest (AI reasoning, escalation details) stays as recorded in English.
"""
from __future__ import annotations

from core import i18n
from grievances.models import GrievanceEvent

CITIZEN_KINDS = {"submitted", "status_change", "assigned", "dispute", "group", "escalation", "photo", "officer_reply", "officer_review"}


def line(e: GrievanceEvent, lang: str, *, staff: bool, department: str = "") -> str | None:
    """The sentence for one event, or None when this reader should not see it."""
    T = lambda key, **kw: i18n.tr(key, lang, **kw)  # noqa: E731
    k = e.kind
    if k == "submitted":
        return T("tl.submitted")
    if k == "status_change":
        if e.actor == "CITIZEN":
            return T("tl.citizen.closed") if e.to_status == "CLOSED" else T("tl.citizen.reopened")
        if e.actor == "HUMAN_OFFICER":
            return T("tl.officer.status", status=i18n.tr(f"tl.status.{e.to_status}", lang))
        return T(f"tl.status.{e.to_status}") if e.to_status else e.message
    if k == "assigned":
        if e.actor == "HUMAN_OFFICER":
            return T("tl.officer_took")
        return T("tl.assigned", dept=department or "-")
    if k == "officer_review":
        return T("tl.reviewed")
    if k == "group":
        return T("tl.group")
    if k == "escalation":
        return T("tl.escalation") if not staff else e.message
    if k == "photo":
        if e.actor == "AI_SYSTEM":
            return e.message if staff else None  # the AI's opinion on a photo is for officers
        return T("tl.photo.citizen") if e.actor == "CITIZEN" else T("tl.photo.officer")
    if k == "dispute":
        return T("tl.dispute", text=e.message or T("tl.dispute_empty"))
    if k == "officer_reply":
        return e.message  # the department's own words, shown as written
    return e.message if staff else None

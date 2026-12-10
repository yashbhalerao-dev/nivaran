"""Plain-dict serialisers (explicit about what leaves the system; identity-hiding is applied here)."""
from __future__ import annotations

from agents import actions, channels, photos
from agents import timeline as tl
from agents.tracing import masked_ref
from core import i18n
from grievances.models import AuditLog, Grievance


def grievance_row(g: Grievance, lang: str = "en") -> dict:
    return {
        "reference_no": g.reference_no,
        "created_at": g.created_at.isoformat(),
        "category_id": g.category_id,
        "category": i18n.category_label(g.category, lang) or None,
        "taluka": g.taluka,
        "taluka_label": i18n.taluka_name(g.taluka, lang),
        "locality": "" if g.identity_hiding else g.locality,
        "summary": g.summary,
        "sentiment": g.sentiment,
        "sentiment_score": g.sentiment_score,
        "priority": g.priority,
        "priority_score": g.priority_score,
        "status": g.status,
        "confidence": g.confidence,
        "sensitive": g.sensitive,
        "identity_hiding": g.identity_hiding,
        "requires_human_review": g.requires_human_review,
        "auto_resolved": g.auto_resolved,
        "department_id": g.department_id,
        "department": i18n.department_name(g.department, lang) or None,
        "assignee": g.assignee,
        "assigned_to": (g.assigned_to.get_full_name() or g.assigned_to.get_username()) if g.assigned_to_id else None,
        "due_at": g.due_at.isoformat() if g.due_at else None,
        "sla_state": g.sla_state,
        "sla_risk": g.sla_risk,
        "escalated": bool(g.escalated_at),
        "incident": g.group.code if g.group_id else None,
        "reports_in_incident": g.group.members.count() if g.group_id else 1,
        "policy_reason": (g.policy_reasons or [""])[0],
        "language": g.language,
        "review_pending": review_pending(g),
        "reviewed": bool(g.reviewed_at),
        "photos_flagged": bool(getattr(g, "_photos_flagged", False)),
    }


def review_pending(g: Grievance) -> bool:
    """A person still has to look at the AI's routing: held for human review, open, and not yet accepted or changed."""
    return bool(g.requires_human_review and not g.reviewed_at and g.status in ("UNDER_HUMAN_REVIEW", "SUBMITTED"))


def contact_view(g: Grievance, lang: str = "en") -> dict:
    """Officers see who filed a complaint only hidden. Revealing it is a separate, logged action (see ContactReveal)."""
    if g.identity_hiding:
        return {"protected": True, "can_reveal": False}
    profile = getattr(g.citizen, "profile", None) if g.citizen_id else None
    phone = channels.normalise_in_phone(g.contact_phone) or ""
    return {
        "protected": False, "name": channels.mask_name(g.contact_name), "phone": channels.mask_phone_display(phone),
        "email": actions.mask_email(g.contact_email) if g.contact_email else "",
        "consent": g.consent_to_contact, "phone_verified": bool(profile and profile.phone_verified) if profile else None,
        "account": bool(g.citizen_id), "can_reveal": bool(g.consent_to_contact and (g.contact_phone or g.contact_email or g.contact_name)),
    }


def location_view(g: Grievance, lang: str = "en") -> dict | None:
    """Where the citizen's device was when they filed (only if they allowed it). Hidden for confidential cases."""
    if g.geo_lat is None or g.identity_hiding:
        return None
    return {"lat": g.geo_lat, "lng": g.geo_lng, "accuracy_m": g.geo_accuracy_m, "nearest_taluka": g.nearest_taluka,
            "nearest_taluka_label": i18n.taluka_name(g.nearest_taluka, lang), "claimed_taluka": g.taluka,
            "matches_claim": bool(g.nearest_taluka and g.taluka and g.nearest_taluka == g.taluka)}


def audit_row(a: AuditLog) -> dict:
    return {
        "id": a.pk, **a.as_spec(), "agent": a.agent, "actor_name": a.actor_name, "action": a.action, "tool": a.tool,
        "target": a.target, "policy_rule": a.policy_rule, "payload": a.payload, "trace_id": a.trace_id,
    }


def grievance_detail(g: Grievance, lang: str = "en") -> dict:
    return {
        **grievance_row(g, lang),
        "locality": g.locality,  # assigned officers need the place; the *citizen's identity* is what is protected
        "description": g.description,
        "original_text": g.original_text,
        "urgency": g.urgency,
        "people_affected": g.people_affected,
        "missing_details": g.missing_details,
        "policy_rule": g.policy_rule,
        "policy_reasons": g.policy_reasons,
        "retrieved_cases": g.retrieved_cases,
        "priority_breakdown": g.priority_breakdown,
        "ai_resolution_note": g.ai_resolution_note,
        "intake_method": g.intake_method,
        "intake_model": g.intake_model,
        "trace_id": g.trace_id,
        "duplicate_note": g.duplicate_note,
        "recurrence_count": g.recurrence_count,
        "sla": {"risk": g.sla_risk, "note": g.sla_risk_note, "alerted_at": g.sla_alerted_at.isoformat() if g.sla_alerted_at else None,
                "escalated_at": g.escalated_at.isoformat() if g.escalated_at else None},
        "incident_members": ([{"reference_no": m.reference_no, "created_at": m.created_at.isoformat(), "status": m.status, "summary": m.summary,
                               "priority": m.priority} for m in g.group.members.exclude(pk=g.pk)] if g.group_id else []),
        "contact": contact_view(g, lang),
        "location": location_view(g, lang),
        "reviewed_at": g.reviewed_at.isoformat() if g.reviewed_at else None,
        "timeline": [{"time": e.timestamp.isoformat(), "actor": e.actor, "kind": e.kind, "from": e.from_status, "to": e.to_status,
                      "message": tl.line(e, lang, staff=True, department=i18n.department_name(g.department, lang)) or e.message}
                     for e in g.events.all()],
        "audit": [audit_row(a) for a in AuditLog.objects.filter(target=g.reference_no).order_by("timestamp", "id")],
        "work_orders": [{"id": w.pk, "kind": w.kind, "department": i18n.department_name(w.department, lang), "webhook": w.mock_webhook_id,
                         "status": w.status, "payload": w.payload, "created_at": w.created_at.isoformat()} for w in g.work_orders.all()],
        "photos": [photos.view(a, staff=True) for a in g.attachments.all()],
        "notes": [{"id": n.pk, "author": n.author_name, "body": n.body, "created_at": n.created_at.isoformat()} for n in g.notes.all()],
        "feedback": {"rating": g.feedback_rating, "comment": g.feedback_comment, "at": g.feedback_at.isoformat()} if g.feedback_rating else None,
        "notifications": [{"channel": n.channel, "recipient": n.recipient_masked, "subject": n.subject, "status": n.status,
                           "provider": n.provider, "created_at": n.created_at.isoformat()} for n in g.notifications.all()],
    }


def trace_row(t) -> dict:
    return {
        "trace_id": t.trace_id, "name": t.name, "grievance_ref": masked_ref(t.grievance_ref) if t.grievance_ref else "",
        "started_at": t.started_at.isoformat(), "duration_ms": t.duration_ms, "status": t.status,
        "langfuse_exported": t.langfuse_exported, "output": t.output,
    }


def trace_detail(t) -> dict:
    return {
        **trace_row(t), "input": t.input, "metadata": t.metadata,
        "spans": [{"span_id": s.span_id, "parent_id": s.parent_id, "seq": s.seq, "name": s.name, "agent": s.agent,
                   "kind": s.kind, "level": s.level, "duration_ms": s.duration_ms, "input": s.input, "output": s.output,
                   "metadata": s.metadata} for s in t.spans.all()],
    }

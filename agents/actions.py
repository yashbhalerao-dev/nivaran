"""Tool layer: everything the agents can *do*. Each tool writes the database, the timeline and the AuditLog.

Safety rules are enforced here as well as in the Policy Agent:
  * the AI actor can never move a grievance to CLOSED,
  * the AI actor can never mark a sensitive grievance resolved.
Department contacts in the directory are non-operational placeholders; we only record mock dispatches
(or POST to a webhook URL that the operator configured themselves, e.g. n8n / webhook.site).
"""
from __future__ import annotations

import logging
from datetime import timedelta

import requests
from django.conf import settings
from django.utils import timezone

from core.models import Department
from grievances.models import AuditLog, Grievance, GrievanceEvent, Notification, PolicyViolation, Status, WorkOrder

from . import channels, messages

log = logging.getLogger(__name__)


def audit(*, action: str, target: str = "", actor: str = "AI_SYSTEM", actor_name: str = "", agent: str = "", model: str = "",
          confidence: float | None = None, tool: str = "", policy_rule: str = "", reasoning: str = "",
          payload: dict | None = None, trace_id: str = "") -> AuditLog:
    return AuditLog.objects.create(
        actor=actor, actor_name=actor_name, agent=agent, model=model, confidence=confidence, action=action, tool=tool,
        target=target, policy_rule=policy_rule, reasoning=reasoning, payload=payload or {}, trace_id=trace_id,
    )


def add_event(g: Grievance, actor: str, kind: str, message: str = "", from_status: str = "", to_status: str = "") -> GrievanceEvent:
    return GrievanceEvent.objects.create(grievance=g, actor=actor, kind=kind, message=message, from_status=from_status, to_status=to_status)


def set_status(g: Grievance, new_status: str, *, actor: str = "AI_SYSTEM", message: str = "") -> None:
    if actor == "AI_SYSTEM":
        if new_status == Status.CLOSED:
            raise PolicyViolation("The AI can never close a grievance; closure needs the citizen or a human officer.")
        if new_status == Status.RESOLVED_PENDING and g.sensitive:
            raise PolicyViolation("The AI can never mark a sensitive grievance resolved.")
    old = g.status
    g.status = new_status
    if new_status in {Status.RESOLVED_PENDING, Status.CLOSED}:
        g.resolved_at = timezone.now()
    g.save()
    add_event(g, actor, "status_change", message, old, new_status)


def mask_email(email: str) -> str:
    if "@" not in email:
        return ""
    user, domain = email.split("@", 1)
    return f"{user[:1]}***@{domain}"


def public_summary(g: Grievance) -> str:
    """What may leave the system (webhooks, public views): never contact data; no locality for identity-hiding cases."""
    cat = g.category.label if g.category else "Uncategorised"
    where = g.taluka if g.identity_hiding else ", ".join(x for x in (g.locality, g.taluka) if x)
    return f"{cat} — {where or 'location pending'}"


def due_text(g: Grievance, lang: str = "en") -> str:
    return timezone.localtime(g.due_at).strftime("%d %b %Y") if g.due_at else "-"


def assign_department(g: Grievance, department: Department, assignee: str, *, trace_id: str = "", model: str = "", confidence=None, reasoning: str = "") -> None:
    g.department = department
    g.assignee = assignee
    g.save()
    add_event(g, "AI_SYSTEM", "assigned", f"Assigned to {assignee} ({department.name})")
    audit(action="assign_department", target=g.reference_no, agent="DecisionAgent", model=model, confidence=confidence, tool="db.update",
          reasoning=reasoning or f"Assigned to {assignee}", payload={"department_id": department.department_id, "assignee": assignee}, trace_id=trace_id)


def create_work_order(g: Grievance, kind: str = "ROUTING", *, trace_id: str = "", model: str = "", confidence=None,
                      department=None, note: str = "") -> WorkOrder:
    dept = department or g.department
    payload = {
        "event": f"grievance.{kind.lower()}", "reference_no": g.reference_no, "department_id": dept.department_id,
        "mock_webhook_id": dept.mock_webhook_id, "summary": public_summary(g), "priority": g.priority,
        "due_at": g.due_at.isoformat() if g.due_at else None, "requires_human_review": g.requires_human_review,
        "identity_protected": g.identity_hiding, "note": "SYNTHETIC DEMO PAYLOAD – no real department is contacted",
    }
    if g.group_id:
        payload["incident_code"] = g.group.code
    if note:
        payload["reason"] = note
    wo = WorkOrder.objects.create(grievance=g, department=dept, kind=kind, mock_webhook_id=dept.mock_webhook_id, payload=payload)
    dispatch_webhook(wo)
    add_event(g, "AI_SYSTEM", "work_order", f"{kind} work-order {wo.status} to {dept.mock_webhook_id}")
    audit(action=f"create_work_order:{kind}", target=g.reference_no, agent="ActionAgent", model=model, confidence=confidence,
          tool="webhook.dispatch", reasoning=f"{kind} work-order for {dept.name}; status {wo.status}",
          payload={"work_order_id": wo.pk, "webhook": dept.mock_webhook_id, "status": wo.status}, trace_id=trace_id)
    return wo


def dispatch_webhook(wo: WorkOrder) -> None:
    url = settings.NIVARAN["WEBHOOK_URL"]
    if not url:
        wo.status, wo.response = "MOCK_DISPATCHED", "recorded locally (no NIVARAN_WEBHOOK_URL configured)"
    else:
        try:
            resp = requests.post(url, json={**wo.payload, "mock_webhook_id": wo.mock_webhook_id}, timeout=6)
            wo.status = "DISPATCHED" if resp.status_code < 300 else "FAILED"
            wo.response = f"HTTP {resp.status_code}"
        except requests.RequestException as exc:
            wo.status, wo.response = "FAILED", str(exc)[:200]
    wo.save()


def absolute_url(path: str) -> str:
    base = settings.NIVARAN.get("LIVE_URL", "").rstrip("/")
    return f"{base}{path}" if base and path.startswith("/") else path


def notify(g: Grievance, event: str, *, trace_id: str = "", extra_url: str = "") -> list[Notification]:
    """In-app always; email and WhatsApp only if the citizen consented to be contacted and gave the detail."""
    lang = g.language if g.language in messages.LANGS else "en"
    url = absolute_url(extra_url or f"/track/{g.reference_no}/")
    subject, body = messages.notification(
        event, lang, ref=g.reference_no, dept=g.department.name if g.department else "-", due=due_text(g), url=url)
    sent: list[Notification] = []
    sent.append(Notification.objects.create(grievance=g, channel="inapp", recipient_masked="citizen (tracking page)",
                                            subject=subject, body=body, status="SENT", provider="in-app"))
    if g.consent_to_contact:
        if g.contact_email:
            status, provider = channels.send_email(g.contact_email, subject, body)
            sent.append(Notification.objects.create(grievance=g, channel="email", recipient_masked=mask_email(g.contact_email),
                                                    subject=subject, body=body, status=status, provider=provider))
        phone = channels.normalise_in_phone(g.contact_phone)
        if phone:
            status, provider = channels.send_whatsapp(phone, f"{subject}\n{body}")
            sent.append(Notification.objects.create(grievance=g, channel="whatsapp", recipient_masked=channels.mask_phone(phone),
                                                    subject=subject, body=body, status=status, provider=provider))
    for n in sent:
        audit(action=f"notify:{event}", target=g.reference_no, agent="ActionAgent", tool=f"notify.{n.channel}",
              reasoning=f"{n.channel} notification {n.status} to {n.recipient_masked}", trace_id=trace_id,
              payload={"channel": n.channel, "status": n.status, "provider": n.provider})
    label = {"received": "Acknowledgement", "human_review": "Human-review notice", "auto_resolved": "Routing and resolution update",
             "reopened": "Reopen notice", "closed": "Closure notice", "escalated": "Escalation notice",
             "replied": "Message from the department", "photo_after": "Photo-of-the-work notice"}.get(event, event)
    names = {"inapp": "in-app", "email": "email", "whatsapp": "WhatsApp"}
    channel_text = " and ".join(names.get(n.channel, n.channel) for n in sent)
    add_event(g, "AI_SYSTEM", "notification", f"{label} sent to the citizen ({channel_text})")
    return sent


def compute_due(g: Grievance, sla_days: int) -> None:
    g.due_at = g.created_at + timedelta(days=sla_days)

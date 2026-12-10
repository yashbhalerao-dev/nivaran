"""Data-protection helpers: export what we hold about a citizen, erase them on request, purge old contact details."""
from __future__ import annotations

import secrets
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from grievances.models import Attachment, Grievance, Status

from . import actions, media

CONTACT_FIELDS = ("contact_name", "contact_email", "contact_phone")


def retention_days() -> int:
    return int(settings.NIVARAN.get("CONTACT_RETENTION_DAYS", 90))


def export_citizen(user) -> dict:
    """Everything tied to this account. The person may see their own confidential cases in full."""
    rows = []
    for g in user.grievances.select_related("category", "department").order_by("created_at"):
        rows.append({
            "reference_no": g.reference_no, "filed_at": g.created_at.isoformat(), "status": g.status, "category": g.category.label if g.category else None,
            "department": g.department.name if g.department else None, "taluka": g.taluka, "locality": g.locality, "text": g.original_text,
            "contact": {"name": g.contact_name, "email": g.contact_email, "phone": g.contact_phone, "consent_to_contact": g.consent_to_contact},
            "timeline": [{"at": e.timestamp.isoformat(), "actor": e.actor, "message": e.message} for e in g.events.all() if e.kind in {"submitted", "status_change", "officer_reply", "dispute"}],
            "photos": [{"kind": a.kind, "url": media.url_for(a), "added_at": a.created_at.isoformat()} for a in g.attachments.filter(uploaded_by=user)],
            "feedback": {"rating": g.feedback_rating, "comment": g.feedback_comment} if g.feedback_rating else None,
        })
    return {"account": {"email": user.email, "name": user.get_full_name(), "joined": user.date_joined.isoformat()}, "complaints": rows,
            "note": "Complaint text, category and status are kept as a record of the problem after erasure; who you are is removed."}


@transaction.atomic
def erase_citizen(user) -> dict:
    """Remove the person, keep the civic record. Their photos are deleted; their complaints stay without any contact detail."""
    refs = list(user.grievances.values_list("reference_no", flat=True))
    photos = Attachment.objects.filter(uploaded_by=user).count()
    Attachment.objects.filter(uploaded_by=user).delete()
    for g in user.grievances.all():
        for f in CONTACT_FIELDS:
            setattr(g, f, "")
        g.consent_to_contact = False
        g.citizen = None
        g.reporter_key = secrets.token_hex(10)  # no longer links to the person (or to their other complaints)
        g.save()
        actions.audit(action="account_erased", target=g.reference_no, actor="SYSTEM", tool="privacy.erase",
                      reasoning="Citizen asked for their account to be erased; contact details and the account link were removed.")
    user.delete()
    return {"complaints_anonymised": len(refs), "photos_deleted": photos}


def purge_old_contacts(days: int | None = None) -> int:
    """Closed cases keep no phone, email or name after the retention period (default 90 days)."""
    days = retention_days() if days is None else days
    cutoff = timezone.now() - timedelta(days=days)
    n = 0
    for g in Grievance.objects.filter(status=Status.CLOSED, resolved_at__lt=cutoff).exclude(contact_name="", contact_email="", contact_phone=""):
        for f in CONTACT_FIELDS:
            setattr(g, f, "")
        g.consent_to_contact = False
        g.save()
        actions.audit(action="contact_purged", target=g.reference_no, actor="SYSTEM", tool="privacy.purge",
                      reasoning=f"Contact details removed {days} days after closure (retention rule).")
        n += 1
    return n

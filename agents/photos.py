"""Add a photo to a grievance: rules, storage, the AI comparison and the audit trail."""
from __future__ import annotations

from core import i18n
from grievances.models import Attachment, Grievance

from . import actions, images, media, provenance, vision

MAX_PER_KIND = 4


class PhotoError(Exception):
    """``key`` is a catalogue key (err.photo_*); ``text(lang)`` is the message in the reader's language."""

    def __init__(self, key: str, status: int = 400, **params):
        super().__init__(i18n.tr(key, "en", **params))
        self.key, self.status, self.params = key, status, params

    def text(self, lang: str = "en") -> str:
        return i18n.tr(self.key, lang, **self.params)


def view(att: Attachment, *, staff: bool) -> dict:
    v = att.verification or {}
    out = {"id": att.id, "kind": att.kind, "url": media.url_for(att), "caption": att.caption, "created_at": att.created_at.isoformat(),
           "by": "citizen" if att.uploaded_by_role == "CITIZEN" else "officer", "width": att.width, "height": att.height}
    if v and staff:  # the AI's opinion of an "after" photo is advice for officers; the citizen just sees the photo
        out["check"] = {"summary": v.get("summary", ""), "scene": v.get("scene"), "opinion": v.get("opinion"), "method": v.get("method"),
                        "model": v.get("model"), "distance": v.get("distance"), "note": v.get("note", "")}
    if staff and att.provenance:  # where the photo came from: officers only, never the citizen
        p = att.provenance
        out["provenance"] = {"level": p.get("level"), "signals": p.get("signals", []), "device": p.get("device"), "camera": p.get("camera"),
                             "taken_at": p.get("taken_at"), "note": p.get("note", "")}
        out["uploaded_by_verified"] = bool(att.uploaded_by_id and getattr(getattr(att.uploaded_by, "profile", None), "phone_verified", False))
    return out


def add_photo(g: Grievance, *, kind: str, raw: bytes, caption: str = "", user=None, role: str = "CITIZEN", device=None) -> Attachment:
    if g.identity_hiding:
        raise PhotoError("err.photo_confidential", 403)
    if g.attachments.filter(kind=kind).count() >= MAX_PER_KIND:
        raise PhotoError("err.photo_limit", 400, n=MAX_PER_KIND)
    try:
        proc = images.process(raw)
    except images.ImageRejected as exc:
        raise PhotoError(exc.key, 400, **exc.params) from None
    if g.attachments.filter(kind=kind, sha256=proc.sha256).exists():
        raise PhotoError("err.photo_dup", 400)

    device = provenance.clean_device(device)
    prov = provenance.assess(g, proc, device, user)
    att = Attachment(grievance=g, kind=kind, provenance=prov, content_type="image/jpeg", size_bytes=len(proc.jpeg), width=proc.width, height=proc.height,
                     sha256=proc.sha256, dhash=proc.dhash, caption=caption.strip()[:140], uploaded_by_role=role,
                     uploaded_by=user if getattr(user, "is_authenticated", False) else None)
    where = media.store(att, proc.jpeg)
    att.save()
    # A citizen's real name or e-mail must not reach the audit trail officers read: they see the filer masked (see api/views.py ContactReveal).
    name = (user.get_full_name() or user.get_username())[:80] if (getattr(user, "is_authenticated", False) and role != "CITIZEN") else ""
    actions.audit(action="photo_added", target=g.reference_no, actor=role, actor_name=name, tool=f"media.{where}",
                  reasoning=f"{kind} photo added ({proc.width}x{proc.height}, {len(proc.jpeg) // 1024} KB, metadata removed)",
                  payload={"kind": kind, "sha256": proc.sha256[:16], "storage": where, "provenance": prov["level"],
                           "signals": [s["code"] for s in prov["signals"]]})
    actions.add_event(g, role, "photo", "A photo of the problem was added" if kind == Attachment.BEFORE else "An officer added a photo of the completed work")

    if kind == Attachment.AFTER:
        before = [(b.dhash, media.read_bytes(b) or b"") for b in g.attachments.filter(kind=Attachment.BEFORE) if b.dhash]
        result = vision.compare(before, proc.jpeg, proc.dhash, g.category.label if g.category else "")
        att.verification = result
        att.save(update_fields=["verification"])
        actions.audit(action="photo_comparison", target=g.reference_no, actor="AI_SYSTEM", agent="VisionAgent", model=result["model"] or "none",
                      confidence=result.get("confidence"), tool=f"vision.{result['method']}", reasoning=result["summary"],
                      policy_rule="Advisory only: a photo comparison never closes, rejects or approves a case",
                      payload={k: result.get(k) for k in ("scene", "opinion", "distance", "method")})
        actions.add_event(g, "AI_SYSTEM", "photo", f"AI photo check: {result['summary']}")
        if result["scene"] in {"same", "unclear"}:  # a different or identical picture is a staff matter; do not ask the citizen to judge it
            actions.notify(g, "photo_after")
    return att

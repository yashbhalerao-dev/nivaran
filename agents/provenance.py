"""Where did this photo come from? Signals for the officer, never a verdict.

Nothing here can prove a picture is real or fake: metadata can be removed, positions can be faked, and an honest photo can
come from a gallery or a chat app. The aim is narrower: tie every photo to a confirmed account, and put the facts an officer
would want in front of them (device position, camera details, reuse on other complaints, AI-tool markers) next to the photo.
Citizens never see any of it.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from django.utils import timezone

from core import geo
from grievances.models import Attachment, Grievance

NEAR_DUPLICATE_BITS = 5  # perceptual-hash distance (of 64) at or below which two photos are treated as the same picture
FAR_FROM_PLACE_KM = 45  # a position this far from the complaint's taluka headquarters is flagged (talukas are ~30-60 km across)
GPS_MISMATCH_KM = 3
OLD_PHOTO_DAYS = 7
LEVELS = {"ok": 0, "info": 1, "warn": 2, "alert": 3}


def clean_device(raw) -> dict | None:
    """Position sent by the browser: {lat, lng, accuracy}. Anything malformed counts as 'not shared'."""
    if not isinstance(raw, dict) and not hasattr(raw, "get"):
        return None
    lat, lng = raw.get("lat"), raw.get("lng")
    if lat in (None, "") or lng in (None, "") or not geo.valid_position(lat, lng):
        return None
    try:
        acc = float(raw.get("accuracy")) if raw.get("accuracy") not in (None, "") else None
    except (TypeError, ValueError):
        acc = None
    return {"lat": round(float(lat), 5), "lng": round(float(lng), 5), "accuracy_m": round(acc) if acc is not None and 0 <= acc < 100000 else None}


def _parse_exif_time(text: str):
    try:
        return datetime.strptime(text, "%Y:%m:%d %H:%M:%S").replace(tzinfo=timezone.get_current_timezone())
    except (TypeError, ValueError):
        return None


def assess(g: Grievance, proc, device: dict | None, user=None) -> dict:
    meta = proc.meta or {}
    sig: list[dict] = []

    def add(code: str, level: str, **params):
        sig.append({"code": code, "level": level, "params": params})

    if meta.get("ai_markers"):
        add("ai_marker", "alert", markers=meta["ai_markers"])
    if meta.get("content_credentials"):
        add("content_credentials", "info")
    if not meta.get("camera"):
        add("no_camera_data", "info")
    if meta.get("software") and not meta.get("ai_markers"):
        add("edited_software", "info", software=meta["software"])

    # the same picture on other complaints
    same = Attachment.objects.filter(sha256=proc.sha256).exclude(grievance=g).select_related("grievance")[:5]
    own_id = getattr(user, "pk", None)
    for a in same:
        add("reused_same_account" if (own_id and a.uploaded_by_id == own_id) else "reused_other_account",
            "info" if (own_id and a.uploaded_by_id == own_id) else "alert", reference=a.grievance.reference_no)
    seen = {s["params"].get("reference") for s in sig if s["code"].startswith("reused")}
    if proc.dhash:
        rows = (Attachment.objects.exclude(grievance=g).exclude(dhash="").exclude(sha256=proc.sha256)
                .values_list("dhash", "grievance__reference_no", "uploaded_by_id").order_by("-id")[:3000])
        for dh, ref, uid in rows:
            if ref in seen or geo_bits(dh, proc.dhash) > NEAR_DUPLICATE_BITS:
                continue
            own = bool(own_id and uid == own_id)
            add("similar_same_account" if own else "similar_other_account", "info" if own else "warn", reference=ref)
            seen.add(ref)
            if len(seen) >= 6:
                break

    # position: where the phone was, against where the complaint says the problem is
    place = geo.position(g.taluka)
    if device is None:
        add("location_not_shared", "warn")
    else:
        if place:
            km = geo.distance_km((device["lat"], device["lng"]), place)
            if km > FAR_FROM_PLACE_KM:
                add("device_far_from_place", "warn", km=round(km), taluka=g.taluka)
        elif geo.distance_km((device["lat"], device["lng"]), geo.CENTRE) > geo.DISTRICT_RADIUS_KM:
            add("device_outside_district", "warn")
    if meta.get("gps"):
        ref_point = (device["lat"], device["lng"]) if device else place
        if ref_point:
            km = geo.distance_km(tuple(meta["gps"]), ref_point)
            if km > (GPS_MISMATCH_KM if device else FAR_FROM_PLACE_KM):
                add("photo_gps_mismatch", "warn", km=round(km, 1))
            else:
                add("photo_gps_matches", "ok")
    taken = _parse_exif_time(meta.get("taken_at", ""))
    if taken and timezone.now() - taken > timedelta(days=OLD_PHOTO_DAYS):
        add("taken_long_before", "warn", days=(timezone.now() - taken).days)

    top = max((LEVELS[s["level"]] for s in sig), default=0)
    return {
        "level": {0: "ok", 1: "info", 2: "warn", 3: "alert"}[top], "signals": sig,
        "device": device, "camera": meta.get("camera", ""), "taken_at": meta.get("taken_at", ""), "exif_gps": meta.get("gps"),
        "checked_at": timezone.now().isoformat(),
        "note": "Signals only. They cannot prove that a photo is genuine or fake.",
    }


def geo_bits(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")

"""Endpoints added in v3: photos, staff notes and replies, feedback, hotspot map, public figures, CSV export, privacy, speech."""
from __future__ import annotations

import csv
import io
import json
import statistics
from collections import Counter, defaultdict

from django.conf import settings
from django.contrib.auth import logout
from django.core.cache import cache
from django.db.models import Count
from django.http import HttpResponse
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from accounts.models import is_demo_user
from agents import actions, chat, photos, privacy, provenance, speech
from core import geo, i18n
from core.models import Category, Department
from grievances.models import Attachment, Grievance, Status

from .permissions import Access, filer_error
from .serializers import grievance_detail
from .views import Officer, Public, _own_or_404, _satisfaction, _visible_or_404, lang_of, refuse

PRIORITY_WEIGHT = {"CRITICAL": 8, "HIGH": 4, "MEDIUM": 2, "LOW": 1}
MIN_GROUP = 5  # public figures hide any group smaller than this


# --- photos ---------------------------------------------------------------------------------------
def _read_image(request) -> bytes:
    f = request.FILES.get("image")
    if f is None:
        raise photos.PhotoError("err.photo_none", 400)
    if f.size > photos.images.MAX_UPLOAD_BYTES:
        raise photos.PhotoError("err.photo_big", 413, mb=photos.images.MAX_UPLOAD_BYTES // (1024 * 1024))
    return f.read()


def _device(request) -> dict | None:
    """The position the browser reported when the person allowed location access (lat, lng, accuracy), else None."""
    return provenance.clean_device({k: request.data.get(k) for k in ("lat", "lng", "accuracy")})


class CitizenPhoto(Public):
    """The citizen who filed the complaint adds a photo of the problem. The photo is tied to their confirmed account."""
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "upload"

    def post(self, request, ref):
        if err := filer_error(request):
            return refuse(request, *err)
        g = _own_or_404(request, ref)
        if g.status == Status.CLOSED:
            return refuse(request, "err.photo_closed", 409)
        try:
            photos.add_photo(g, kind=Attachment.BEFORE, raw=_read_image(request), caption=str(request.data.get("caption", "")), user=request.user,
                             role="CITIZEN", device=_device(request))
        except photos.PhotoError as exc:
            return Response({"error": exc.text(lang_of(request))}, status=exc.status)
        return Response(chat.tracking_view(g, lang_of(request)), status=201)


class OfficerPhoto(Officer):
    """An officer adds a photo of the problem or, usually, of the finished work. The AI compares and advises; it closes nothing."""
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "upload"

    def post(self, request, ref):
        access, g = _visible_or_404(request, ref)
        kind = str(request.data.get("kind", Attachment.AFTER)).upper()
        if kind not in {Attachment.BEFORE, Attachment.AFTER}:
            return refuse(request, "err.photo_kind", 400)
        try:
            photos.add_photo(g, kind=kind, raw=_read_image(request), caption=str(request.data.get("caption", "")), user=request.user,
                             role="HUMAN_OFFICER", device=_device(request))
        except photos.PhotoError as exc:
            return Response({"error": exc.text(lang_of(request))}, status=exc.status)
        g.refresh_from_db()
        return Response(grievance_detail(g, lang_of(request)), status=201)


# --- staff notes and the public reply ---------------------------------------------------------------
class GrievanceNotes(Officer):
    """Private notes between staff. They never reach the citizen's page, notifications or exports."""

    def post(self, request, ref):
        access, g = _visible_or_404(request, ref)
        body = str(request.data.get("body", "")).strip()
        if len(body) < 2:
            return refuse(request, "err.note_empty", 400)
        g.notes.create(author=access.user, author_name=access.label[:120], body=body[:2000])
        actions.audit(action="internal_note", target=g.reference_no, actor="HUMAN_OFFICER", actor_name=access.label, tool="notes",
                      reasoning="Internal note added (text not repeated here)")
        return Response(grievance_detail(g, lang_of(request)), status=201)


class GrievanceReply(Officer):
    """A message to the citizen, shown on the tracking page. It is signed by the department, never by a person."""

    def post(self, request, ref):
        access, g = _visible_or_404(request, ref)
        body = str(request.data.get("message", "")).strip()
        if len(body) < 3:
            return refuse(request, "err.reply_empty", 400)
        if g.status == Status.CLOSED:
            return refuse(request, "err.case_closed", 409)
        dept = g.department.name if g.department else "The department"
        actions.add_event(g, "HUMAN_OFFICER", "officer_reply", f"{dept}: {body[:500]}")
        actions.audit(action="officer_reply", target=g.reference_no, actor="HUMAN_OFFICER", actor_name=access.label, tool="reply",
                      reasoning="Message shown to the citizen", payload={"length": len(body[:500])})
        actions.notify(g, "replied")
        g.refresh_from_db()
        return Response(grievance_detail(g, lang_of(request)), status=201)


# --- citizen feedback ---------------------------------------------------------------------------------
class CitizenFeedback(Public):
    def post(self, request, ref):
        g = _own_or_404(request, ref)
        if g.status != Status.CLOSED:
            return refuse(request, "err.feedback_open", 409)
        if g.feedback_rating is not None:
            return refuse(request, "err.feedback_done", 409)
        try:
            rating = int(request.data.get("rating"))
        except (TypeError, ValueError):
            rating = 0
        if not 1 <= rating <= 5:
            return refuse(request, "err.feedback_rating", 400)
        g.feedback_rating = rating
        g.feedback_comment = str(request.data.get("comment", "")).strip()[:300]
        g.feedback_at = timezone.now()
        g.save(update_fields=["feedback_rating", "feedback_comment", "feedback_at"])
        actions.audit(action="citizen_feedback", target=g.reference_no, actor="CITIZEN", reasoning=f"Rated the service {rating} out of 5",
                      payload={"rating": rating})
        return Response(chat.tracking_view(g, lang_of(request)))


# --- hotspot map (staff) --------------------------------------------------------------------------------
class Hotspots(Officer):
    """Where open problems are concentrated, per taluka. Complaints that hide the complainant's identity are never placed on the map."""

    def get(self, request):
        access = Access(request)
        qs = access.visible(Grievance.objects.select_related("category")).exclude(status=Status.CLOSED)
        cat = request.query_params.get("category")
        if cat:  # the page sends the id of any category in the group, so the label can be shown in any language
            ref = Category.objects.filter(category_id=cat).first()
            qs = qs.filter(category__category=ref.category if ref else cat)
        hidden = qs.filter(identity_hiding=True).count()
        qs = qs.filter(identity_hiding=False)
        lang = i18n.request_lang(request)
        now = timezone.now()
        agg: dict[str, dict] = defaultdict(lambda: {"open": 0, "urgent": 0, "overdue": 0, "heat": 0, "cats": Counter()})
        for g in qs:
            a = agg[g.taluka or "Unknown"]
            a["open"] += 1
            a["urgent"] += g.priority in {"CRITICAL", "HIGH"}
            a["overdue"] += bool(g.due_at and g.due_at < now)
            a["heat"] += PRIORITY_WEIGHT.get(g.priority, 1)
            if g.category and not g.sensitive:
                a["cats"][i18n.category_label(g.category, lang)] += 1
        rows, unplaced = [], []
        for name, a in sorted(agg.items(), key=lambda kv: -kv[1]["heat"]):
            row = {"taluka": name, "taluka_label": i18n.taluka_name(name, lang), "open": a["open"], "urgent": a["urgent"], "overdue": a["overdue"], "heat": a["heat"],
                   "top_categories": [{"label": k, "count": v} for k, v in a["cats"].most_common(3)]}
            pos = geo.position(name)
            if pos:
                row["lat"], row["lng"] = pos
                rows.append(row)
            else:
                unplaced.append(row)
        return Response({"generated_at": now.isoformat(), "centre": list(geo.CENTRE), "talukas": rows, "unplaced": unplaced,
                         "not_shown_confidential": hidden,
                         "note": "One marker per taluka headquarters. Heat adds weights for priority (low 1, medium 2, high 4, critical 8), so a few urgent cases outweigh many minor ones."})


# --- public transparency ------------------------------------------------------------------------------
class PublicStats(Public):
    """Aggregate figures anyone may read. Groups smaller than five are not shown, and confidential categories are left out.
    The result is reused for a minute (NIVARAN_PUBLIC_STATS_TTL) so a busy public page cannot load the database."""

    def get(self, request):
        ttl = settings.NIVARAN.get("PUBLIC_STATS_TTL", 0)
        data = cache.get("nivaran:public-stats") if ttl else None
        if data is None:
            data = self.compute()
            if ttl:
                cache.set("nivaran:public-stats", data, ttl)  # cached in English; names are translated per reader below
        return Response(self.localise(data, i18n.request_lang(request)))

    @staticmethod
    def localise(data: dict, lang: str) -> dict:
        if lang == "en":
            return data
        depts = {d.name: d for d in Department.objects.all()}
        tops: dict[str, Category] = {}
        for c in Category.objects.all():
            tops.setdefault(c.category, c)
        return {**data,
                "by_department": [{**r, "department": i18n.department_name(depts[r["department"]], lang) if r["department"] in depts else r["department"]}
                                  for r in data["by_department"]],
                "by_category": [{**r, "category": i18n.category_parts(tops[r["category"]], lang)[0] if r["category"] in tops else r["category"]}
                                for r in data["by_category"]]}

    @staticmethod
    def compute():
        qs = Grievance.objects.all()
        total = qs.count()
        closed = qs.filter(status=Status.CLOSED)
        closed_n = closed.count()
        spans = list(closed.exclude(resolved_at__isnull=True).values_list("created_at", "resolved_at", "due_at"))
        days = [(done - filed).total_seconds() / 86400 for filed, done, _ in spans]
        timed = [(done, due) for _, done, due in spans if due is not None]
        on_time_n = sum(1 for done, due in timed if done <= due)
        closed_by_dept = dict(closed.exclude(department__isnull=True).values_list("department__name").annotate(n=Count("id")))
        by_dept, other = [], 0
        for name, n in qs.exclude(department__isnull=True).values_list("department__name").annotate(n=Count("id")).order_by("-n"):
            if n >= MIN_GROUP:
                by_dept.append({"department": name, "filed": n, "closed": closed_by_dept.get(name, 0)})
            else:
                other += n
        cats = [{"category": c, "filed": n} for c, n in qs.filter(sensitive=False, category__isnull=False).values_list("category__category")
                .annotate(n=Count("id")).order_by("-n") if n >= MIN_GROUP]
        sat = _satisfaction(qs)
        if sat["ratings"] < MIN_GROUP:
            sat = {"ratings": sat["ratings"], "average": None}
        return {
            "generated_at": timezone.now().isoformat(),
            "filed": total, "closed": closed_n, "open": total - closed_n,
            "sent_to_human_review": qs.filter(requires_human_review=True).count(),
            "closed_on_time_percent": round(100 * on_time_n / len(timed)) if len(timed) >= MIN_GROUP else None,
            "median_days_to_close": round(statistics.median(days), 1) if len(days) >= MIN_GROUP else None,
            "by_department": by_dept, "other_departments_filed": other, "by_category": cats, "satisfaction": sat,
            "notes": ["Departments and categories with fewer than five complaints are not listed.",
                      "Confidential categories are counted in the totals only."],
        }


# --- CSV export (staff) -------------------------------------------------------------------------------
def csv_safe(value) -> str:
    """Spreadsheets run text that starts with = + - @ as a formula; a leading apostrophe makes it plain text."""
    s = "" if value is None else str(value)
    return "'" + s if s[:1] in {"=", "+", "-", "@", "\t", "\r"} else s


class ExportCsv(Officer):
    COLUMNS = ["reference_no", "filed_at", "status", "priority", "category", "department", "taluka", "locality", "sensitive",
               "human_review", "auto_resolved", "confidence", "due_at", "closed_at", "sla_state", "incident_group", "feedback_rating"]

    def get(self, request):
        access = Access(request)
        qs = access.visible(Grievance.objects.select_related("category", "department", "group")).order_by("created_at")
        out = io.StringIO()
        w = csv.writer(out)
        w.writerow(self.COLUMNS)
        n = 0
        for g in qs.iterator():
            hide = g.identity_hiding
            w.writerow([csv_safe(x) for x in [
                g.reference_no, g.created_at.isoformat(), g.status, g.priority, g.category.label if g.category else "",
                g.department.name if g.department else "", "" if hide else g.taluka, "" if (hide or g.sensitive) else g.locality,
                int(g.sensitive), int(g.requires_human_review), int(g.auto_resolved), round(g.confidence, 3),
                g.due_at.isoformat() if g.due_at else "", g.resolved_at.isoformat() if (g.resolved_at and g.status == Status.CLOSED) else "",
                g.sla_state, "" if (g.sensitive or not g.group_id) else g.group.code,
                g.feedback_rating or "",
            ]])
            n += 1
        actions.audit(action="csv_export", target="grievances", actor="HUMAN_OFFICER", actor_name=access.label, tool="export.csv",
                      reasoning=f"{n} complaints exported (no complaint text, contact details or confidential locations)", payload={"rows": n})
        resp = HttpResponse(out.getvalue(), content_type="text/csv; charset=utf-8")
        resp["Content-Disposition"] = f'attachment; filename="complaints-{timezone.now():%Y%m%d}.csv"'
        resp["Cache-Control"] = "no-store"
        return resp


# --- my data (citizen) ----------------------------------------------------------------------------------
class _Account(Public):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "account"

    def _user(self, request):
        return request.user if request.user.is_authenticated else None


class MeExport(_Account):
    def get(self, request):
        user = self._user(request)
        if user is None:
            return Response({"error": "Sign in first."}, status=401)
        data = privacy.export_citizen(user)
        actions.audit(action="data_export", target=user.get_username()[:40], actor="CITIZEN", reasoning="Citizen downloaded their data", tool="privacy.export")
        resp = HttpResponse(json.dumps(data, indent=2, ensure_ascii=False), content_type="application/json; charset=utf-8")
        resp["Content-Disposition"] = 'attachment; filename="my-nivaran-data.json"'
        resp["Cache-Control"] = "no-store"
        return resp


class MeDelete(_Account):
    def post(self, request):
        user = self._user(request)
        if user is None:
            return Response({"error": "Sign in first."}, status=401)
        if is_demo_user(user):
            return Response({"error": "Public demo accounts are read-only and cannot be deleted."}, status=403)
        p = getattr(user, "profile", None)
        if user.is_superuser or (p and p.is_staff_role):
            return Response({"error": "Staff accounts are removed by an administrator so that the audit trail stays complete."}, status=403)
        if not user.check_password(str(request.data.get("password", ""))):
            return Response({"error": "The password is not correct."}, status=400)
        logout(request)
        return Response(privacy.erase_citizen(user))


# --- speech -----------------------------------------------------------------------------------------------
class Transcribe(Public):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "speech"

    def post(self, request):
        if not speech.available():
            return Response({"error": "Server-side speech recognition is not set up. Please type your complaint."}, status=501)
        f = request.FILES.get("audio")
        if f is None:
            return Response({"error": "No recording received."}, status=400)
        mime = (f.content_type or "").split(";")[0].strip().lower()
        if mime not in speech.ALLOWED:
            return Response({"error": "That audio format is not supported."}, status=415)
        if f.size > speech.MAX_BYTES:
            return Response({"error": "The recording is too long. Keep it under about a minute."}, status=413)
        try:
            text = speech.transcribe(f.read(), mime, str(request.data.get("language", "en")))
        except speech.SpeechUnavailable as exc:
            return Response({"error": str(exc)}, status=502)
        return Response({"text": text})

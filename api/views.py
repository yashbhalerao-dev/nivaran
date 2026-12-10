from __future__ import annotations

import secrets

from django.conf import settings
from django.db.models import Avg, Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.pagination import PageNumberPagination
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from accounts.models import profile_of
from agents import actions, channels, chat, intake, llm, messages, orchestrator, places, privacy, provenance, retrieval, sla
from agents.models import TraceRecord
from core import i18n
from agents.tracing import langfuse_enabled, langfuse_trace_url
from core.models import Category, Department, HistoricalCase
from grievances.models import AuditLog, ChatSession, ContactMessage, DEMO_CHANNEL, Grievance, PolicyViolation, Status

from .permissions import Access, IsOfficer, IsSupervisor, filer_error, owns
from .serializers import audit_row, grievance_detail, grievance_row, trace_detail, trace_row


class Public(APIView):
    # SessionAuthentication enforces CSRF only for signed-in users, so anonymous citizens are unaffected
    authentication_classes = [SessionAuthentication]
    permission_classes = [AllowAny]


class Officer(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [IsOfficer]


class Supervisor(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [IsSupervisor]


def lang_of(request) -> str:
    return i18n.request_lang(request)


def refuse(request, key: str, status: int) -> Response:
    return Response({"error": i18n.tr(key, lang_of(request))}, status=status)


def paginate(request, queryset, serializer):
    paginator = PageNumberPagination()
    paginator.page_size = min(int(request.query_params.get("page_size", 25)), 100)
    page = paginator.paginate_queryset(queryset, request)
    return paginator.get_paginated_response([serializer(x) for x in page])


# ------------------------------------------------------------------------------------------------
class Health(Public):
    def get(self, request):
        return Response({
            "status": "ok", "time": timezone.now().isoformat(), "llm_provider": llm.provider(), "llm_model": llm.model_name(),
            "langfuse": langfuse_enabled(), "categories": Category.objects.count(), "history": HistoricalCase.objects.count(),
        })


class Categories(Public):
    """The category list. Names are in the reader's language; policy fields are only sent to staff."""

    def get(self, request):
        lang, staff = lang_of(request), Access(request).staff
        rows = []
        for c in Category.objects.select_related("department"):
            top, sub = i18n.category_parts(c, lang)
            row = {"category_id": c.category_id, "category": top, "subcategory": sub, "label": f"{top} / {sub}",
                   "department_id": c.department_id, "department": i18n.department_name(c.department, lang), "sla_days": c.sla_days,
                   "sensitive": c.sensitive}
            if staff:
                row.update(identity_hiding=c.identity_hiding, default_priority=c.default_priority,
                           auto_resolution_allowed=c.auto_resolution_allowed, policy_note=c.policy_note)
            rows.append(row)
        return Response(rows)


class Departments(Public):
    def get(self, request):
        lang = lang_of(request)
        return Response([{"department_id": d.department_id, "name": i18n.department_name(d, lang)} for d in Department.objects.all()])


class Talukas(Public):
    def get(self, request):
        lang = lang_of(request)
        names = places.talukas()
        from core import geo

        return Response({"talukas": names, "labels": {n: i18n.taluka_name(n, lang) for n in names}, "localities": places.localities(),
                         "positions": {n: list(geo.position(n)) for n in names if geo.position(n)}})  # headquarters, to suggest the nearest taluka


class History(Public):
    """Mock grievance history. With ?q=... returns the top-k semantic matches (the RAG retrieval itself)."""

    def get(self, request):
        q = request.query_params.get("q", "").strip()
        if q:
            k = max(1, min(int(request.query_params.get("k", 5)), 20))
            return Response({"query": q, "results": retrieval.search(q, k=k)})
        qs = HistoricalCase.objects.select_related("category")
        if request.query_params.get("category"):
            qs = qs.filter(category_id=request.query_params["category"])
        return paginate(request, qs, lambda c: {
            "grievance_id": c.grievance_id, "complaint_text": c.complaint_text, "category_id": c.category_id,
            "taluka": c.taluka, "status": c.status, "resolution_actor": c.resolution_actor, "days_to_resolve": c.days_to_resolve})


# --- citizen chat ---------------------------------------------------------------------------------
class ChatNew(Public):
    def post(self, request):
        if err := filer_error(request):
            return refuse(request, *err)
        lang = request.data.get("language") or lang_of(request)
        s = chat.new_session(lang if lang in {"en", "hi", "mr"} else "en")
        return Response({"session_id": str(s.session_id), "messages": s.messages, "state": s.state, "language": s.language})


def _session(request) -> ChatSession:
    sid = request.data.get("session_id")
    try:
        return ChatSession.objects.get(session_id=sid)
    except (ChatSession.DoesNotExist, ValueError, TypeError):
        raise ValueError("Unknown chat session. Start a new one.")


class ChatMessage(Public):
    def post(self, request):
        if err := filer_error(request):
            return refuse(request, *err)
        text = str(request.data.get("text", "")).strip()
        if not text:
            return Response({"error": "Message is empty."}, status=400)
        if len(text) > 3000:
            return Response({"error": "Message is too long (max 3000 characters)."}, status=400)
        try:
            session = _session(request)
        except ValueError as exc:
            return Response({"error": str(exc)}, status=404)
        return Response(chat.handle_message(session, text, request.data.get("language")))


def _account_contact(request) -> dict:
    """Contact details come from the verified account, not from a form: the citizen is not asked again, and what they typed at
    sign-up is what the department can reach (hidden from officers until a logged reveal)."""
    user, p = request.user, profile_of(request.user)
    consent = request.data.get("consent", True)
    consent = consent not in (False, "false", "0", 0, "")
    return {"name": user.get_full_name(), "email": user.email, "phone": p.phone if p else "", "consent": consent}


class ChatConfirm(Public):
    def post(self, request):
        if err := filer_error(request):
            return refuse(request, *err)
        try:
            session = _session(request)
            if request.user.is_authenticated:
                contact = _account_contact(request)
            else:  # only reachable with NIVARAN_ALLOW_ANONYMOUS (scripts, the v1-v3 tests)
                contact = request.data.get("contact") or {}
                contact = {k: str(contact.get(k, ""))[:120] for k in ("name", "email", "phone")} | {"consent": bool(contact.get("consent"))}
            return Response(chat.confirm(session, request.data.get("edits") or {}, contact, citizen=request.user if request.user.is_authenticated else None,
                                         geo=provenance.clean_device(request.data.get("location"))))
        except ValueError as exc:
            return Response({"error": str(exc)}, status=400)


# --- programmatic submission (agents / evaluators) -------------------------------------------------
class GrievanceCreate(Public):
    """POST {text, language?, confirmed?}. Without confirmed=true only the structured draft is returned."""

    def post(self, request):
        if err := filer_error(request):
            return refuse(request, *err)
        staff = Access(request).staff
        text = str(request.data.get("text", "")).strip()
        if len(text) < 10:
            return Response({"error": "text must be at least 10 characters."}, status=400)
        draft = intake.analyze(text, request.data.get("language")).as_dict()
        for key in ("taluka", "locality"):
            if request.data.get(key):
                draft[key] = request.data[key]
        if not request.data.get("confirmed"):
            return Response({"draft": chat.draft_view(draft, lang_of(request), staff=staff), "note": "Citizen confirmation gate: resend with confirmed=true to submit."})
        if request.user.is_authenticated and not staff:
            contact = _account_contact(request)
        else:
            contact = request.data.get("contact") or {}
            contact = contact | {"consent": bool(contact.get("consent"))}
        g = orchestrator.create_grievance(draft, contact=contact, channel="api", citizen=request.user if request.user.is_authenticated else None,
                                          geo=provenance.clean_device(request.data.get("location")))
        decision = {"human_review": g.requires_human_review, "auto_resolved": g.auto_resolved}
        if staff:  # the AI's confidence and reasoning are for evaluators and officers, never for a citizen
            decision.update(confidence=g.confidence, policy_rule=g.policy_rule, policy_reasons=g.policy_reasons, trace_id=g.trace_id)
        return Response({"tracking": chat.tracking_view(g, lang_of(request)), "decision": decision}, status=201)


def _own_or_404(request, ref) -> Grievance:
    g = get_object_or_404(Grievance.objects.select_related("department", "category", "group"), reference_no=ref.upper())
    if not owns(request, g):
        raise Http404  # a complaint that is not yours looks exactly like one that does not exist
    return g


class Track(Public):
    def get(self, request, ref):
        return Response(chat.tracking_view(_own_or_404(request, ref), lang_of(request)))


class CitizenConfirm(Public):
    def post(self, request, ref):
        g = _own_or_404(request, ref)
        try:
            chat.citizen_confirm_resolution(g)
        except PolicyViolation:
            return refuse(request, "err.cannot_confirm", 409)
        return Response(chat.tracking_view(g, lang_of(request)))


class CitizenDispute(Public):
    def post(self, request, ref):
        g = _own_or_404(request, ref)
        try:
            chat.citizen_dispute_resolution(g, str(request.data.get("reason", "")))
        except PolicyViolation:
            return refuse(request, "err.cannot_dispute", 409)
        return Response(chat.tracking_view(g, lang_of(request)))


# --- officer / admin ------------------------------------------------------------------------------
def _visible_or_404(request, ref):
    access = Access(request)
    g = get_object_or_404(Grievance.objects.select_related("category", "department", "group", "assigned_to"), reference_no=ref.upper())
    if not access.can_see(g):
        raise Http404  # do not reveal that a case exists in another department
    return access, g


class GrievanceList(Officer):
    def get(self, request):
        access = Access(request)
        qp = request.query_params
        qs = access.visible(Grievance.objects.select_related("category", "department", "group", "assigned_to"))
        if qp.get("status"):
            qs = qs.filter(status=qp["status"])
        if qp.get("priority"):
            qs = qs.filter(priority=qp["priority"])
        if qp.get("open") in {"1", "true"}:
            qs = qs.exclude(status=Status.CLOSED)
        if qp.get("sensitive") in {"1", "true"}:
            qs = qs.filter(sensitive=True)
        if qp.get("review") in {"1", "true"}:  # the human-review inbox: held for a person and not yet looked at
            qs = qs.filter(requires_human_review=True, reviewed_at__isnull=True, status__in=[Status.UNDER_HUMAN_REVIEW, Status.SUBMITTED])
        if qp.get("mine") in {"1", "true"} and access.user:
            qs = qs.filter(assigned_to=access.user)
        if qp.get("unassigned") in {"1", "true"}:
            qs = qs.filter(assigned_to__isnull=True)
        if qp.get("at_risk") in {"1", "true"}:
            qs = qs.filter(sla_alerted_at__isnull=False, due_at__gte=timezone.now()).exclude(status=Status.CLOSED)
        if qp.get("overdue") in {"1", "true"}:
            qs = qs.filter(due_at__lt=timezone.now()).exclude(status=Status.CLOSED)
        if qp.get("department"):
            qs = qs.filter(department_id=qp["department"])
        if qp.get("q"):
            qs = qs.filter(Q(reference_no__icontains=qp["q"]) | Q(description__icontains=qp["q"]) | Q(summary__icontains=qp["q"]))
        order = {"priority": "-priority_score", "oldest": "created_at", "risk": "-sla_risk"}.get(qp.get("sort", ""), "-created_at")
        lang = lang_of(request)
        return paginate(request, qs.order_by(order), lambda g: grievance_row(g, lang))


class GrievanceDetail(Officer):
    def get(self, request, ref):
        _, g = _visible_or_404(request, ref)
        data = grievance_detail(g, lang_of(request))
        access = Access(request)
        demo_cases = Grievance.objects.filter(channel=DEMO_CHANNEL) if access.demo else None
        data["sla"]["live"] = sla.assess(g, grievances=demo_cases) if g.status != Status.CLOSED else None
        return Response(data)


class GrievanceAssign(Officer):
    def post(self, request, ref):
        access, g = _visible_or_404(request, ref)
        dept = get_object_or_404(Department, department_id=request.data.get("department_id"))
        assignee = str(request.data.get("assignee") or f"{dept.name} - Duty Officer")[:200]
        actions.assign_department(g, dept, assignee, reasoning=f"Reassigned by {access.label}")
        if dept.pk != g.department_id or g.assigned_to_id:
            g.assigned_to = None
            g.save(update_fields=["assigned_to"])
        actions.audit(action="human_reassign", target=g.reference_no, actor="HUMAN_OFFICER", actor_name=access.label,
                      reasoning=str(request.data.get("note", ""))[:300], payload={"department_id": dept.department_id})
        g.refresh_from_db()
        return Response(grievance_detail(g, lang_of(request)))


class GrievanceTake(Officer):
    """An officer takes ownership of a case (so supervisors can see who is working on what)."""

    def post(self, request, ref):
        access, g = _visible_or_404(request, ref)
        if not access.user:
            return Response({"error": "Sign in with a personal officer account to take a case."}, status=400)
        g.assigned_to = access.user
        g.assignee = f"{access.user.get_full_name() or access.user.get_username()} ({g.department.name if g.department else '-'})"
        g.save(update_fields=["assigned_to", "assignee"])
        actions.add_event(g, "HUMAN_OFFICER", "assigned", f"An officer of {g.department.name if g.department else 'the department'} took this case")  # public timeline: no personal data
        actions.audit(action="human_take_case", target=g.reference_no, actor="HUMAN_OFFICER", actor_name=access.label, reasoning="Officer took ownership")
        return Response(grievance_detail(g, lang_of(request)))


class GrievanceStatus(Officer):
    def post(self, request, ref):
        access, g = _visible_or_404(request, ref)
        new = request.data.get("status")
        if new not in Status.values:
            return Response({"error": f"status must be one of {Status.values}"}, status=400)
        note = str(request.data.get("note", ""))[:300]
        # The timeline is visible to the citizen, so it carries no officer identity and no internal note; both go to the audit log.
        actions.set_status(g, new, actor="HUMAN_OFFICER", message=f"An officer set the status to {messages.status_label(new, 'en')}")
        actions.audit(action="human_status_change", target=g.reference_no, actor="HUMAN_OFFICER", actor_name=access.label,
                      reasoning=note, payload={"status": new})
        return Response(grievance_detail(g, lang_of(request)))


class GrievanceReview(Officer):
    """The human-review decision. The officer either accepts the AI's routing or sends the case to another department;
    either way a person has now looked at it, and the citizen's timeline says so (without naming the officer)."""

    def post(self, request, ref):
        access, g = _visible_or_404(request, ref)
        decision = str(request.data.get("decision", "")).upper()
        note = str(request.data.get("note", ""))[:300]
        if decision not in {"ACCEPT", "REASSIGN"}:
            return refuse(request, "err.review_decision", 400)
        if g.status == Status.CLOSED:
            return refuse(request, "err.case_closed", 409)
        if decision == "REASSIGN":
            dept = get_object_or_404(Department, department_id=request.data.get("department_id"))
            actions.assign_department(g, dept, f"{dept.name} - Duty Officer", reasoning=f"Reassigned by {access.label} during review")
            g.assigned_to = None
        from django.utils import timezone as tz
        g.reviewed_at, g.reviewed_by = tz.now(), access.user
        g.save(update_fields=["reviewed_at", "reviewed_by", "assigned_to"] if decision == "REASSIGN" else ["reviewed_at", "reviewed_by"])
        if g.status == Status.UNDER_HUMAN_REVIEW:
            actions.set_status(g, Status.ROUTED, actor="HUMAN_OFFICER", message="Accepted after human review")
        actions.add_event(g, "HUMAN_OFFICER", "officer_review", "A person reviewed the AI's routing")
        actions.audit(action=f"human_review_{decision.lower()}", target=g.reference_no, actor="HUMAN_OFFICER", actor_name=access.label,
                      reasoning=note or ("Accepted the AI's routing" if decision == "ACCEPT" else "Changed the department"),
                      payload={"decision": decision, "department_id": g.department_id, "ai_confidence": g.confidence})
        g.refresh_from_db()
        return Response(grievance_detail(g, lang_of(request)))


class ContactReveal(Officer):
    """Show the citizen's real name, mobile number and email to one officer, once, with a reason. Every reveal is logged.
    Not possible for confidential cases (identity hiding) or where the citizen did not agree to be contacted."""
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "reveal"

    def post(self, request, ref):
        access, g = _visible_or_404(request, ref)
        reason = str(request.data.get("reason", "")).strip()
        if g.identity_hiding:
            return refuse(request, "err.reveal_protected", 403)
        if not g.consent_to_contact:
            return refuse(request, "err.reveal_no_consent", 403)
        if len(reason) < 5:
            return refuse(request, "err.reveal_reason", 400)
        actions.audit(action="contact_revealed", target=g.reference_no, actor="HUMAN_OFFICER", actor_name=access.label, tool="contact.reveal",
                      reasoning=reason[:200], payload={"fields": ["name", "phone", "email"]})
        return Response({"name": g.contact_name, "phone": g.contact_phone, "email": g.contact_email})


def _satisfaction(qs) -> dict:
    rated = qs.filter(feedback_rating__isnull=False)
    n = rated.count()
    return {"ratings": n, "average": round(rated.aggregate(a=Avg("feedback_rating"))["a"], 2) if n else None}


class Stats(Officer):
    def get(self, request):
        qs = Access(request).visible(Grievance.objects.all())
        total = qs.count()
        return Response({
            "total": total,
            "open": qs.filter(status__in=[s for s in Status.values if s != Status.CLOSED]).count(),
            "human_review": qs.filter(status=Status.UNDER_HUMAN_REVIEW).count(),
            "needs_review": qs.filter(requires_human_review=True, reviewed_at__isnull=True, status__in=[Status.UNDER_HUMAN_REVIEW, Status.SUBMITTED]).count(),
            "unassigned": qs.filter(assigned_to__isnull=True).exclude(status=Status.CLOSED).count(),
            "mine": qs.filter(assigned_to=Access(request).user).exclude(status=Status.CLOSED).count() if Access(request).user else 0,
            "auto_resolved": qs.filter(auto_resolved=True).count(),
            "sensitive": qs.filter(sensitive=True).count(),
            "overdue": qs.filter(due_at__lt=timezone.now()).exclude(status=Status.CLOSED).count(),
            "at_risk": qs.filter(sla_alerted_at__isnull=False, due_at__gte=timezone.now()).exclude(status=Status.CLOSED).count(),
            "duplicates_grouped": qs.filter(group__isnull=False).count(),
            "avg_confidence": round(qs.aggregate(a=Avg("confidence"))["a"] or 0, 3),
            "satisfaction": _satisfaction(qs),
            "by_status": dict(qs.values_list("status").annotate(n=Count("id"))),
            "by_priority": dict(qs.values_list("priority").annotate(n=Count("id"))),
            "by_department": {(d or "-"): n for d, n in qs.values_list("department__name").annotate(n=Count("id"))},
        })


class Audit(Officer):
    def get(self, request):
        access = Access(request)
        qs = AuditLog.objects.all()
        if access.demo:
            qs = qs.filter(target__in=Grievance.objects.filter(channel=DEMO_CHANNEL).values_list("reference_no", flat=True))
        target = request.query_params.get("target")
        if target:
            g = Grievance.objects.filter(reference_no=target.upper()).first()
            if g is not None and not access.can_see(g):
                raise Http404
            qs = qs.filter(target=target.upper())
        elif not access.wide:
            return Response({"error": "Only supervisors and administrators can read the full audit log. Open a case to see its own log."}, status=403)
        if request.query_params.get("actor"):
            qs = qs.filter(actor=request.query_params["actor"])
        return paginate(request, qs, audit_row)


class SlaInsights(Officer):
    def get(self, request):
        access = Access(request)
        qs = access.visible(Grievance.objects.all())
        data = sla.insights(qs, lang_of(request))
        data["satisfaction"] = _satisfaction(qs)
        return Response(data)


class SlaRun(Officer):
    def post(self, request):
        access = Access(request)
        if not access.wide:
            return Response({"error": "Only supervisors can run the deadline sweep."}, status=403)
        demo_cases = Grievance.objects.filter(channel=DEMO_CHANNEL) if access.demo else None
        return Response(sla.run_checks(grievances=demo_cases))


class SlaCron(Public):
    """Called by the scheduler (Vercel Cron sends `Authorization: Bearer $CRON_SECRET`)."""

    def _run(self, request):
        secret = settings.NIVARAN.get("CRON_SECRET", "")
        supplied = request.headers.get("Authorization", "").removeprefix("Bearer ").strip()
        if not secret or not supplied or not secrets.compare_digest(supplied, secret):
            return Response({"error": "Not allowed."}, status=403)
        result = sla.run_checks()
        result["contacts_purged"] = privacy.purge_old_contacts()
        return Response(result)

    get = post = _run


# --- accounts -------------------------------------------------------------------------------------
class Me(Public):
    def get(self, request):
        p = profile_of(request.user)
        if not p:
            return Response({"authenticated": False})
        return Response({"authenticated": True, "name": request.user.get_full_name() or request.user.get_username(),
                         "role": p.role, "department_id": p.department_id, "department": i18n.department_name(p.department, lang_of(request)) or None,
                         "language": p.language, "phone_verified": p.phone_verified, "email_verified": p.email_verified, "can_file": p.can_file})


class MyGrievances(Public):
    """The citizen's own complaints, as little as they need: what, where it stands, who has it, when, and what is waiting for them."""

    def get(self, request):
        if not request.user.is_authenticated:
            return refuse(request, "err.sign_in_needed", 401)
        lang = lang_of(request)
        rows = []
        for g in Grievance.objects.filter(citizen=request.user).select_related("category", "department").order_by("-created_at")[:100]:
            rows.append({"reference_no": g.reference_no, "summary": g.summary or g.description[:120], "status": g.status,
                         "status_label": messages.status_label(g.status, lang),
                         "department": i18n.department_name(g.department, lang) or None,
                         "created_at": g.created_at.isoformat(), "due_at": g.due_at.isoformat() if g.due_at else None,
                         "late": g.sla_state == "breached", "person_reviewing": g.status == Status.UNDER_HUMAN_REVIEW,
                         "can_confirm": g.status == Status.RESOLVED_PENDING})
        p = profile_of(request.user)
        return Response({"results": rows, "counts": {
            "open": sum(1 for r in rows if r["status"] != Status.CLOSED), "waiting_for_you": sum(1 for r in rows if r["can_confirm"]),
            "closed": sum(1 for r in rows if r["status"] == Status.CLOSED)},
            "profile": {"name": request.user.get_full_name(), "phone": channels.mask_phone_display(p.phone),
                        "email": actions.mask_email(request.user.email), "phone_verified": p.phone_verified, "email_verified": p.email_verified}})


class Contact(Public):
    def post(self, request):
        d = request.data
        if d.get("website"):  # honeypot: real people never fill this hidden field
            return Response({"ok": True})
        name, email, msg = str(d.get("name", "")).strip(), str(d.get("email", "")).strip(), str(d.get("message", "")).strip()
        if len(name) < 2 or "@" not in email or len(msg) < 10:
            return refuse(request, "err.contact_invalid", 400)
        ContactMessage.objects.create(name=name[:120], email=email[:254], subject=str(d.get("subject", ""))[:160], message=msg[:2000])
        return Response({"ok": True}, status=201)


# --- public traces (redacted at write time) --------------------------------------------------------
class Traces(Supervisor):
    def get(self, request):
        qs = TraceRecord.objects.all()
        if Access(request).demo:
            qs = qs.filter(grievance_ref__in=Grievance.objects.filter(channel=DEMO_CHANNEL).values_list("reference_no", flat=True))
        if request.query_params.get("name"):
            qs = qs.filter(name=request.query_params["name"])
        return paginate(request, qs, trace_row)


class TraceDetail(Supervisor):
    def get(self, request, trace_id):
        qs = TraceRecord.objects.prefetch_related("spans")
        if Access(request).demo:
            qs = qs.filter(grievance_ref__in=Grievance.objects.filter(channel=DEMO_CHANNEL).values_list("reference_no", flat=True))
        t = get_object_or_404(qs, trace_id=trace_id)
        data = trace_detail(t)
        data["langfuse_url"] = langfuse_trace_url(t.trace_id) if t.langfuse_exported else ""
        return Response(data)

"""Orchestrator: runs the agent pipeline for one grievance and records every step in the trace + audit log.

    Intake (already confirmed by the citizen)  ->  Vector RAG  ->  Policy Agent (master gate)  ->  Priority
        ->  Decision (auto-resolve or human queue)  ->  Actions (assign, work-order webhook, notify)

"Auto-resolution" means the AI completes the *administrative* resolution step for a routine case: it records the
request, routes it, dispatches a work-order and sends the citizen an acknowledgement with the expected timeline.
The case then waits for the citizen's confirmation – the AI never closes anything.
"""
from __future__ import annotations

import logging
import statistics

from django.conf import settings

from core import geo as geo_core
from core.models import Category, Department
from grievances.models import Grievance, Status

from . import actions, assignment, grouping, policy, priority, retrieval
from . import sla as sla_service
from .embeddings import get_embedder
from .tracing import Tracer

log = logging.getLogger(__name__)


def coordination_category() -> Category | None:
    return (Category.objects.filter(subcategory__icontains="wrong department").first()
            or Category.objects.filter(department__name__icontains="coordination").first())


def _precedent_note(g: Grievance, cases: list[dict]) -> str:
    same = [c for c in cases if c["category_id"] == g.category_id]
    done = [c for c in same if c["days_to_resolve"] is not None]
    parts = [f"Routed to {g.department.name}."]
    if done:
        best = done[0]
        if best["similarity"] >= 0.30:  # only quote a precedent that really resembles this complaint
            parts.append(f"Closest resolved precedent {best['case_id']} (similarity {best['similarity']:.2f}): “{best['resolution_text'] or 'no resolution text'}”.")
        med = statistics.median(c["days_to_resolve"] for c in done)
        parts.append(f"Similar cases took a median of {med:g} day(s) against an SLA of {g.category.sla_days}.")
    parts.append("AI-generated suggestion based on past cases – not a verified fact.")
    return " ".join(parts)


def process_submission(g: Grievance, draft: dict, tracer: Tracer | None = None, citizen_corrected: bool = False,
                       conversation_trace_id: str = "") -> Grievance:
    cfg = settings.NIVARAN
    own = tracer is None
    tr = tracer or Tracer("grievance_pipeline", grievance_ref=g.reference_no, session_id=conversation_trace_id,
                          input={"reference": g.reference_no, "language": g.language, "text": g.original_text},
                          metadata={"channel": g.channel})
    model = draft.get("model") or "rules-engine"
    intake_conf = float(draft.get("confidence") or 0.0)
    if citizen_corrected:
        intake_conf = max(intake_conf, 0.85)  # a person chose the category: treat as human-confirmed
    indicators = list(draft.get("sensitive_indicators") or [])
    category = g.category

    with tr.span("citizen_confirmation_gate", agent="IntakeAgent", input={"conversation_trace": conversation_trace_id}) as sp:
        sp.output({"draft": {k: v for k, v in draft.items() if k not in {"original_text"}}, "citizen_corrected": citizen_corrected,
                   "confirmed": True})
        sp.meta(model=model, method=draft.get("method"))

    # 1) Vector RAG -------------------------------------------------------------------------------
    with tr.span("vector_rag_retrieval", agent="CaseMemory", kind="retrieval",
                 input={"query": g.description, "top_k": cfg["RAG_TOP_K"]}) as sp:
        cases = retrieval.search(g.description, k=cfg["RAG_TOP_K"])
        sp.output([{k: c[k] for k in ("case_id", "similarity", "category_id", "resolution_actor", "days_to_resolve")} for c in cases])
        sp.meta(embedder=retrieval.active_embedder_and_index()[0].name)
    votes = retrieval.category_votes(cases)
    agreement = votes.get(g.category_id, 0.0) if g.category_id else 0.0
    confidence = round(0.7 * intake_conf + 0.3 * agreement, 3)

    # 2) Policy Agent (the master gate) -------------------------------------------------------------
    with tr.span("policy_agent", agent="PolicyAgent", input={"category_id": g.category_id, "confidence": confidence,
                                                           "indicators": indicators}) as sp:
        decision = policy.evaluate(category, confidence, indicators, draft.get("alternatives") or [], cases)
        sp.output(decision.as_dict())
        sp.meta(rule_source="grievance_category_master", rag_agreement=round(agreement, 3), intake_confidence=intake_conf)

    # 2b) Duplicate grouping + recurrence -------------------------------------------------------------
    with tr.span("duplicate_detection", agent="GroupingAgent", kind="retrieval",
                 input={"category_id": g.category_id, "taluka": g.taluka, "locality": g.locality}) as sp:
        match, match_sim = grouping.find_match(g)
        reporters = grouping.reporters_if_joined(g, match) if match else 1
        recur = grouping.recurrence(g, match)
        sp.output({"matched": bool(match), "similarity": round(match_sim, 3), "incident": (match.group.code if match and match.group_id else None),
                   "distinct_reporters": reporters, "recurrence": recur})

    # 3) Priority ----------------------------------------------------------------------------------
    with tr.span("priority_scoring", agent="PriorityAgent",
                 input={"urgency": g.urgency, "people_affected": g.people_affected, "distinct_reporters": reporters, "recurrence": recur}) as sp:
        pr = priority.score(category.default_priority if category else "MEDIUM", g.urgency, g.people_affected, decision.sensitive,
                            distinct_reporters=reporters, recurrence=recur)
        sp.output(pr)

    # 4) Decision ----------------------------------------------------------------------------------
    coord = coordination_category()
    uncertain = category is None or (confidence < decision.threshold and not decision.sensitive)
    with tr.span("decision", agent="DecisionAgent", input={"human_review": decision.human_review}) as sp:
        if uncertain and coord:
            route_dept, assignee, sla = coord.department, coord.default_assignee, coord.sla_days
            route_reason = "category uncertain -> District Grievance Coordination Cell triages (no automatic guess)"
        elif category:
            route_dept, assignee, sla = category.department, category.default_assignee, category.sla_days
            route_reason = f"routed by Category Master ({category.category_id} -> {category.department_id})"
        else:
            route_dept, assignee, sla = Department.objects.first(), "Duty Officer (Demo)", 3
            route_reason = "fallback routing"
        outcome = "HUMAN_QUEUE" if decision.human_review else "AUTO_RESOLVE_PENDING_CONFIRMATION"
        sp.output({"outcome": outcome, "department": route_dept.department_id, "assignee": assignee, "sla_days": sla,
                   "route_reason": route_reason, "policy_rule": decision.rule})

    tr.protect = tr.protect or decision.sensitive or decision.identity_hiding  # public traces never carry their free text

    # persist the evidence on the grievance
    g.confidence = confidence
    g.sensitive = decision.sensitive
    g.identity_hiding = decision.identity_hiding
    g.requires_human_review = decision.human_review
    g.policy_rule = decision.rule
    g.policy_reasons = decision.reasons
    g.retrieved_cases = [{k: c[k] for k in ("case_id", "similarity", "category", "resolution_text", "resolution_actor", "days_to_resolve", "text")} for c in cases]
    g.priority, g.priority_score, g.priority_breakdown = pr["label"], pr["score"], pr
    g.recurrence_count = recur
    g.intake_method, g.intake_model = draft.get("method", ""), model
    actions.compute_due(g, sla)
    g.trace_id = tr.trace_id
    g.save()
    first = sla_service.assess(g)  # so the desk shows a deadline risk straight away; the sweep keeps it fresh
    g.sla_risk, g.sla_risk_note = first["risk"], first["note"][:300]
    g.save(update_fields=["sla_risk", "sla_risk_note"])
    group, match, match_sim = grouping.join_incident(g, match, match_sim)
    if group:
        reporters = grouping.distinct_reporters(group)
        actions.add_event(g, "AI_SYSTEM", "group", g.duplicate_note)
        actions.audit(action="duplicate_grouping", target=g.reference_no, agent="GroupingAgent", model=model, confidence=round(match_sim, 3),
                      tool="grouping.find_match", reasoning=g.duplicate_note, trace_id=tr.trace_id,
                      payload={"incident": group.code, "distinct_reporters": reporters})
        grouping.rescore_group(group, trace_id=tr.trace_id)
        g.refresh_from_db(fields=["priority", "priority_score", "priority_breakdown"])

    # 5) Actions (tool use) -----------------------------------------------------------------------
    with tr.span("tool_use_actions", agent="ActionAgent", kind="tool") as sp:
        actions.audit(action="policy_decision", target=g.reference_no, agent="PolicyAgent", model=model, confidence=confidence,
                      tool="policy.evaluate", policy_rule=decision.rule, reasoning="; ".join(decision.reasons), trace_id=tr.trace_id,
                      payload={"outcome": outcome, "sensitive": decision.sensitive, "identity_hiding": decision.identity_hiding,
                               "retrieved": [c["case_id"] for c in cases]})
        actions.assign_department(g, route_dept, assignee, trace_id=tr.trace_id, model=model, confidence=confidence, reasoning=route_reason)
        officer, load = assignment.least_loaded_officer(route_dept)
        if officer:  # routing only: status, priority and every policy rule are untouched, and any officer can take it over
            g.assigned_to = officer
            g.save(update_fields=["assigned_to"])
            actions.audit(action="auto_assign", target=g.reference_no, agent="DecisionAgent", model="load-balance-v1", tool="assignment.least_loaded",
                          reasoning=f"Offered to the least-loaded officer of {route_dept.name} ({load} open cases)", trace_id=tr.trace_id,
                          payload={"officer_id": officer.pk, "open_cases": load})
        if decision.human_review:
            actions.set_status(g, Status.UNDER_HUMAN_REVIEW, message="Held for human review: " + "; ".join(decision.reasons[:2]))
            actions.create_work_order(g, "LINKED_REPORT" if g.group_id else "ROUTING", trace_id=tr.trace_id, model=model, confidence=confidence)
            actions.notify(g, "human_review", trace_id=tr.trace_id)
        else:
            g.auto_resolved = True
            g.ai_resolution_note = (f"Linked to incident {g.group.code}: the department already has this problem on its list, so no second work order is raised. " if g.group_id else "") + _precedent_note(g, cases)
            actions.set_status(g, Status.RESOLVED_PENDING, message="AI completed the administrative resolution step (routed + acknowledged); awaiting citizen confirmation")
            actions.create_work_order(g, "LINKED_REPORT" if g.group_id else "ROUTING", trace_id=tr.trace_id, model=model, confidence=confidence)
            actions.audit(action="auto_resolve", target=g.reference_no, agent="DecisionAgent", model=model, confidence=confidence,
                          tool="db.update", policy_rule=decision.rule,
                          reasoning="Policy allows auto-resolution; closure still needs the citizen's confirmation.", trace_id=tr.trace_id)
            actions.notify(g, "auto_resolved", trace_id=tr.trace_id)
        if recur >= grouping.CHRONIC_AT:
            coord_dept = sla_service.coordination_department()
            if coord_dept:
                grouping.escalate_chronic(g, coord_dept, trace_id=tr.trace_id, model=model)
        sp.output({"status": g.status, "work_orders": g.work_orders.count(), "notifications": g.notifications.count()})

    if own:
        tr.finish(output={"status": g.status, "outcome": outcome, "confidence": confidence, "sensitive": g.sensitive,
                          "department": route_dept.department_id, "priority": g.priority})
    return g


def create_grievance(draft: dict, *, contact: dict | None = None, channel: str = "web_chat", conversation_trace_id: str = "",
                     citizen_corrected: bool = False, original_text: str | None = None, citizen=None, session_id: str = "", geo: dict | None = None) -> Grievance:
    """Create a grievance from a citizen-confirmed draft and run the pipeline."""
    contact = contact or {}
    category = Category.objects.filter(category_id=draft.get("category_id")).first()
    description = (draft.get("description") or "").strip()
    g = Grievance(
        channel=channel, language=draft.get("language", "en"), original_text=original_text or draft.get("original_text") or description,
        description=description, category=category, taluka=draft.get("taluka") or "", locality=draft.get("locality") or "",
        urgency=draft.get("urgency") or "MEDIUM", people_affected=draft.get("people_affected"),
        missing_details=draft.get("missing_details") or [], summary=(draft.get("summary") or "")[:300],
        sentiment=draft.get("sentiment") or "neutral", sentiment_score=float(draft.get("sentiment_score") or 0),
        consent_to_contact=bool(contact.get("consent")),
        contact_name=contact.get("name", "") if contact.get("consent") else "",
        contact_email=contact.get("email", "") if contact.get("consent") else "",
        contact_phone=contact.get("phone", "") if contact.get("consent") else "",
        citizen=citizen if (citizen is not None and getattr(citizen, "is_authenticated", False)) else None,
        reporter_key=grouping.reporter_key(contact, session_id or conversation_trace_id, citizen),
    )
    if geo:  # where the citizen was, only if they allowed it: {lat, lng, accuracy_m}
        g.geo_lat, g.geo_lng, g.geo_accuracy_m = geo["lat"], geo["lng"], geo.get("accuracy_m")
        g.nearest_taluka = geo_core.nearest_taluka(geo["lat"], geo["lng"])[0]
    emb = get_embedder()
    try:
        g.embedding, g.embedding_model = emb.embed(g.description), emb.name
    except Exception:  # remote embedder down -> local fallback keeps the system working
        from .embeddings import LocalHashEmbedder

        local = LocalHashEmbedder()
        g.embedding, g.embedding_model = local.embed(g.description), local.name
    g.save()
    actions.add_event(g, "CITIZEN", "submitted", "Citizen reviewed the AI draft and confirmed submission")
    actions.audit(action="citizen_confirmed_submission", target=g.reference_no, actor="CITIZEN",
                  reasoning="Citizen confirmed the structured draft" + (" after correcting the category" if citizen_corrected else ""),
                  payload={"category_id": g.category_id, "language": g.language})
    return process_submission(g, draft, citizen_corrected=citizen_corrected, conversation_trace_id=conversation_trace_id)

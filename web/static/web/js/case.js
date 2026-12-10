/* One case, as an officer sees it. The citizen's contact details stay masked until the officer gives a reason (which is logged). */
import { $, h, icon, api, toast, T, hasT, asLoginRedirect, fmtDate, stamp, pill, meter, flagsFor, pct, riskBadge, actorText, statusText, STATUS_KEYS } from "./core.js";
import { gallery, uploader } from "./photos.js";
import { provenance } from "./provenance.js";

const app = $("#app");
const ref = app.dataset.ref;
let g = null;
let departments = [];
let tab = "timeline";
let pipeNode = null;
let revealed = null; // { name, phone, email, until }
let revealTimer = null;

const json = (o) => h("pre", { class: "json" }, JSON.stringify(o, null, 2));
const fail = (e) => { if (!asLoginRedirect(e)) toast(e.message, "error"); };

async function post(path, body, done) {
  try { g = await api(`grievances/${ref}/${path}/`, { method: "POST", body }); toast(done); render(); }
  catch (e) { fail(e); }
}

/* ---------- who filed it, where they were ---------- */
function contactPanel() {
  const c = g.contact;
  const kids = [h("h2", {}, icon("lock"), " ", T("case.contact.title"))];
  if (c.protected) {
    kids.push(h("p", {}, h("span", { class: "flag flag--grape" }, icon("eye-off"), T("flag.identity_hidden")), " ", T("case.contact.hidden")));
    return h("div", { class: "panel panel--grape contact" }, ...kids);
  }
  const shown = revealed || c;
  const hasAny = c.name || c.phone || c.email;
  if (!hasAny) kids.push(h("p", { class: "hint" }, T("case.contact.none")));
  else {
    kids.push(h("dl", { class: "kv" },
      c.name || revealed ? [h("dt", {}, T("case.contact.name")), h("dd", { class: "masked" }, shown.name || "-")] : null,
      c.phone || revealed ? [h("dt", {}, T("case.contact.phone")), h("dd", { class: "masked" }, shown.phone || "-")] : null,
      c.email || revealed ? [h("dt", {}, T("case.contact.email")), h("dd", { class: "masked" }, shown.email || "-")] : null));
    kids.push(h("p", { class: "hint" }, c.account ? (c.phone_verified ? T("case.contact.verified") : T("case.contact.unverified")) : T("case.contact.no_account")));
  }
  if (revealed) {
    kids.push(h("p", { class: "hint", id: "reveal-timer", role: "status" }, T("case.contact.timer", { n: Math.max(0, Math.ceil((revealed.until - Date.now()) / 1000)) })));
  } else if (hasAny && c.can_reveal) {
    const reason = h("input", { class: "input", id: "reveal-reason", maxlength: 200, placeholder: T("case.contact.reason_ph") });
    kids.push(h("p", { class: "hint" }, T("case.contact.masked")),
      h("div", { class: "field" }, h("label", { for: "reveal-reason" }, T("case.contact.reason")), reason),
      h("button", { class: "btn btn--small", type: "button", onclick: () => reveal(reason.value) }, icon("eye-off"), T("case.contact.go")));
  } else if (hasAny && !c.consent) {
    kids.push(h("p", { class: "hint" }, T("case.contact.no_consent")));
  }
  return h("div", { class: "panel panel--grape contact" }, ...kids);
}

async function reveal(reason) {
  try {
    const d = await api(`grievances/${ref}/contact/`, { method: "POST", body: { reason } });
    revealed = { ...d, until: Date.now() + 60000 };
    render();
    clearInterval(revealTimer);
    revealTimer = setInterval(() => {
      if (!revealed || Date.now() >= revealed.until) { clearInterval(revealTimer); revealed = null; render(); return; }
      const t = $("#reveal-timer");
      if (t) t.textContent = T("case.contact.timer", { n: Math.max(0, Math.ceil((revealed.until - Date.now()) / 1000)) });
    }, 1000);
  } catch (e) { fail(e); }
}

function locationPanel() {
  if (g.identity_hiding) return "";
  const l = g.location;
  const kids = [h("h2", {}, icon("map-pin"), " ", T("case.loc.title"))];
  if (!l) kids.push(h("p", { class: "hint" }, T("case.loc.none")));
  else {
    const lat = l.lat.toFixed(5);
    const lng = l.lng.toFixed(5);
    kids.push(h("p", { style: "margin:.2rem 0" }, T("case.loc.at", { lat, lng, m: l.accuracy_m ?? "?" })),
      l.nearest_taluka ? h("p", { class: "hint", style: "margin:.2rem 0" }, T("case.loc.nearest", { name: l.nearest_taluka_label || l.nearest_taluka })) : null,
      h("p", { style: "margin:.4rem 0" }, l.matches_claim
        ? h("span", { class: "flag flag--leaf" }, icon("check"), T("case.loc.match"))
        : h("span", { class: "flag" }, icon("triangle-alert"), T("case.loc.mismatch", { claimed: g.taluka_label || g.taluka || "-" }))),
      h("a", { class: "btn btn--small", href: `https://www.openstreetmap.org/?mlat=${lat}&mlon=${lng}#map=15/${lat}/${lng}`, target: "_blank", rel: "noopener" }, icon("external-link"), T("case.loc.map")));
  }
  return h("div", { class: "panel" }, ...kids);
}

/* ---------- human review ---------- */
function reviewPanel() {
  if (!g.review_pending) {
    return g.reviewed_at ? h("p", { class: "hint" }, icon("check"), " ", T("case.review.done", { date: fmtDate(g.reviewed_at) })) : "";
  }
  const dept = h("select", { id: "rv-dept" }, departments.map((d) => h("option", { value: d.department_id, selected: d.department_id === g.department_id }, d.name)));
  const note = h("input", { class: "input", id: "rv-note", maxlength: 300 });
  const reason = g.policy_reason || T("case.review.reason_none");
  return h("div", { class: "panel panel--grape" },
    h("h2", {}, icon("users"), " ", T("case.review.title")),
    h("p", {}, T("case.review.text", { reason })),
    h("p", {}, h("b", {}, `${T("case.f.department")}: `), g.department || "-"),
    h("div", { class: "field" }, h("label", { for: "rv-note" }, T("case.review.note")), note),
    h("div", { class: "slip__actions" },
      h("button", { class: "btn btn--leaf", type: "button", onclick: () => post("review", { decision: "ACCEPT", note: note.value }, T("case.review.saved")) }, icon("check"), T("case.review.accept"))),
    h("div", { class: "field", style: "margin-top:1rem" }, h("label", { for: "rv-dept" }, T("case.review.dept")), dept,
      h("button", { class: "btn btn--small", style: "margin-top:.4rem", type: "button",
        onclick: () => post("review", { decision: "REASSIGN", department_id: dept.value, note: note.value }, T("case.review.saved")) }, icon("rotate-ccw"), T("case.review.reassign"))));
}

/* ---------- the case itself ---------- */
function complaintPanel() {
  return h("div", { class: "panel" }, h("h2", {}, T("case.complaint")),
    h("p", {}, g.description),
    g.original_text && g.original_text.trim() !== g.description.trim() ? h("details", {}, h("summary", {}, T("case.original")), h("p", { class: "json", style: "white-space:pre-wrap" }, g.original_text)) : null,
    h("dl", { class: "kv", style: "margin-top:.8rem" },
      h("dt", {}, T("case.f.category")), h("dd", {}, g.category || T("case.undetermined")),
      h("dt", {}, T("case.f.place")), h("dd", {}, [g.locality, g.taluka_label || g.taluka].filter(Boolean).join(", ") || "-"),
      h("dt", {}, T("case.f.department")), h("dd", {}, `${g.department || "-"}${g.assignee ? ` (${g.assignee})` : ""}`),
      h("dt", {}, T("case.f.urgency")), h("dd", {}, hasT(`level.${g.urgency}`) ? T(`level.${g.urgency}`) : g.urgency),
      h("dt", {}, T("case.f.people")), h("dd", {}, g.people_affected ?? T("case.not_stated")),
      h("dt", {}, T("case.f.missing")), h("dd", {}, (g.missing_details || []).join(", ") || T("case.none")),
      h("dt", {}, T("case.f.deadline")), h("dd", {}, `${g.due_at ? fmtDate(g.due_at, false) : "-"}${g.sla_state === "breached" ? ` ${T("case.past_deadline")}` : ""}`),
      h("dt", {}, T("case.f.language")), h("dd", {}, g.language)));
}

function slaPanel() {
  const sla = g.sla || {};
  const live = sla.live || null;
  const bits = [];
  const risk = live ? live.risk : sla.risk;
  if (g.status !== "CLOSED" && risk != null) bits.push(h("p", {}, T("case.sla.risk"), " ", riskBadge(risk)));
  const note = (live && live.note) || sla.note;
  if (note) bits.push(h("p", { class: "hint" }, note));
  if (live && live.expected_days_left != null) bits.push(h("p", { class: "hint" }, T("case.sla.similar", { n: live.expected_days_left })));
  if (sla.alerted_at) bits.push(h("p", {}, icon("clock"), " ", T("case.sla.alerted", { date: fmtDate(sla.alerted_at) })));
  if (sla.escalated_at) bits.push(h("p", {}, icon("trending-up"), " ", T("case.sla.escalated", { date: fmtDate(sla.escalated_at) })));
  return bits.length ? h("div", { class: "panel" }, h("h2", {}, T("case.sla.title")), ...bits) : "";
}

function incidentPanel() {
  const members = g.incident_members || [];
  if (!g.incident && !g.duplicate_note && !(g.recurrence_count >= 3)) return "";
  return h("div", { class: "panel panel--grape" }, h("h2", {}, g.incident ? T("case.inc.title", { code: g.incident }) : T("case.inc.related")),
    g.duplicate_note ? h("p", {}, g.duplicate_note) : null,
    g.recurrence_count >= 3 ? h("p", {}, icon("rotate-ccw"), " ", T("case.inc.recur", { n: g.recurrence_count })) : null,
    members.length ? h("ul", {}, members.map((m) => h("li", {}, h("a", { href: `/officer/g/${m.reference_no}/` }, m.reference_no), `: ${m.summary || "-"} (${statusText(m.status)})`))) : null,
    h("p", { class: "hint" }, T("case.inc.note")));
}

function whyPanel() {
  const bd = g.priority_breakdown || {};
  const comps = Object.entries(bd.components || {});
  const bar = (label, value, max, text) => h("div", { class: "bar" }, h("span", {}, label), h("span", { class: "bar__track" }, h("i", { style: `width:${Math.min(100, (value / max) * 100)}%` })), h("span", {}, text));
  return h("div", { class: "panel panel--grape" }, h("h2", {}, T("case.why.title")),
    h("p", { class: "hint" }, T("case.why.english")),
    h("div", { class: `rule ${g.sensitive ? "rule--sensitive" : ""}` }, h("b", {}, T("case.why.rule")), h("div", {}, g.policy_rule || "-")),
    h("ul", {}, (g.policy_reasons || []).map((r) => h("li", {}, r))),
    h("p", { class: "hint" }, T("case.why.classified", { model: g.intake_model || g.intake_method, pct: pct(g.confidence) }), " ", meter(g.confidence)),
    h("h3", { style: "margin-top:1rem" }, T("case.why.priority", { n: bd.score ?? g.priority_score })),
    h("div", { class: "bars" }, comps.map(([k, v]) => bar(k, v, 60, v))),
    bd.floor_note ? h("p", { class: "hint" }, bd.floor_note) : null,
    h("p", { class: "hint" }, bd.note || ""),
    h("h3", { style: "margin-top:1rem" }, T("case.why.similar")),
    (g.retrieved_cases || []).map((c) => h("div", { class: "case" },
      h("div", { class: "bar", style: "grid-template-columns:5rem 1fr 3rem" }, h("b", {}, c.case_id), h("span", { class: "bar__track" }, h("i", { style: `width:${pct(c.similarity)}` })), h("span", {}, pct(c.similarity))),
      h("div", {}, c.text), h("div", { class: "hint" }, [c.category, c.days_to_resolve != null ? T("case.why.days", { n: c.days_to_resolve }) : null, c.resolution_actor].filter(Boolean).join("  ·  ")))));
}

function actionPanel() {
  const dept = h("select", { id: "dept" }, departments.map((d) => h("option", { value: d.department_id, selected: d.department_id === g.department_id }, d.name)));
  const status = h("select", { id: "status" }, STATUS_KEYS.map((v) => h("option", { value: v, selected: v === g.status }, statusText(v))));
  const note = h("input", { class: "input", id: "note", maxlength: 300, placeholder: T("case.act.note_ph") });
  return h("div", { class: "panel panel--gold" }, h("h2", {}, T("case.act.title")),
    h("p", {}, g.assigned_to ? T("case.act.taken_by", { name: g.assigned_to }) : T("case.act.nobody"), " ",
      h("button", { class: "btn btn--small", type: "button", onclick: () => post("take", {}, T("desk.taken")) }, g.assigned_to ? T("case.act.take_over") : T("case.act.take"))),
    h("div", { class: "cols2" },
      h("div", { class: "field" }, h("label", { for: "dept" }, T("case.act.reassign_to")), dept,
        h("button", { class: "btn btn--small", style: "margin-top:.4rem", type: "button", onclick: () => post("assign", { department_id: dept.value, note: note.value }, T("case.act.saved")) }, T("case.act.reassign"))),
      h("div", { class: "field" }, h("label", { for: "status" }, T("case.act.set_status")), status,
        h("button", { class: "btn btn--small", style: "margin-top:.4rem", type: "button", onclick: () => post("status", { status: status.value, note: note.value }, T("case.act.saved")) }, T("case.act.update")))),
    h("div", { class: "field" }, h("label", { for: "note" }, T("case.act.note")), note),
    h("p", { class: "hint" }, T("case.act.logged")));
}

function photoPanel() {
  const kids = [h("h2", {}, icon("camera"), " ", T("track.photos")), gallery(g.photos || [], { staff: true, extra: provenance })];
  if (g.identity_hiding) kids.push(h("p", { class: "hint" }, T("photo.staff_blocked")));
  else kids.push(uploader({ path: `grievances/${ref}/photos/`, kinds: [["AFTER", T("photo.kind.after")], ["BEFORE", T("photo.kind.before")]], onDone: (d) => { g = d; render(); } }));
  return h("div", { class: "panel" }, ...kids);
}

function replyPanel() {
  const msg = h("textarea", { id: "reply", maxlength: 500, rows: 3, placeholder: T("case.reply.ph") });
  return h("div", { class: "panel" }, h("h2", {}, icon("message-square"), " ", T("case.reply.title")),
    h("p", { class: "hint" }, T("case.reply.help")),
    h("div", { class: "field" }, h("label", { for: "reply" }, T("case.reply.label")), msg),
    h("button", { class: "btn btn--small", type: "button", disabled: g.status === "CLOSED", onclick: () => post("reply", { message: msg.value }, T("case.reply.sent")) }, icon("send"), T("case.reply.send")));
}

function notesPanel() {
  const body = h("textarea", { id: "note-body", maxlength: 2000, rows: 3 });
  return h("div", { class: "panel panel--gold" }, h("h2", {}, icon("sticky-note"), " ", T("case.notes.title")),
    h("p", { class: "hint" }, T("case.notes.help")),
    (g.notes || []).length ? g.notes.map((n) => h("div", { class: "case" }, h("div", { class: "hint" }, `${n.author} · ${fmtDate(n.created_at)}`), h("div", { style: "white-space:pre-wrap" }, n.body))) : h("p", { class: "hint" }, T("case.notes.none")),
    h("div", { class: "field", style: "margin-top:.6rem" }, h("label", { for: "note-body" }, T("case.notes.new")), body),
    h("button", { class: "btn btn--small", type: "button", onclick: () => post("notes", { body: body.value }, T("case.notes.saved")) }, T("case.notes.save")));
}

function feedbackLine() {
  if (!g.feedback) return "";
  return h("div", { class: "panel panel--leaf" }, icon("check"), " ", T("case.feedback", { n: g.feedback.rating }), g.feedback.comment ? h("div", { class: "hint" }, `“${g.feedback.comment}”`) : null);
}

function tabsPanel() {
  const names = { timeline: T("case.tab.timeline"), audit: T("case.tab.audit", { n: g.audit.length }), orders: T("case.tab.orders", { n: g.work_orders.length }), messages: T("case.tab.messages", { n: g.notifications.length }) };
  const tabs = h("div", { class: "tabs", role: "tablist" }, Object.entries(names).map(([k, label]) =>
    h("button", { type: "button", role: "tab", "aria-selected": String(k === tab), onclick: () => { tab = k; render(); } }, label)));
  let body;
  if (tab === "timeline") {
    body = h("ul", { class: "timeline" }, g.timeline.map((e) => h("li", { dataset: { actor: e.actor } }, h("time", {}, fmtDate(e.time)), h("span", { class: "actor" }, actorText(e.actor)), " ", e.message)));
  } else if (tab === "audit") {
    body = h("div", { class: "tablewrap" }, h("table", { class: "audit" },
      h("thead", {}, h("tr", {}, ["time", "actor", "model", "confidence", "reasoning"].map((x) => h("th", {}, T(`case.audit.${x}`))))),
      h("tbody", {}, g.audit.map((a) => h("tr", {}, h("td", {}, fmtDate(a.timestamp)), h("td", {}, actorText(a.actor), h("div", { class: "hint" }, a.action)), h("td", {}, a.model || "-"),
        h("td", {}, a.confidence != null ? pct(a.confidence) : "-"),
        h("td", {}, a.reasoning, a.payload && Object.keys(a.payload).length ? h("details", {}, h("summary", {}, T("case.audit.details")), json(a.payload)) : null))))));
  } else if (tab === "orders") {
    body = g.work_orders.length ? g.work_orders.map((w) => h("div", { class: "case" }, h("b", {}, T("case.orders.to", { kind: w.kind, dept: w.department })),
      h("div", { class: "hint" }, `${w.webhook} · ${w.status} · ${fmtDate(w.created_at)}`), h("details", {}, h("summary", {}, T("case.orders.payload")), json(w.payload)))) : h("p", { class: "empty" }, T("case.orders.none"));
  } else {
    body = g.notifications.length ? g.notifications.map((n) => h("div", { class: "case" }, h("b", {}, n.subject),
      h("div", { class: "hint" }, T("case.msg.line", { channel: n.channel, to: n.recipient, provider: n.provider })),
      h("div", {}, h("span", { class: `flag ${n.status === "SENT" ? "flag--leaf" : n.status === "FAILED" ? "" : "flag--grape"}` }, hasT(`case.msg.${n.status}`) ? T(`case.msg.${n.status}`) : n.status))))
      : h("p", { class: "empty" }, T("case.msg.none"));
  }
  return h("div", { class: "panel" }, tabs, body);
}

async function pipeline() {
  if (!g.trace_id || !window.NIVARAN.wide) return null;
  try {
    const t = await api(`traces/${g.trace_id}/`);
    return h("div", {}, h("h2", { style: "font-size:1.2rem" }, T("case.pipeline.title")),
      h("div", { class: "flow" }, t.spans.map((s) => h("div", { class: "flow__step" }, h("b", {}, s.agent || s.name), h("span", { class: "hint" }, `${s.duration_ms} ms`)))),
      h("p", { class: "hint" }, h("a", { href: `/officer/ai-activity/${g.trace_id}/` }, T("case.pipeline.open"))));
  } catch { return null; }
}

async function render() {
  const head = h("div", { class: "token", style: "grid-template-columns:1fr auto" },
    h("div", {}, h("div", { class: "token__label" }, T("case.label")), h("h1", { class: "token__no" }, g.reference_no),
      h("div", { style: "display:flex;flex-wrap:wrap;gap:.3rem;margin-top:.5rem" }, pill(g.priority), flagsFor(g))),
    stamp(g.status));
  if (!pipeNode) pipeNode = await pipeline();
  app.replaceChildren(head, reviewPanel(), pipeNode || "",
    g.ai_resolution_note ? h("div", { class: "panel panel--leaf" }, h("b", {}, `${T("case.ai_did")} `), g.ai_resolution_note) : "",
    slaPanel(), incidentPanel(),
    h("div", { class: "split" },
      h("div", {}, complaintPanel(), contactPanel(), locationPanel(), actionPanel(), replyPanel(), photoPanel(), notesPanel()),
      h("div", {}, feedbackLine(), whyPanel())),
    tabsPanel());
}

(async () => {
  try {
    const [detail, depts] = await Promise.all([api(`grievances/${ref}/`), api("departments/")]);
    g = detail;
    departments = depts;
    await render();
  } catch (e) {
    if (!asLoginRedirect(e)) app.replaceChildren(h("div", { class: "panel panel--chilli" }, e.status === 404 ? T("case.not_found") : e.message));
  }
})();

/* Revealed contact details hide again as soon as the tab is left. */
document.addEventListener("visibilitychange", () => { if (document.hidden && revealed) { revealed = null; clearInterval(revealTimer); render(); } });

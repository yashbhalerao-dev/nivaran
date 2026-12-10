/* Complaint assistant for a signed-in, confirmed citizen. Everything shown comes from T() so it follows the page language.
   The draft slip never shows how sure the AI is: the citizen only checks facts (category, place, urgency, what happened). */
import { $, $$, h, icon, api, upload, toast, lang, T, getPosition } from "./core.js";

const log = $("#log");
const form = $("#composer");
const textarea = $("#text");
const sendBtn = $("#send");
const micBtn = $("#mic");
const listening = $("#listening");

const state = {
  sessionId: null, draft: null, edits: {}, slipNode: null, categories: [], talukas: [], labels: {}, positions: {},
  busy: false, location: null, locTried: false, locMsg: "", nearest: null,
};
let uid = 0;

const talukaName = (name) => state.labels[name] || name;

/* ---------------- chat log ---------------- */
function say(role, text) {
  const node = h("div", { class: `msg msg--${role}` }, text);
  log.append(node);
  log.scrollTop = log.scrollHeight;
  return node;
}

function setBusy(on) {
  state.busy = on;
  sendBtn.disabled = on;
}

async function startSession() {
  try {
    const [session, cats, tal] = await Promise.all([
      api("chat/session/", { method: "POST", body: { language: lang } }),
      api("categories/"), api("talukas/"),
    ]);
    state.sessionId = session.session_id;
    state.categories = cats;
    state.talukas = tal.talukas;
    state.labels = tal.labels || {};
    state.positions = tal.positions || {};
    say("bot", T("chat.greeting"));
  } catch (err) {
    say("note", err.message);
  }
}

async function send() {
  const text = textarea.value.trim();
  if (!text || state.busy) return;
  if (!state.sessionId) { await startSession(); if (!state.sessionId) return; }
  say("user", text);
  textarea.value = "";
  setBusy(true);
  const pending = say("bot", "…");
  try {
    const res = await api("chat/message/", { method: "POST", body: { session_id: state.sessionId, text } });
    pending.remove();
    res.messages.forEach((m) => say("bot", m));
    if (res.draft) { state.draft = res.draft; state.edits = {}; renderSlip(true); }
    else if (res.tracking) renderTracking(res.tracking);
  } catch (err) {
    pending.remove();
    say("note", err.message);
  } finally {
    setBusy(false);
  }
}

/* ---------------- device location ---------------- */
const rad = (d) => (d * Math.PI) / 180;
function km(a, b) {
  const dLat = rad(b[0] - a[0]);
  const dLng = rad(b[1] - a[1]);
  const x = Math.sin(dLat / 2) ** 2 + Math.cos(rad(a[0])) * Math.cos(rad(b[0])) * Math.sin(dLng / 2) ** 2;
  return 12742 * Math.asin(Math.sqrt(x));
}
function nearestTaluka(lat, lng) {
  let best = null;
  for (const [name, pos] of Object.entries(state.positions)) {
    const d = km([lat, lng], pos);
    if (!best || d < best.d) best = { name, d };
  }
  return best && best.d <= 140 ? best.name : null;
}

/* Asks the browser for the device position. Never blocks submitting: a refusal is just a note under the button. */
async function askLocation() {
  state.locTried = true;
  state.locMsg = T("loc.finding");
  const res = await getPosition();
  if (res.ok) {
    state.location = { lat: res.lat, lng: res.lng, accuracy: Math.round(res.accuracy || 0) };
    state.nearest = nearestTaluka(res.lat, res.lng);
    state.locMsg = "";
    if (state.nearest && !state.edits.taluka && !(state.draft && state.draft.taluka)) state.edits.taluka = state.nearest;
  } else {
    state.location = null;
    state.nearest = null;
    state.locMsg = T(`loc.${res.reason}`);
  }
  return res;
}

async function useLocation() {
  captureEdits();
  state.locMsg = T("loc.finding");
  renderSlip(false, false);
  await askLocation();
  renderSlip(false, false);
}

function removeLocation() {
  captureEdits();
  state.location = null;
  state.nearest = null;
  state.locMsg = "";
  renderSlip(false, false);
}

/* ---------------- the draft slip ---------------- */
const field = (label, control, id) => h("div", { class: "field" }, h("label", { for: id }, label), control);

function captureEdits() {
  if (!state.slipNode) return;
  const f = state.slipNode.querySelector("form");
  if (!f) return;
  const v = (n) => f.elements[n]?.value;
  state.edits = { category_id: v("category_id"), taluka: v("taluka"), locality: v("locality"), urgency: f.elements.urgency?.value,
    description: v("description"), consent: f.elements.consent?.checked };
}

function locationBlock(chosen) {
  const where = state.location;
  const kids = [h("span", { class: "label" }, icon("map-pin"), " ", T("loc.title"))];
  if (where) {
    kids.push(h("p", { class: "hint" }, T("loc.added", { m: where.accuracy || "?" }), " ", state.nearest ? T("loc.nearest", { name: talukaName(state.nearest) }) : ""));
    if (state.nearest && chosen && chosen !== state.nearest) {
      kids.push(h("p", { class: "note", role: "status" }, T("loc.differs", { chosen: talukaName(chosen), near: talukaName(state.nearest) })));
    }
    kids.push(h("button", { class: "btn btn--small", type: "button", onclick: removeLocation }, icon("x"), T("loc.remove")));
  } else {
    kids.push(h("button", { class: "btn btn--small", type: "button", onclick: useLocation }, icon("map-pin"), T("loc.button")));
    kids.push(h("p", { class: "hint", role: "status" }, state.locMsg || T("loc.why")));
  }
  return h("div", { class: "locbox" }, ...kids);
}

function renderSlip(fresh = false, capture = true) {
  if (capture) captureEdits();
  const d = state.draft;
  const e = { category_id: d.category_id, taluka: d.taluka, locality: d.locality, urgency: d.urgency, description: d.description,
    ...Object.fromEntries(Object.entries(state.edits).filter(([, x]) => x !== undefined)) };
  const n = ++uid;
  const catSel = h("select", { id: `c${n}`, name: "category_id" }, h("option", { value: "" }, T("slip.unclear")));
  const byGroup = new Map();
  state.categories.forEach((c) => { if (!byGroup.has(c.category)) byGroup.set(c.category, []); byGroup.get(c.category).push(c); });
  byGroup.forEach((items, name) => {
    const g = h("optgroup", { label: name });
    items.forEach((c) => g.append(h("option", { value: c.category_id, selected: c.category_id === e.category_id }, c.subcategory)));
    catSel.append(g);
  });
  const talSel = h("select", { id: `t${n}`, name: "taluka", onchange: () => { captureEdits(); renderSlip(false, false); } },
    h("option", { value: "" }, T("slip.choose")),
    state.talukas.map((x) => h("option", { value: x, selected: x === e.taluka }, talukaName(x))));
  const seg = h("div", { class: "seg", role: "radiogroup", "aria-label": T("slip.urgency") });
  ["LOW", "MEDIUM", "HIGH", "CRITICAL"].forEach((lv) => {
    seg.append(h("input", { type: "radio", name: "urgency", id: `u${n}${lv}`, value: lv, checked: lv === e.urgency }), h("label", { for: `u${n}${lv}` }, T(`level.${lv}`)));
  });
  const meta = state.categories.find((c) => c.category_id === e.category_id);
  const dept = meta ? meta.department : d.department;
  const days = meta ? meta.sla_days : d.sla_days;

  const frm = h("form", { autocomplete: "off", onsubmit: (ev) => { ev.preventDefault(); confirmDraft(frm); } },
    h("div", { class: "slip__title" },
      h("h3", {}, T("slip.title")),
      d.sensitive_hint || meta?.sensitive ? h("span", { class: "stamp stamp--UNDER_HUMAN_REVIEW" }, T("slip.sensitive")) : null),
    field(T("slip.category"), catSel, `c${n}`),
    dept ? h("p", { class: "hint" }, icon("building-2"), " ", `${T("slip.goes_to")}: ${dept}`, days ? `  ·  ${T("slip.deadline", { n: days })}` : "") : null,
    h("div", { class: "cols2" }, field(T("slip.taluka"), talSel, `t${n}`), field(T("slip.locality"), h("input", { id: `l${n}`, name: "locality", maxlength: 80, value: e.locality || "" }), `l${n}`)),
    locationBlock(e.taluka),
    h("div", { class: "field" }, h("span", { class: "label" }, T("slip.urgency")), seg),
    field(T("slip.description"), h("textarea", { id: `d${n}`, name: "description", maxlength: 1200 }, e.description || ""), `d${n}`),
    h("div", { class: "slip__tear", "aria-hidden": "true" }),
    h("label", { class: "check check--wrap" }, h("input", { type: "checkbox", name: "consent", checked: e.consent !== false }), T("slip.consent")),
    h("div", { class: "slip__actions", style: "margin-top:.8rem" },
      h("button", { class: "btn btn--leaf", type: "submit" }, icon("check"), T("slip.confirm")),
      h("button", { class: "btn", type: "button", onclick: () => { captureEdits(); textarea.focus(); } }, icon("pencil"), T("slip.edit"))));
  const slip = h("div", { class: `slip ${fresh ? "slip--new" : ""}` }, frm);
  if (state.slipNode) state.slipNode.replaceWith(slip); else log.append(slip);
  state.slipNode = slip;
  if (fresh) log.scrollTop = log.scrollHeight;
}

async function confirmDraft(frm) {
  if (state.busy) return;
  const v = (n) => frm.elements[n]?.value ?? "";
  setBusy(true);
  const btn = frm.querySelector("button[type=submit]");
  btn.disabled = true;
  btn.lastChild.textContent = T("slip.sending");
  try {
    // The browser asks for the location once, when the citizen submits. A refusal never stops the complaint.
    if (!state.locTried && !state.location) await askLocation();
    const body = {
      session_id: state.sessionId,
      edits: { category_id: v("category_id") || undefined, taluka: v("taluka"), locality: v("locality"), urgency: frm.elements.urgency.value, description: v("description") },
      consent: frm.elements.consent.checked,
    };
    if (state.location) body.location = state.location;
    const res = await api("chat/confirm/", { method: "POST", body });
    state.slipNode.remove(); state.slipNode = null; state.draft = null; state.edits = {};
    res.messages.forEach((m) => say("bot", m));
    renderTracking(res.tracking);
  } catch (err) {
    toast(err.message, "error");
    btn.disabled = false;
    btn.lastChild.textContent = T("slip.confirm");
  } finally {
    setBusy(false);
  }
}

function renderTracking(tk) {
  const node = h("div", { class: "slip slip--new" },
    h("div", { class: "slip__title" }, h("h3", {}, tk.reference_no), h("span", { class: `stamp stamp--${tk.status} stamp--new` }, tk.status_label)),
    h("p", { class: "hint" }, [tk.department, tk.due_text].filter(Boolean).join("  ·  ")),
    h("div", { class: "slip__tear", "aria-hidden": "true" }),
    h("div", { class: "slip__actions" }, h("a", { class: "btn btn--gold", href: `/track/${tk.reference_no}/` }, icon("ticket"), T("slip.track"))));
  log.append(node);
  log.scrollTop = log.scrollHeight;
  state.location = null; state.locTried = false; state.locMsg = ""; state.nearest = null;
}

/* ---------------- voice (Web Speech API; text always works) ---------------- */
const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
let recog = null;
let listeningOn = false;
const VOICE_LANG = { en: "en-IN", hi: "hi-IN", mr: "mr-IN" };

function stopListening() {
  listeningOn = false;
  micBtn.setAttribute("aria-pressed", "false");
  micBtn.setAttribute("aria-label", T("chat.mic"));
  listening.hidden = true;
}

if (SR) {
  micBtn.hidden = false;
  form.style.gridTemplateColumns = "1fr auto auto";
  micBtn.addEventListener("click", () => {
    if (listeningOn) { recog?.stop(); return; }
    recog = new SR();
    recog.lang = VOICE_LANG[lang] || "en-IN";
    recog.interimResults = true;
    recog.continuous = false;
    const base = textarea.value ? textarea.value.trim() + " " : "";
    recog.onresult = (ev) => { textarea.value = base + [...ev.results].map((r) => r[0].transcript).join(" "); };
    recog.onerror = (ev) => { stopListening(); if (ev.error !== "aborted" && ev.error !== "no-speech") toast(T("chat.voice_error", { error: ev.error }), "error"); };
    recog.onend = stopListening;
    try {
      recog.start();
      listeningOn = true;
      micBtn.setAttribute("aria-pressed", "true");
      micBtn.setAttribute("aria-label", T("chat.stop"));
      listening.textContent = T("chat.listening");
      listening.hidden = false;
    } catch { stopListening(); }
  });
} else {
  form.style.gridTemplateColumns = "1fr auto";
  // Firefox and some phone browsers have no speech recognition: record a short clip and let the server write it out, if it can.
  if (navigator.mediaDevices?.getUserMedia && window.MediaRecorder) {
    api("health/").then((info) => { if (info.llm_provider === "gemini") enableRecorder(); }).catch(() => { /* typing still works */ });
  }
}

function enableRecorder() {
  micBtn.hidden = false;
  form.style.gridTemplateColumns = "1fr auto auto";
  let rec = null;
  let stream = null;
  let timer = null;
  micBtn.addEventListener("click", async () => {
    if (rec && rec.state === "recording") { rec.stop(); return; }
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); }
    catch { toast(T("chat.mic_blocked"), "error"); return; }
    const chunks = [];
    const mime = ["audio/webm;codecs=opus", "audio/webm", "audio/ogg;codecs=opus", "audio/mp4"].find((m) => MediaRecorder.isTypeSupported(m)) || "";
    rec = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined);
    rec.ondataavailable = (ev) => { if (ev.data.size) chunks.push(ev.data); };
    rec.onstop = async () => {
      stream.getTracks().forEach((tk) => tk.stop());
      clearTimeout(timer);
      listeningOn = false;
      micBtn.setAttribute("aria-pressed", "false");
      micBtn.setAttribute("aria-label", T("chat.mic"));
      const blob = new Blob(chunks, { type: rec.mimeType || "audio/webm" });
      if (!blob.size) { listening.hidden = true; return; }
      listening.textContent = T("chat.transcribing");
      const fd = new FormData();
      fd.append("audio", blob, "voice");
      fd.append("language", lang);
      try {
        const out = await upload("chat/transcribe/", fd);
        if (out.text) { textarea.value = (textarea.value ? `${textarea.value.trim()} ` : "") + out.text; textarea.focus(); }
        else toast(T("chat.no_speech"), "error");
      } catch (e) { toast(e.message, "error"); }
      finally { listening.hidden = true; }
    };
    rec.start();
    listeningOn = true;
    micBtn.setAttribute("aria-pressed", "true");
    micBtn.setAttribute("aria-label", T("chat.stop"));
    listening.textContent = T("chat.listening");
    listening.hidden = false;
    timer = setTimeout(() => rec.state === "recording" && rec.stop(), 45000);
  });
}

/* ---------------- wiring ---------------- */
$$("#chips .chip").forEach((c) => c.addEventListener("click", () => { textarea.value = c.textContent; send(); }));
form.addEventListener("submit", (ev) => { ev.preventDefault(); send(); });
textarea.addEventListener("keydown", (ev) => { if (ev.key === "Enter" && !ev.shiftKey) { ev.preventDefault(); send(); } });
startSession();

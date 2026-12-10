/* Shared helpers: safe DOM building (no innerHTML with user text), fetch wrapper, language state, tiny i18n. */
export const $ = (sel, root = document) => root.querySelector(sel);
export const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

export function h(tag, attrs = {}, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === false || v == null) continue;
    if (k === "class") node.className = v;
    else if (k === "dataset") Object.assign(node.dataset, v);
    else if (k.startsWith("on") && typeof v === "function") node.addEventListener(k.slice(2), v);
    else if (k === "html") throw new Error("html attribute is not allowed");
    else node.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat()) {
    if (kid == null || kid === false) continue;
    node.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
  }
  return node;
}

export function icon(name, cls = "") {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", `icon ${cls}`.trim());
  svg.setAttribute("aria-hidden", "true");
  const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
  use.setAttribute("href", `${window.NIVARAN.iconsUrl}#i-${name}`);
  svg.append(use);
  return svg;
}

export function csrfToken() {
  return (document.cookie.match(/csrftoken=([^;]+)/) || [])[1] || "";
}

export async function api(path, { method = "GET", body } = {}) {
  const headers = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (method !== "GET") headers["X-CSRFToken"] = csrfToken();
  const res = await fetch(`/api/${path}`, { method, headers, body: body !== undefined ? JSON.stringify(body) : undefined, credentials: "same-origin" });
  let data = null;
  try { data = await res.json(); } catch { /* empty body */ }
  if (!res.ok) {
    const err = new Error((data && (data.error || data.detail)) || `Request failed (${res.status})`);
    err.status = res.status;
    throw err;
  }
  return data;
}

/* Multipart upload (photos, voice recordings). The browser sets the boundary, so no Content-Type here. */
export async function upload(path, formData) {
  const res = await fetch(`/api/${path}`, { method: "POST", headers: { Accept: "application/json", "X-CSRFToken": csrfToken() }, body: formData, credentials: "same-origin" });
  let data = null;
  try { data = await res.json(); } catch { /* empty body */ }
  if (!res.ok) {
    const err = new Error((data && (data.error || data.detail)) || (res.status === 413 ? "The file is too large." : `Upload failed (${res.status})`));
    err.status = res.status;
    throw err;
  }
  return data;
}

/* Shrink a photo in the browser before upload: phone cameras produce 5-12 MB files and hosting limits request bodies near 4.5 MB.
   Drawing to a canvas also drops the EXIF block (the server strips it again regardless). Falls back to the original file. */
export async function shrinkImage(file, maxSide = 1600, quality = 0.85) {
  try {
    const bmp = await createImageBitmap(file, { imageOrientation: "from-image" });
    const scale = Math.min(1, maxSide / Math.max(bmp.width, bmp.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(bmp.width * scale);
    canvas.height = Math.round(bmp.height * scale);
    canvas.getContext("2d").drawImage(bmp, 0, 0, canvas.width, canvas.height);
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", quality));
    return blob && blob.size < file.size ? new File([blob], "photo.jpg", { type: "image/jpeg" }) : file;
  } catch { return file; }
}

export function toast(message, kind = "info") {
  const t = h("div", { class: `toast ${kind === "error" ? "toast--error" : ""}`, role: "status" }, message);
  document.body.append(t);
  setTimeout(() => t.remove(), 4200);
}

/* ---- language ----
   The server decides the language (cookie, then the account) and writes it on <html lang>. Every string the scripts show comes from
   /i18n/<lang>.json, loaded once here, so no page keeps its own English text. T(key, {n: 3}) fills {n} in the sentence. */
export const lang = document.documentElement.lang || "en";
export const getLang = () => lang;
const LOCALES = { en: "en-IN", hi: "hi-IN", mr: "mr-IN" };
export const locale = LOCALES[lang] || "en-IN";

let DICT = {};
try {
  const res = await fetch(window.NIVARAN.i18nUrl, { credentials: "same-origin" });
  if (res.ok) DICT = await res.json();
} catch { /* offline: keys are shown instead of text, the page still works */ }

export function T(key, vars) {
  let text = DICT[key];
  if (text === undefined) { console.warn("missing translation", key); return key; }
  if (vars) for (const [k, v] of Object.entries(vars)) text = text.split(`{${k}}`).join(String(v));
  return text;
}
export const hasT = (key) => DICT[key] !== undefined;

/* One-off messages carried in the address, e.g. after deleting an account. */
export function flash() {
  const q = new URLSearchParams(location.search);
  if (q.has("deleted")) {
    toast(T("my.deleted"));
    q.delete("deleted");
    history.replaceState(null, "", location.pathname + (q.toString() ? `?${q}` : ""));
  }
}

/* ---- device location ----
   Asks the browser for the position, which shows the browser's own permission prompt. Call it from a click, not on page load.
   Resolves to {ok: true, lat, lng, accuracy} or {ok: false, reason: "denied" | "unavailable" | "timeout" | "unsupported"}. */
export function getPosition({ timeout = 12000 } = {}) {
  return new Promise((resolve) => {
    if (!("geolocation" in navigator)) return resolve({ ok: false, reason: "unsupported" });
    navigator.geolocation.getCurrentPosition(
      (p) => resolve({ ok: true, lat: p.coords.latitude, lng: p.coords.longitude, accuracy: p.coords.accuracy }),
      (e) => resolve({ ok: false, reason: e.code === 1 ? "denied" : e.code === 3 ? "timeout" : "unavailable" }),
      { enableHighAccuracy: true, timeout, maximumAge: 60000 });
  });
}

/* ---- shared presentation helpers ---- */
export const STATUS_KEYS = ["SUBMITTED", "UNDER_HUMAN_REVIEW", "ROUTED", "RESOLVED_PENDING", "CLOSED"];
export const statusText = (status) => (hasT(`status.${status}`) ? T(`status.${status}`) : status);
export const actorText = (actor) => (hasT(`actor.${actor}`) ? T(`actor.${actor}`) : actor);
export const levelText = (level) => (hasT(`level.${level}`) ? T(`level.${level}`) : level);

export function fmtDate(iso, withTime = true) {
  if (!iso) return "-";
  const d = new Date(iso);
  const opts = withTime ? { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" } : { day: "2-digit", month: "short", year: "numeric" };
  return d.toLocaleString(locale, opts);
}
export const stamp = (status, label) => h("span", { class: `stamp stamp--${status}` }, label || statusText(status));
export const pill = (p) => h("span", { class: `pill pill--${p}` }, levelText(p));
export const pct = (x) => `${Math.round((x || 0) * 100)}%`;
export function meter(value, low = 0.7) {
  return h("span", { class: `meter ${value < low ? "is-low" : ""}`, role: "img", "aria-label": pct(value) }, h("i", { style: `width:${pct(value)}` }));
}
/* Staff-side flags on a case row. (Citizens never see these.) */
export function flagsFor(g) {
  const out = [];
  if (g.sensitive) out.push(h("span", { class: "flag" }, icon("shield-alert"), T("flag.sensitive")));
  if (g.identity_hiding) out.push(h("span", { class: "flag flag--grape" }, icon("eye-off"), T("flag.identity_hidden")));
  if (g.review_pending) out.push(h("span", { class: "flag flag--grape" }, icon("users"), T("flag.needs_person")));
  if (g.auto_resolved) out.push(h("span", { class: "flag flag--leaf" }, icon("check"), T("flag.ai_handled")));
  if (g.sla_state === "breached") out.push(h("span", { class: "flag" }, icon("clock"), T("flag.past_deadline")));
  if (g.escalated) out.push(h("span", { class: "flag flag--grape" }, icon("trending-up"), T("flag.escalated")));
  if (g.reports_in_incident > 1) out.push(h("span", { class: "flag flag--grape" }, icon("users"), T("flag.reports_one_incident", { n: g.reports_in_incident })));
  return out;
}
export function riskBadge(risk) {
  if (risk == null) return h("span", { class: "sub" }, "-");
  const band = risk >= 0.7 ? "high" : risk >= 0.4 ? "mid" : "low";
  return h("span", { class: `risk risk--${band}`, title: T("flag.risk_title") }, pct(risk));
}
/* A request that came back 401/403: send the person to the right sign-in page for their side of the system. */
export function asLoginRedirect(err) {
  if (err.status === 401 || err.status === 403) {
    const staff = location.pathname.startsWith("/officer");
    location.href = `${staff ? "/officer/login/" : "/accounts/login/"}?next=${encodeURIComponent(location.pathname)}`;
    return true;
  }
  return false;
}

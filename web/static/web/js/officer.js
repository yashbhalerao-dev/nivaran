/* Officer dashboard: what needs a person first, then everything else. Department-scoped by the server. */
import { $, h, icon, api, toast, T, asLoginRedirect, fmtDate, stamp, pill, meter, flagsFor, pct, riskBadge } from "./core.js";

const rows = $("#rows");
const filters = $("#filters");
const queuesEl = $("#queues");
const QUEUES = {
  review: { params: { review: "1" }, count: "needs_review" },
  open: { params: { open: "1" }, count: "open" },
  mine: { params: { mine: "1", open: "1" }, count: "mine" },
  overdue: { params: { overdue: "1" }, count: "overdue" },
  closed: { params: { status: "CLOSED" }, count: null },
};
let queue = "review";
let page = 1;
let stats = null;
let timer;

function query() {
  const p = new URLSearchParams(QUEUES[queue].params);
  for (const [k, v] of new FormData(filters).entries()) if (v) p.set(k, v);
  p.set("page", page);
  p.set("page_size", 25);
  return p.toString();
}

async function take(ref) {
  try { await api(`grievances/${ref}/take/`, { method: "POST", body: {} }); toast(T("desk.taken")); refresh(); }
  catch (e) { if (!asLoginRedirect(e)) toast(e.message, "error"); }
}

function row(g) {
  const url = `/officer/g/${g.reference_no}/`;
  const go = () => { location.href = url; };
  const owner = g.assigned_to
    ? g.assigned_to
    : g.status === "CLOSED" ? "-" : h("div", {}, h("span", { class: "sub" }, T("desk.not_taken")), " ",
      h("button", { class: "btn btn--small", type: "button", onclick: (e) => { e.stopPropagation(); take(g.reference_no); } }, T("desk.take")));
  return h("tr", { class: `row ${g.review_pending ? "row--review" : ""}`, dataset: { priority: g.priority }, tabindex: 0, onclick: go, onkeydown: (e) => { if (e.key === "Enter") go(); } },
    h("td", {}, h("a", { class: "ref", href: url, onclick: (e) => e.stopPropagation() }, g.reference_no), h("div", { class: "sub" }, fmtDate(g.created_at, false))),
    h("td", {}, h("div", {}, g.summary || "-"), h("div", { class: "sub" }, [g.category, g.taluka_label, g.department].filter(Boolean).join("  ·  ")),
      h("div", { style: "display:flex;flex-wrap:wrap;gap:.3rem;margin-top:.3rem" }, flagsFor(g))),
    h("td", {}, pill(g.priority), h("div", { class: "sub" }, T("desk.score", { n: g.priority_score }))),
    h("td", {}, stamp(g.status)),
    h("td", {}, meter(g.confidence), " ", pct(g.confidence)),
    h("td", {}, g.due_at ? fmtDate(g.due_at, false) : "-", g.sla_state === "breached" ? h("div", { class: "sub", style: "color:var(--chilli);font-weight:600" }, T("desk.past_deadline"))
      : g.status === "CLOSED" ? null : h("div", {}, riskBadge(g.sla_risk))),
    h("td", {}, owner));
}

function drawStats() {
  if (!stats) return;
  const tile = (n, key, q, extra) => h("button", { type: "button", class: "stat", "aria-pressed": String(q === queue && !extra), onclick: () => {
    if (extra) filters.elements[extra].checked = true;
    setQueue(q);
  } }, h("b", {}, String(n)), h("span", { class: "hint" }, T(`desk.stat.${key}`)));
  $("#stats").replaceChildren(tile(stats.needs_review, "review", "review"), tile(stats.unassigned, "unassigned", "open", "unassigned"),
    tile(stats.mine, "mine", "mine"), tile(stats.overdue, "overdue", "overdue"), tile(stats.open, "open", "open"));
}

function drawTabs() {
  queuesEl.replaceChildren(...Object.entries(QUEUES).map(([k, q]) => h("button", { type: "button", role: "tab", "aria-selected": String(k === queue), onclick: () => setQueue(k) },
    T(`desk.tab.${k}`), q.count && stats ? h("span", { class: "count" }, String(stats[q.count])) : null)));
  $("#queue-hint").textContent = T(`desk.hint.${queue}`);
}

async function loadStats() {
  try { stats = await api("stats/"); } catch (e) { asLoginRedirect(e); }
  drawStats();
  drawTabs();
}

async function loadList(append = false) {
  try {
    const res = await api(`grievances/?${query()}`);
    if (!append) rows.replaceChildren();
    if (!res.results.length && !append) rows.append(h("tr", {}, h("td", { colspan: 7, class: "empty" }, queue === "review" ? T("desk.empty_review") : T("desk.empty"))));
    res.results.forEach((g) => rows.append(row(g)));
    const shown = rows.querySelectorAll("tr.row").length;
    $("#count").replaceChildren(shown ? T("desk.showing", { shown, total: res.count }) + " " : "",
      res.next ? h("button", { class: "btn btn--small", type: "button", onclick: () => { page += 1; loadList(true); } }, T("desk.more")) : "");
  } catch (e) { if (!asLoginRedirect(e)) rows.replaceChildren(h("tr", {}, h("td", { colspan: 7, class: "empty" }, e.message))); }
}

function setQueue(q) { queue = q; page = 1; drawTabs(); drawStats(); loadList(); }
function refresh() { page = 1; loadStats(); loadList(); }

filters.addEventListener("change", () => { page = 1; loadList(); });
filters.addEventListener("input", (e) => { if (e.target.name === "q") { clearTimeout(timer); timer = setTimeout(() => { page = 1; loadList(); }, 300); } });
filters.addEventListener("submit", (e) => e.preventDefault());

(async () => {
  const dept = $("#f-dept");
  if (dept) {
    try { (await api("departments/")).forEach((d) => dept.append(h("option", { value: d.department_id }, d.name))); } catch { /* the filter just stays on "Any" */ }
  }
  await loadStats();
  if (stats && !stats.needs_review) queue = "open";
  drawTabs();
  drawStats();
  loadList();
})();

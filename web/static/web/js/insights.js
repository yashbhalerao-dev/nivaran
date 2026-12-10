import { $, h, api, toast, T, asLoginRedirect, pct } from "./core.js";

const deptName = (r) => r.name || T("ins.dept.unassigned");

function totals(t) {
  const stat = (n, key) => h("div", { class: "stat" }, h("b", {}, String(n)), h("span", { class: "hint" }, T(`ins.stat.${key}`)));
  $("#totals").replaceChildren(stat(t.open, "open"), stat(t.at_risk, "at_risk"), stat(t.overdue, "overdue"));
}

function attention(rows) {
  const box = $("#attention");
  if (!rows.length) { box.replaceChildren(h("div", { class: "panel panel--leaf" }, T("ins.ok"))); return; }
  box.replaceChildren(h("div", { class: "panel panel--gold" }, h("h2", {}, T("ins.attention")), h("ul", {}, rows.map((r) =>
    h("li", {}, T("ins.attention_line", { name: deptName(r), overdue: r.overdue, at_risk: r.at_risk, unassigned: r.unassigned }),
      r.hist_breach_rate != null ? T("ins.attention_hist", { pct: pct(r.hist_breach_rate), days: Math.round(r.hist_median_days) }) : "")))));
}

function depts(rows) {
  const box = $("#depts");
  if (!rows.length) { box.replaceChildren(h("p", { class: "empty" }, T("ins.dept.empty"))); return; }
  const max = Math.max(...rows.map((r) => r.open));
  box.replaceChildren(...rows.map((r) => {
    const ok = Math.max(0, r.open - r.overdue - r.at_risk);
    const w = (n) => `${(n / max) * 100}%`;
    return h("div", { class: "dept-row" },
      h("div", {}, h("b", {}, deptName(r)), h("div", { class: "sub" }, T("ins.dept.line", { open: r.open, days: r.oldest_days, unassigned: r.unassigned }))),
      h("div", { class: "stack", role: "img", "aria-label": T("ins.dept.aria", { ok, risk: r.at_risk, late: r.overdue }) },
        h("i", { class: "ok", style: `width:${w(ok)}` }), h("i", { class: "risk-seg", style: `width:${w(r.at_risk)}` }), h("i", { class: "late", style: `width:${w(r.overdue)}` })),
      h("div", { class: "sub" }, r.hist_breach_rate != null ? T("ins.dept.hist", { pct: pct(r.hist_breach_rate) }) : T("ins.dept.nohist")));
  }));
}

function cats(rows) {
  const box = $("#cats");
  if (!rows.length) { box.replaceChildren(h("p", { class: "empty" }, T("ins.slow.empty"))); return; }
  box.replaceChildren(...rows.map((c) => h("div", { class: "bar", style: "grid-template-columns:12rem 1fr 3rem" },
    h("span", {}, c.label), h("span", { class: "bar__track" }, h("i", { style: `width:${pct(c.breach_rate)}` })), h("span", {}, pct(c.breach_rate)))));
}

function workload(rows) {
  const box = $("#workload");
  if (!rows.length) { box.replaceChildren(h("p", { class: "empty" }, T("ins.work.empty"))); return; }
  box.replaceChildren(h("ul", {}, rows.map((r) => h("li", {}, T("ins.work.line", { name: r.assigned_to__first_name || r.assigned_to__username, n: r.n })))));
}

async function load() {
  try {
    const d = await api("sla/insights/");
    totals(d.totals); attention(d.attention_rows); depts(d.departments); cats(d.slowest_categories); workload(d.workload);
  } catch (e) { if (!asLoginRedirect(e)) toast(e.message, "error"); }
}

$("#sweep")?.addEventListener("click", async () => {
  const out = $("#sweep-out");
  out.textContent = T("ins.sweeping");
  try {
    const r = await api("sla/run/", { method: "POST", body: {} });
    out.textContent = T("ins.sweep_done", { checked: r.checked ?? 0, alerts: r.alerts ?? 0, esc: r.escalations ?? 0 });
    load();
  } catch (e) { out.textContent = e.message; }
});
load();

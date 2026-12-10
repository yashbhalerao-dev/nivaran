import { $, h, icon, api, fmtDate, T } from "./core.js";

const json = (o) => h("pre", { class: "json" }, JSON.stringify(o, null, 2));

function summarise(o) {
  if (!o || typeof o !== "object") return "-";
  return Object.entries(o).filter(([, v]) => v !== null && typeof v !== "object").slice(0, 4).map(([k, v]) => `${k}: ${typeof v === "number" ? Math.round(v * 100) / 100 : v}`).join("  ·  ") || "-";
}

async function list() {
  const rows = $("#rows");
  try {
    const res = await api("traces/?page_size=50");
    if (!res.results.length) rows.append(h("tr", {}, h("td", { colspan: 5, class: "empty" }, T("ai.empty"))));
    res.results.forEach((t) => rows.append(h("tr", { class: "row", onclick: () => { location.href = `/officer/ai-activity/${t.trace_id}/`; } },
      h("td", {}, fmtDate(t.started_at)), h("td", {}, h("a", { href: `/officer/ai-activity/${t.trace_id}/`, onclick: (e) => e.stopPropagation() }, t.name)),
      h("td", {}, t.grievance_ref || "-"), h("td", {}, summarise(t.output)), h("td", {}, `${t.duration_ms} ms`))));
    $("#count").textContent = T("ai.count", { n: res.count });
  } catch (e) { rows.append(h("tr", {}, h("td", { colspan: 5, class: "empty" }, e.message))); }
}

async function detail(app) {
  try {
    const t = await api(`traces/${app.dataset.trace}/`);
    const max = Math.max(...t.spans.map((s) => s.duration_ms), 1);
    app.replaceChildren(
      h("p", {}, h("a", { href: "/officer/ai-activity/" }, `\u2190 ${T("ai.all")}`)),
      h("div", { class: "token", style: "grid-template-columns:1fr auto" },
        h("div", {}, h("div", { class: "token__label" }, `${t.name} · ${fmtDate(t.started_at)}`), h("div", { class: "token__no", style: "font-size:1.4rem" }, t.grievance_ref || t.trace_id)),
        h("span", { class: "stamp stamp--ROUTED" }, `${t.duration_ms} ms`)),
      t.langfuse_url ? h("p", {}, h("a", { class: "btn btn--small", href: t.langfuse_url, rel: "noopener" }, icon("external-link"), T("ai.langfuse"))) : "",
      h("div", { class: "panel" }, h("h2", {}, T("ai.steps")),
        t.spans.map((s) => h("div", { class: "case" },
          h("div", { class: "bar", style: "grid-template-columns:12rem 1fr 5rem" }, h("b", {}, s.agent || s.name), h("span", { class: "bar__track" }, h("i", { style: `width:${Math.max(2, (s.duration_ms / max) * 100)}%` })), h("span", {}, `${s.duration_ms} ms`)),
          h("div", { class: "hint" }, `${s.kind}${s.metadata?.model ? ` · ${s.metadata.model}` : ""}`),
          h("details", {}, h("summary", {}, T("ai.saw")), s.input ? h("div", {}, h("b", {}, T("ai.input")), json(s.input)) : "", s.output ? h("div", {}, h("b", {}, T("ai.output")), json(s.output)) : "")))),
      h("div", { class: "panel" }, h("h2", {}, T("ai.summary")), json({ input: t.input, output: t.output })));
  } catch (e) { app.replaceChildren(h("div", { class: "panel panel--chilli" }, e.status === 404 ? T("ai.not_found") : e.message)); }
}

const app = $("#app");
if (app && app.dataset.trace) detail(app); else list();

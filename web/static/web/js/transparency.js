import { $, h, api, fmtDate, T } from "./core.js";

const DASH = "–";
const stat = (n, label, note) => h("div", { class: "stat" }, h("b", {}, String(n)), h("span", { class: "hint" }, label), n === DASH && note ? h("div", { class: "hint" }, note) : null);
const show = (v, fmt = (x) => x) => (v == null ? DASH : fmt(v));

(async () => {
  try {
    const d = await api("public/stats/");
    const later = T("open.later");
    $("#totals").replaceChildren(
      stat(d.filed, T("open.stat.filed")), stat(d.closed, T("open.stat.closed")), stat(d.open, T("open.stat.open")),
      stat(show(d.closed_on_time_percent, (x) => `${x}%`), T("open.stat.on_time"), later),
      stat(show(d.median_days_to_close, (x) => T("open.days", { n: x })), T("open.stat.median"), later),
      stat(d.satisfaction.average == null ? DASH : `${d.satisfaction.average} / 5`, T("open.stat.rating"), later));
    const maxDept = Math.max(1, ...d.by_department.map((x) => x.filed));
    $("#depts").replaceChildren(...(d.by_department.length ? d.by_department.map((x) => h("div", { class: "dept-row", style: "grid-template-columns:12rem 1fr auto" },
      h("b", {}, x.department),
      h("div", { class: "stack", role: "img", "aria-label": T("open.dept.aria", { filed: x.filed, closed: x.closed }) },
        h("i", { style: `background:var(--leaf);width:${(x.closed / maxDept) * 100}%` }), h("i", { style: `background:var(--grape);width:${((x.filed - x.closed) / maxDept) * 100}%` })),
      h("span", {}, `${x.closed}/${x.filed}`))) : [h("p", { class: "hint" }, T("open.dept.none"))]));
    $("#other").textContent = d.other_departments_filed ? T("open.other", { n: d.other_departments_filed }) : "";
    const maxCat = Math.max(1, ...d.by_category.map((x) => x.filed));
    $("#cats").replaceChildren(...(d.by_category.length ? d.by_category.map((x) => h("div", { class: "bar", style: "grid-template-columns:12rem 1fr 3rem" },
      h("span", {}, x.category), h("span", { class: "bar__track" }, h("i", { style: `width:${(x.filed / maxCat) * 100}%` })), h("span", {}, x.filed)))
      : [h("p", { class: "hint" }, T("open.cat.none"))]));
    $("#when").textContent = T("open.updated", { time: fmtDate(d.generated_at) });
  } catch (e) { $("#totals").replaceChildren(h("p", { class: "empty" }, e.message)); }
})();

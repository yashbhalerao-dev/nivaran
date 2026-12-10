/* The citizen's own dashboard: counts, their complaints, masked account details, download and delete. */
import { $, h, api, T, fmtDate, stamp, flash, asLoginRedirect } from "./core.js";

const rows = $("#rows");

function row(g) {
  const url = `/track/${g.reference_no}/`;
  const go = () => { location.href = url; };
  const notes = [];
  if (g.can_confirm) notes.push(T("my.waiting"));
  else if (g.person_reviewing) notes.push(T("my.reviewing"));
  if (g.late && g.status !== "CLOSED") notes.push(T("my.late"));
  return h("tr", { class: "row", tabindex: 0, onclick: go, onkeydown: (e) => { if (e.key === "Enter") go(); } },
    h("td", {}, h("a", { class: "ref", href: url, onclick: (e) => e.stopPropagation() }, g.reference_no), h("div", { class: "sub" }, fmtDate(g.created_at, false))),
    h("td", {}, h("div", {}, g.summary || "-"), h("div", { class: "sub" }, g.department || "")),
    h("td", {}, stamp(g.status, g.status_label), ...notes.map((n) => h("div", { class: "sub" }, n))),
    h("td", {}, g.due_at ? fmtDate(g.due_at, false) : "-"));
}

function counts(c) {
  $("#counts").replaceChildren(
    ...[["open", c.open], ["waiting", c.waiting_for_you], ["closed", c.closed]].map(([k, n]) =>
      h("div", { class: "stat" }, h("b", {}, String(n)), h("span", { class: "hint" }, T(`my.count.${k}`)))));
}

function profile(p) {
  const mark = (ok) => h("span", { class: `flag ${ok ? "flag--leaf" : ""}` }, ok ? T("my.profile.verified") : T("my.profile.unverified"));
  $("#profile").replaceChildren(
    h("dt", {}, T("my.profile.name")), h("dd", {}, p.name || "-"),
    h("dt", {}, T("my.profile.phone")), h("dd", {}, p.phone || "-", " ", mark(p.phone_verified)),
    h("dt", {}, T("my.profile.email")), h("dd", {}, p.email || "-"));
}

(async () => {
  flash();
  try {
    const res = await api("me/grievances/");
    counts(res.counts);
    profile(res.profile);
    if (!res.results.length) {
      rows.replaceChildren(h("tr", {}, h("td", { colspan: 4, class: "empty" }, T("my.empty"))));
      return;
    }
    rows.replaceChildren(...res.results.map(row));
  } catch (e) {
    if (asLoginRedirect(e)) return;
    rows.replaceChildren(h("tr", {}, h("td", { colspan: 4, class: "empty" }, e.message)));
  }
})();

$("#delete-form")?.addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const msg = $("#del-msg");
  msg.textContent = "";
  if (!$("#del-ok").checked) { msg.textContent = T("my.delete.tick"); return; }
  try {
    await api("me/delete/", { method: "POST", body: { password: $("#del-pw").value } });
    location.href = "/?deleted=1";
  } catch (e) { msg.textContent = e.message; }
});

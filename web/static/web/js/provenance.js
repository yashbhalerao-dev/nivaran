/* "Where did this photo come from?" Shown to officers under each photo. These are signals, never a verdict. */
import { h, icon, T, hasT, fmtDate } from "./core.js";

const ICON = { ok: "check", info: "info", warn: "triangle-alert", alert: "shield-alert" };

export function provenance(photo) {
  const p = photo.provenance;
  if (!p) return null;
  const lines = (p.signals || []).map((s) => {
    const params = { ...s.params };
    if (Array.isArray(params.markers)) params.markers = params.markers.join(", ");
    return h("li", { class: `prov__sig prov__sig--${s.level}` }, icon(ICON[s.level] || "info"), " ", hasT(`prov.${s.code}`) ? T(`prov.${s.code}`, params) : s.code);
  });
  const facts = [];
  if (p.camera) facts.push(T("prov.camera", { camera: p.camera }));
  if (p.taken_at) facts.push(T("prov.taken", { time: p.taken_at }));
  return h("details", { class: `prov prov--${p.level}`, open: p.level === "warn" || p.level === "alert" },
    h("summary", {}, icon(ICON[p.level] || "info"), " ", h("b", {}, T("prov.title")), " ", h("span", { class: `flag flag--prov-${p.level}` }, T(`prov.level.${p.level}`))),
    lines.length ? h("ul", {}, lines) : null,
    facts.length ? h("p", { class: "hint" }, facts.join(" · ")) : null,
    photo.uploaded_by_verified != null ? h("p", { class: "hint" }, photo.uploaded_by_verified ? T("prov.uploader.verified") : T("prov.uploader.unverified")) : null,
    h("p", { class: "hint" }, T("prov.note")));
}

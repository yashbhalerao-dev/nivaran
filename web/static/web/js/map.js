/* Hotspot map. Leaflet is vendored (BSD-2); tiles come from OpenStreetMap and are drawn in greyscale by CSS so the palette stays ours. */
import { $, h, api, asLoginRedirect, T } from "./core.js";

const rows = $("#rows");
const catSelect = $("#f-cat");
const L = window.L;
let map = null;
let layer = null;
const markers = new Map();

function colour(heat) {
  if (heat >= 16) return "#C92A22";
  if (heat >= 8) return "#FF7A1A";
  if (heat >= 4) return "#FFB703";
  return "#1F7A3A";
}

function initMap(centre) {
  map = L.map("map", { scrollWheelZoom: false, attributionControl: true }).setView(centre, 8);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 14, attribution: "&copy; OpenStreetMap contributors" }).addTo(map);
  layer = L.layerGroup().addTo(map);
}

function popup(t) {
  return h("div", {}, h("b", {}, t.taluka_label || t.taluka), h("div", {}, T("map.popup", t)),
    t.top_categories.length ? h("div", { class: "hint" }, t.top_categories.map((c) => `${c.label} (${c.count})`).join("; ")) : null);
}

function render(data) {
  layer?.clearLayers();
  markers.clear();
  const all = [...data.talukas, ...data.unplaced];
  rows.replaceChildren(...(all.length ? all.map((t) => {
    const tr = h("tr", { class: "row", tabindex: 0, onclick: () => focusOn(t), onkeydown: (e) => { if (e.key === "Enter") focusOn(t); } },
      h("td", {}, h("b", {}, t.taluka_label || t.taluka), t.lat ? null : h("div", { class: "sub" }, T("map.not_on_map"))),
      h("td", {}, t.open), h("td", {}, t.urgent), h("td", {}, t.overdue), h("td", {}, h("b", {}, t.heat)),
      h("td", {}, t.top_categories.map((c) => `${c.label} (${c.count})`).join("; ") || "-"));
    return tr;
  }) : [h("tr", {}, h("td", { colspan: 6, class: "empty" }, T("map.empty")))]));
  if (map) {
    for (const t of data.talukas) {
      const m = L.circleMarker([t.lat, t.lng], { radius: 9 + Math.sqrt(t.open) * 4, color: "#14240F", weight: 2, fillColor: colour(t.heat), fillOpacity: 0.85 });
      m.bindPopup(popup(t));
      m.bindTooltip(T("map.tip", { name: t.taluka_label || t.taluka, open: t.open }));
      m.addTo(layer);
      markers.set(t.taluka, m);
    }
  }
  $("#note").textContent = data.not_shown_confidential ? T("map.hidden", { n: data.not_shown_confidential }) : "";
}

function focusOn(t) {
  const m = markers.get(t.taluka);
  if (m && map) { map.setView(m.getLatLng(), Math.max(map.getZoom(), 9)); m.openPopup(); }
}

async function load() {
  const cat = catSelect.value;
  try { render(await api(`hotspots/${cat ? `?category=${encodeURIComponent(cat)}` : ""}`)); }
  catch (e) { if (!asLoginRedirect(e)) rows.replaceChildren(h("tr", {}, h("td", { colspan: 6, class: "empty" }, e.message))); }
}

(async () => {
  try {
    const [first, cats] = await Promise.all([api("hotspots/"), api("categories/")]);
    if (L) initMap(first.centre);
    else $("#map").replaceWith(h("p", { class: "hint" }, T("map.failed")));
    const groups = new Map();
    cats.forEach((c) => { if (!groups.has(c.category)) groups.set(c.category, c.category_id); });
    [...groups.entries()].sort((a, b) => a[0].localeCompare(b[0])).forEach(([name, id]) => catSelect.append(h("option", { value: id }, name)));
    render(first);
  } catch (e) { if (!asLoginRedirect(e)) rows.replaceChildren(h("tr", {}, h("td", { colspan: 6, class: "empty" }, e.message))); }
})();
catSelect.addEventListener("change", load);

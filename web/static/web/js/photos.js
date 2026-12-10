/* Photo gallery and uploader, shared by the citizen complaint page and the officer case page.
   The uploader asks the browser for the device location when a photo is sent (the browser shows its own permission prompt);
   saying no never blocks the upload. */
import { h, icon, upload, shrinkImage, toast, fmtDate, T, getPosition } from "./core.js";

const MAX_BYTES = 4 * 1024 * 1024;

function checkBlock(photo) {
  const c = photo.check;
  if (!c) return null;
  const detail = [c.method, c.model, c.distance != null ? T("photo.hash_distance", { n: c.distance }) : null, c.note].filter(Boolean).join(" · ");
  return h("div", { class: "photo__check" },
    h("b", {}, icon("info"), " ", T("photo.ai_check")),
    h("div", {}, c.summary),
    detail ? h("div", { class: "hint" }, detail) : null,
    h("div", { class: "hint" }, T("photo.ai_note")));
}

/* extra(photo) may return a node shown under the picture (the officer page puts the "where did this photo come from" panel there). */
export function gallery(photos, { staff = false, extra = null } = {}) {
  if (!photos.length) return h("p", { class: "hint" }, T("photo.none"));
  return h("div", { class: "gallery" }, photos.map((p) => {
    const label = p.kind === "AFTER" ? T("photo.after") : T("photo.before");
    const by = p.by === "citizen" ? (staff ? T("photo.by_citizen") : T("photo.by_you")) : T("photo.by_officer");
    return h("figure", { class: `photo photo--${p.kind.toLowerCase()}` },
      h("a", { href: p.url, target: "_blank", rel: "noopener" },
        h("img", { src: p.url, alt: `${label}${p.caption ? `: ${p.caption}` : ""}`, loading: "lazy", width: p.width || null, height: p.height || null })),
      h("figcaption", {}, h("b", {}, label), " ", h("span", { class: "hint" }, `${by} · ${fmtDate(p.created_at, false)}`),
        p.caption ? h("div", {}, p.caption) : null),
      staff && p.kind === "AFTER" ? checkBlock(p) : null,
      extra ? extra(p) : null);
  }));
}

/* kinds: [[value, label], ...] (omit for a single fixed kind). path: API path that takes multipart `image`. */
export function uploader({ path, kinds = null, onDone }) {
  const id = `up-${Math.random().toString(36).slice(2, 7)}`;
  const file = h("input", { type: "file", id, accept: "image/jpeg,image/png,image/webp" });
  const caption = h("input", { class: "input", maxlength: 140, id: `${id}-c`, placeholder: T("photo.caption") });
  const kind = kinds ? h("select", { id: `${id}-k`, "aria-label": T("photo.kind") }, kinds.map(([v, l]) => h("option", { value: v }, l))) : null;
  const btn = h("button", { class: "btn btn--small", type: "submit" }, icon("camera"), T("photo.upload"));
  const form = h("form", { class: "uploader" },
    h("div", { class: "field" }, h("label", { for: id }, T("photo.add")), file, h("span", { class: "hint" }, T("photo.help"))),
    kind ? h("div", { class: "field" }, h("label", { for: `${id}-k` }, T("photo.kind")), kind) : null,
    h("div", { class: "field" }, h("label", { for: `${id}-c` }, T("photo.caption")), caption),
    h("p", { class: "hint" }, icon("map-pin"), " ", T("photo.loc_note")),
    btn);
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const f = file.files[0];
    if (!f) { toast(T("photo.choose"), "error"); file.focus(); return; }
    btn.disabled = true;
    btn.lastChild.textContent = T("photo.uploading");
    try {
      const small = await shrinkImage(f);
      if (small.size > MAX_BYTES) throw new Error(T("photo.too_big"));
      const fd = new FormData();
      fd.append("image", small, small.name || "photo.jpg");
      fd.append("caption", caption.value);
      if (kind) fd.append("kind", kind.value);
      const pos = await getPosition({ timeout: 8000 });
      if (pos.ok) { fd.append("lat", String(pos.lat)); fd.append("lng", String(pos.lng)); fd.append("accuracy", String(Math.round(pos.accuracy || 0))); }
      const data = await upload(path, fd);
      toast(T("photo.added"));
      onDone(data);
    } catch (e) { toast(e.message, "error"); }
    finally { btn.disabled = false; btn.lastChild.textContent = T("photo.upload"); }
  });
  return form;
}

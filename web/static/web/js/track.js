/* One complaint, as its owner sees it: where it stands, who has it, what happened, and what they can do next.
   Nothing here shows how the AI scored or routed the case; that is for officers. */
import { $, h, icon, api, toast, T, fmtDate, stamp, actorText } from "./core.js";
import { gallery, uploader } from "./photos.js";

const app = $("#app");
const ref = app.dataset.ref;
let data = null;

function render() {
  if (!data) return;
  const t = data;
  const parts = [
    h("div", { class: "token" },
      h("div", {}, h("div", { class: "token__label" }, T("track.label")), h("h1", { class: "token__no" }, t.reference_no)),
      stamp(t.status, t.status_label)),
    h("div", { class: "panel" },
      h("dl", { class: "kv" },
        h("dt", {}, T("track.category")), h("dd", {}, t.category || "-"),
        h("dt", {}, T("track.department")), h("dd", {}, t.department || "-"),
        h("dt", {}, T("track.due")), h("dd", {}, t.due_text || "-"))),
  ];
  if (t.late && t.status !== "CLOSED") parts.push(h("div", { class: "panel panel--chilli" }, icon("trending-up"), " ", T("track.late")));
  if (t.person_reviewing) {
    parts.push(h("div", { class: "panel panel--grape" }, icon("users"), " ", T("track.person"),
      t.sensitive ? h("p", { style: "margin:.5rem 0 0" }, icon("eye-off"), " ", T("track.sensitive")) : null));
  }
  const replies = t.timeline.filter((e) => e.kind === "officer_reply");
  if (replies.length) parts.push(replyPanel(replies[replies.length - 1]));
  const photos = photoPanel();
  if (photos) parts.push(photos);
  if (t.can_confirm) parts.push(confirmPanel());
  if (t.status === "CLOSED") parts.push(h("div", { class: "panel panel--leaf" }, icon("circle-check"), " ", T("track.closed")));
  const feedback = feedbackPanel();
  if (feedback) parts.push(feedback);
  parts.push(h("div", { class: "panel" }, h("h2", {}, T("track.history")),
    h("ul", { class: "timeline" }, t.timeline.map((e) => h("li", { dataset: { actor: e.actor || "" } },
      h("time", {}, fmtDate(e.time)), e.actor ? [h("span", { class: "actor" }, actorText(e.actor)), " "] : null, e.message)))));
  app.replaceChildren(...parts);
}

function replyPanel(last) {
  return h("div", { class: "panel panel--grape" }, h("h2", {}, icon("message-square"), " ", T("track.reply")),
    h("p", { style: "margin:0 0 .3rem" }, last.message), h("div", { class: "hint" }, fmtDate(last.time)));
}

function photoPanel() {
  const confidential = data.sensitive && !data.can_add_photo && data.status !== "CLOSED";
  if (!data.photos.length && !data.can_add_photo && !confidential) return null;
  const kids = [h("h2", {}, icon("camera"), " ", T("track.photos"))];
  if (data.photos.length) kids.push(gallery(data.photos));
  else if (!confidential) kids.push(h("p", { class: "hint" }, T("photo.none")));
  if (data.can_add_photo) kids.push(uploader({ path: `track/${ref}/photos/`, onDone: (d) => { data = d; render(); } }));
  else if (confidential) kids.push(h("p", { class: "hint" }, T("track.photo_blocked")));
  return h("div", { class: "panel" }, ...kids);
}

function feedbackPanel() {
  if (data.feedback) {
    return h("div", { class: "panel" }, h("p", { style: "margin:0" }, T("track.fb.shown", { n: data.feedback.rating }),
      data.feedback.comment ? ` “${data.feedback.comment}”` : ""));
  }
  if (!data.can_give_feedback) return null;
  const seg = h("div", { class: "seg", role: "radiogroup", "aria-label": T("track.fb.title") },
    [1, 2, 3, 4, 5].flatMap((n) => [h("input", { type: "radio", name: "rating", id: `rate-${n}`, value: String(n) }), h("label", { for: `rate-${n}` }, String(n))]));
  const comment = h("textarea", { id: "fb-comment", maxlength: 300, rows: 2 });
  const send = async () => {
    const picked = seg.querySelector("input:checked");
    if (!picked) { toast(T("track.fb.pick"), "error"); return; }
    try {
      data = await api(`track/${ref}/feedback/`, { method: "POST", body: { rating: Number(picked.value), comment: comment.value } });
      toast(T("track.fb.thanks"));
      render();
    } catch (e) { toast(e.message, "error"); }
  };
  return h("div", { class: "panel" }, h("h2", {}, T("track.fb.title")), h("p", { class: "hint" }, T("track.fb.help")), seg,
    h("div", { class: "field", style: "margin-top:.8rem" }, h("label", { for: "fb-comment" }, T("track.fb.comment")), comment),
    h("button", { class: "btn btn--small", type: "button", onclick: send }, icon("send"), T("track.fb.send")));
}

function confirmPanel() {
  const reason = h("textarea", { id: "why", maxlength: 500, rows: 3 });
  const form = h("div", { hidden: true, style: "margin-top:1rem" },
    h("div", { class: "field" }, h("label", { for: "why" }, T("track.confirm.why")), reason),
    h("button", { class: "btn", type: "button", onclick: () => dispute(reason.value) }, icon("send"), T("track.confirm.send")));
  return h("div", { class: "panel panel--gold" },
    h("h2", {}, T("track.confirm.title")), h("p", {}, T("track.confirm.text")),
    h("div", { class: "slip__actions" },
      h("button", { class: "btn btn--leaf", type: "button", onclick: confirm }, icon("check"), T("track.confirm.yes")),
      h("button", { class: "btn btn--danger", type: "button", onclick: () => { form.hidden = false; reason.focus(); } }, icon("rotate-ccw"), T("track.confirm.no"))),
    form);
}

async function confirm() {
  try { data = await api(`track/${ref}/confirm/`, { method: "POST", body: {} }); toast(T("track.confirmed")); render(); }
  catch (e) { toast(e.message, "error"); }
}
async function dispute(reason) {
  try { data = await api(`track/${ref}/dispute/`, { method: "POST", body: { reason } }); toast(T("track.disputed")); render(); }
  catch (e) { toast(e.message, "error"); }
}

(async () => {
  try { data = await api(`track/${ref}/`); render(); }
  catch (e) {
    if (e.status === 401) { location.href = `/accounts/login/?next=${encodeURIComponent(location.pathname)}`; return; }
    app.replaceChildren(h("div", { class: "panel panel--chilli" }, e.status === 404 ? T("track.not_found") : e.message));
  }
})();

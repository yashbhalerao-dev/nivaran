# v4 front-end contract (what the pages may rely on)

Everything the browser scripts show comes from `T("key")` (core.js, backed by `/i18n/<lang>.json`); templates use `{% load nv %}{% t "key" %}`.
The server decides the language; switching reloads the page. Catalogue files: `core/i18n/strings/*.py`, each `S = {key: (en, hi, mr)}`;
`{name}` placeholders must match in all three languages. Never leave English text hard-coded in a template or script (brand names, numbers and
data excepted). Missing keys print the key itself and a console warning, so leaks are easy to spot.

## core.js exports
`h, icon, api, upload, shrinkImage, toast, lang, T, hasT, locale, fmtDate, getPosition, statusText, actorText, levelText, stamp, pill, pct, meter,
flagsFor, riskBadge, asLoginRedirect, flash`. `getPosition()` asks the browser for the device location (call it from a click) and resolves to
`{ok:true, lat, lng, accuracy}` or `{ok:false, reason:"denied"|"unavailable"|"timeout"|"unsupported"}`.
`api(path, {method, body})` prefixes `/api/`, sends the CSRF token and throws an Error with `.status` and `.data` (the JSON body, usually `{error}`).

## Citizen API (all text already in the reader's language)
* `GET me/` -> `{authenticated, name, role, language, phone_verified, email_verified, can_file}`
* `POST chat/session/ {language}` -> `{session_id, messages, state, draft}`; 401 `{error}` signed out, 403 `{error}` unverified/staff
* `POST chat/message/ {session_id, text}` -> `{messages: [...], draft | null, state, tracking | null}`; draft = `{language, category_id, category_label, department, sla_days, description, taluka, locality, urgency, people_affected, missing_details, summary, sensitive_hint}`. NO confidence.
* `POST chat/confirm/ {session_id, edits: {category_id, taluka, locality, urgency, description}, consent: bool, location?: {lat, lng, accuracy}}` -> `{state:"submitted", messages, tracking}`
* `GET categories/` -> `[{category_id, category, subcategory, label, department_id, department, sla_days, sensitive}]` (localized)
* `GET talukas/` -> `{talukas: [names], labels: {name: localized}, localities, positions: {name: [lat, lng]}}`
* `GET me/grievances/` -> `{results: [{reference_no, summary, status, status_label, department, created_at, due_at, late, person_reviewing, can_confirm}], counts: {open, waiting_for_you, closed}, profile: {name, phone (masked), email (masked), phone_verified, email_verified}}`
* `GET track/<ref>/` -> `{reference_no, status, status_label, summary, department, category, due_at, due_text, late, person_reviewing, sensitive, can_confirm, can_add_photo, photos: [...], can_give_feedback, feedback, timeline: [{time, kind, message, to_status}]}`; 404 for a complaint that is not yours
* `POST track/<ref>/confirm/`, `POST track/<ref>/dispute/ {reason}`, `POST track/<ref>/photos/` (multipart `image`, `caption`, `lat`, `lng`, `accuracy`), `POST track/<ref>/feedback/ {rating, comment}` -> the tracking object (photos: 201)
* `GET me/export/`, `POST me/delete/ {password}`
Photos (citizen view): `{token, url, kind, caption, uploaded_at, ...}`; no AI check, no provenance.

## Officer API (staff session; department-scoped, supervisors see all)
* `GET me/` as above (+ `department`), `GET stats/` -> `{..., needs_review, unassigned, mine, at_risk, overdue, open, human_review, ...}`
* `GET grievances/?review=1|open=1|mine=1|at_risk=1|overdue=1|status=CLOSED|sensitive=1|priority=|q=|department=|sort=|page=` -> paginated rows (`results`, `next`, `count`): row = `{reference_no, summary, category, taluka, taluka_label, department, assignee, status, priority, priority_score, confidence, requires_human_review, review_pending, reviewed, sensitive, identity_hiding, auto_resolved, sla_state, risk, due_at, ...}`
* `GET grievances/<ref>/` -> row fields + `description, original_text, contact: {protected} | {name (masked), phone (masked), email (masked), consent, phone_verified, account, can_reveal}, location: {lat, lng, accuracy_m, nearest_taluka(_label), claimed_taluka, matches_claim} | null, timeline, photos (with provenance), audit, work_orders, notifications, similar cases, priority breakdown`
* `POST grievances/<ref>/take/`, `status/ {status, note}`, `assign/ {department_id}`, `reply/ {message}`, `notes/ {body}`, `photos/` (multipart, `kind`, `image`, `lat`, `lng`, `accuracy`)
* `POST grievances/<ref>/review/ {decision: ACCEPT|REASSIGN, department_id?, note}` -> case detail
* `POST grievances/<ref>/contact/ {reason}` -> `{name, phone, email}` (logged; 403 for confidential cases / no consent)
* Staff photo: `provenance: {level: ok|info|warn|alert, signals: [{code, level, params}], device, camera, taken_at, note}`, `uploaded_by_verified`
* Supervisor-only: `traces/`, `traces/<id>/`

Read `api/serializers.py`, `api/views.py`, `api/views_v3.py` for exact fields when in doubt.

## Look and feel (Moss)
The whole look lives in `web/static/web/app.css` (tokens at the top) and the font files in `web/static/web/fonts/`; templates and scripts only use class names and ids. To re-theme, change the tokens and the rules, not the markup. Names such as `--grape` and `.btn--gold` are kept for compatibility and hold the moss green and the rose here. Keep text at 4.5:1 or better, form borders at 3:1 against the page, and run `scripts/a11y.py` after any change.
Officer pages get `body.is-staff` (left rail on wide screens); citizen pages get `body.is-citizen`.

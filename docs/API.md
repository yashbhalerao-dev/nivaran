# API reference

JSON over HTTPS under `/api/`. A test (`tests/test_docs.py`) fails if a route exists that is not listed here, so this page cannot quietly go out of date.

**Who can call what**

| Label | Meaning |
| --- | --- |
| public | No sign-in needed (reference data, the contact form, the open figures). |
| citizen | A signed-in citizen (session cookie from `/accounts/login/`; writes need the CSRF header `X-CSRFToken`). Filing a complaint, using the assistant and adding a photo also need the mobile number to be confirmed with a one-time code. A complaint belongs to the citizen who filed it: anyone else, and staff, get `404` on the citizen routes. |
| signed in | Any signed-in account. |
| officer | A signed-in officer (own department only), supervisor (all departments) or administrator, from the separate sign-in at `/officer/login/`. For scripts, the optional service key header `X-Officer-Key` gives the same access when `NIVARAN_OFFICER_KEY` is set. |
| supervisor | A signed-in supervisor or administrator (or the service key). Officers get `403`. |
| cron | `Authorization: Bearer $CRON_SECRET`. With no secret set the endpoint refuses every call. |

Errors are `{"error": "plain-language message"}` with a suitable status: 400 bad input, 401 not signed in, 403 not allowed, 404 unknown, 409 not possible in the current state, 413 too large, 415 unsupported type, 429 too many requests, 501/502 optional service not set up or failed.

Throttling (per visitor, configurable): general reads `120/min`, photo upload `30/hour`, server-side speech `30/hour`, export and delete my data `10/hour`, sign-in attempts are limited per account and per address.

Language: every route that returns text for a person follows `?lang=en|hi|mr` or the `nv_lang` cookie (then the account language, then English). Error bodies are `{"error": "..."}` in that language. Citizens never receive the AI's confidence, priority score, policy rule, similar cases or notification log; those fields exist only on the officer routes.

## Reference data and health

| Route | Who | Purpose |
| --- | --- | --- |
| `GET /api/health/` | public | Status, active model provider, whether trace export is on, row counts. Use it as the uptime check. |
| `GET /api/categories/` | public | The Grievance Category Master in the reader's language: name, department, deadline, sensitive. Officers also get identity-hiding, auto-resolution allowed, default priority and the policy note. |
| `GET /api/departments/` | public | Department directory (id, name, scope of service, mock webhook id). |
| `GET /api/talukas/` | public | Taluka list used by the intake form. |
| `GET /api/history/` | public | Vector search over the historical cases: `?q=text&k=5` (k up to 20). Without `q` it lists the history; `?category=<id>` narrows the list. |

## Filing a complaint

| Route | Who | Purpose |
| --- | --- | --- |
| `POST /api/chat/session/` | citizen (confirmed mobile) | `{language?}` (`en`, `hi`, `mr`): start a conversation; returns the opening messages and a session id. `401` when signed out, `403` for staff or an unconfirmed mobile number. |
| `POST /api/chat/message/` | citizen (confirmed mobile) | `{session_id, text, language?}` (text up to 3000 characters): returns the assistant's reply and, once there is enough, a draft slip for the citizen to check (category, department, deadline, place; no AI scores). |
| `POST /api/chat/confirm/` | citizen (confirmed mobile) | `{session_id, edits?, consent?, location?}`: the citizen confirmed the draft (corrections in `edits`: `category_id`, `taluka`, `locality`, `urgency`, `description`). The name, mobile number and e-mail come from the verified account, never from the form. `location` is `{lat, lng, accuracy?}` from the browser, sent only if the citizen allowed it; it sets the nearest taluka when none was given. The complaint is filed and the agent pipeline runs. |
| `POST /api/chat/transcribe/` | citizen (confirmed mobile) | Multipart `audio` (webm, ogg, mp4, mpeg, wav, aac, up to 2 MB) and optional `language` (`en`, `hi`, `mr`). Returns `{text}`. For browsers without built-in speech recognition. `501` when no model key is configured. |
| `POST /api/grievances/submit/` | citizen or service key | `{text}` returns a draft only. Add `"confirmed": true` (and optionally any field of the draft to correct, and `location`) to file it. With the service key, `contact` `{name, email, phone, consent}` may be given. |

Visitors cannot file: with `NIVARAN_ALLOW_ANONYMOUS` off (the default) these routes answer `401`. The switch exists only for scripts and the automated tests.

## Following one complaint (the citizen who filed it)

| Route | Who | Purpose |
| --- | --- | --- |
| `GET /api/track/<ref>/` | citizen (owner) | Status, department, deadline, timeline (department messages included, no staff names, no internal notes), the citizen's photos and the officer's "after" photos without any AI opinion, feedback. Someone else's reference looks exactly like an unknown one (`404`). |
| `POST /api/track/<ref>/confirm/` | citizen (owner) | The citizen confirms the problem is fixed; the complaint is closed. |
| `POST /api/track/<ref>/dispute/` | citizen (owner) | `{reason?}`: the problem is not fixed; the complaint is reopened for a person. |
| `POST /api/track/<ref>/photos/` | citizen (owner, confirmed mobile) | Multipart `image` (up to 4 MB), optional `caption`, and optional `lat`, `lng`, `accuracy` (the device position, if allowed). Refused on confidential complaints (403) and on closed ones (409). At most 4 per stage; duplicates, blank, tiny or oversized-pixel images are refused. Location data inside the file is removed and the picture is re-encoded; the origin signals (see `provenance` below) are kept for officers. |
| `POST /api/track/<ref>/feedback/` | citizen (owner) | `{rating: 1-5, comment?}`, once, only after the complaint is closed. |

## Working complaints (staff)

| Route | Who | Purpose |
| --- | --- | --- |
| `GET /api/grievances/` | officer | The queue (own department only for officers). Filters: `status`, `priority`, `department`, `sensitive=1`, `review=1` (needs a person), `mine=1`, `unassigned=1`, `at_risk=1` (likely to miss the deadline), `overdue=1`, `q` (reference or text), `sort` (`priority`, `oldest`, `risk`), `page`, `page_size` (up to 100). |
| `GET /api/grievances/<ref>/` | officer | Full detail with the explanation: policy rule and reasons, similar past cases, priority breakdown, deadline prediction, incident members, audit trail, work orders, notes, masked contact, photos with the technical photo check and the origin signals (`provenance`: level, signals, uploader verified or not, device position distance, camera data; signals for a person to weigh, never proof of fakeness). |
| `POST /api/grievances/<ref>/take/` | officer | Take the case yourself. |
| `POST /api/grievances/<ref>/review/` | officer | `{decision: "ACCEPT" or "REASSIGN", department_id? (for REASSIGN), note?}`: the human-review step for a case the AI was not sure about, or one that touches a sensitive matter. Records who looked at it and when, tells the citizen "a person reviewed it" (without a name), and moves a case waiting for review to `ROUTED`. `409` on a closed case. |
| `POST /api/grievances/<ref>/contact/` | officer | `{reason}` (at least 5 characters): show this case's real name, mobile number and e-mail once. Officers normally see them masked. Refused (403) for confidential complaints and where the citizen did not agree to be contacted; every reveal is written to the audit log with the officer and the reason; limited to `NIVARAN_THROTTLE_REVEAL` (default `60/hour`). |
| `POST /api/grievances/<ref>/assign/` | officer | `{department_id, assignee?, note?}`: move the case to a department. |
| `POST /api/grievances/<ref>/status/` | officer | `{status, note?}`. There is no "rejected" status; sensitive cases cannot be set to a state that implies the AI resolved them. |
| `POST /api/grievances/<ref>/photos/` | officer | Multipart `image`, `kind` (`BEFORE` or `AFTER`, default `AFTER`) and optional `caption`. The comparison is advice for the officer only; it never closes a complaint. |
| `POST /api/grievances/<ref>/notes/` | officer | `{body}`: an internal note. Never shown to the citizen, never sent in a notification, never exported. |
| `POST /api/grievances/<ref>/reply/` | officer | `{message}`: a message to the citizen, shown on the tracking page and signed by the department, not by a person. |

## Overview, maps and exports (staff)

| Route | Who | Purpose |
| --- | --- | --- |
| `GET /api/stats/` | officer | Metrics for the desk: totals, open, waiting for a person, auto-handled, sensitive, overdue, likely to miss the deadline, grouped duplicates, average confidence, satisfaction, and counts by status, priority and department. |
| `GET /api/audit-logs/` | officer | The append-only audit log. `?target=<ref>` shows one case's log (any officer who may see the case); without a target only supervisors and administrators get the whole log. `?actor=AI_SYSTEM` filters by actor. |
| `GET /api/sla/insights/` | officer | Open cases per department by deadline state, slowest complaint types, workload. |
| `POST /api/sla/run/` | supervisor | Run the deadline check now (warn, escalate). Closes and rejects nothing. Officers get 403. |
| `GET /api/hotspots/` | officer | Open complaints per taluka with weighted heat. Confidential complaints are counted separately and never placed on the map. `?category=<id>` narrows it. |
| `GET /api/export/grievances.csv` | officer | A spreadsheet of complaints visible to the caller. No complaint text, no contact details, no locations of confidential complaints; cells that start with `= + - @` are neutralised. Every export is audited. |

## Public transparency

| Route | Who | Purpose |
| --- | --- | --- |
| `GET /api/public/stats/` | public | Names follow the reader's language. Filed, closed, closed on time, median days, by department and category (groups under five are hidden), satisfaction (only with at least five ratings). Cached for `NIVARAN_PUBLIC_STATS_TTL` seconds. |

## AI activity (supervisors)

| Route | Who | Purpose |
| --- | --- | --- |
| `GET /api/traces/` | supervisor | Recent agent runs with per-step timings (`?name=` filters by run type). References are masked and sensitive text is withheld. Not shown to citizens or ordinary officers. |
| `GET /api/traces/<trace_id>/` | supervisor | One run in detail. |

## Accounts and privacy

| Route | Who | Purpose |
| --- | --- | --- |
| `GET /api/me/` | signed in | Who am I (name, role, department, language, whether the mobile number and e-mail are confirmed, whether I may file). Returns `{"authenticated": false}` when signed out. |
| `GET /api/me/grievances/` | citizen | My complaints with status, deadline, whether a person is reviewing and whether something is waiting for me; my own contact details, masked. |
| `GET /api/me/export/` | signed in | Download everything stored about me as JSON. Audited. |
| `POST /api/me/delete/` | signed in | `{password}`: erase my account. My complaints stay as anonymous records; contact details and my photos are deleted. Staff accounts are refused (an administrator removes them so the audit trail stays complete). |
| `POST /api/contact/` | public | Contact form `{name, email, subject?, message}` (message at least 10 characters); the hidden `website` field is a spam trap. |

## Scheduled jobs

| Route | Who | Purpose |
| --- | --- | --- |
| `GET /api/cron/sla/` | cron | The daily deadline sweep. It also deletes phone and email from complaints closed longer than `NIVARAN_CONTACT_RETENTION_DAYS` ago (default 90). `POST` works the same. |

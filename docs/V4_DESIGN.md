# Nivaran v4: two experiences, one system

v4 keeps the v3 pipeline (intake → memory → policy → priority → decision → action) and the look of the interface. It changes
who can do what, what each person sees, and how the interface speaks.

## 1. Two separate experiences

| | Citizen | Officer / supervisor |
|---|---|---|
| Sign-in | `/accounts/login/` (email or mobile + password) | `/officer/login/` (staff accounts only) |
| Account | Self sign-up: name, mobile, email, password, consent | Created by an administrator (`create_demo_users`, Django admin) |
| Pages | Report a problem, My complaints, one complaint, Help | Dashboard, case, hotspot map, deadlines, AI activity (supervisors) |
| Header | white | lilac, with name and department |
| Filing complaints | yes, after the mobile number is confirmed | no (403) |
| Officer endpoints | 403 | yes, only for their department (supervisors: all) |

Access is enforced on the server (`accounts/access.py` for pages, `api/permissions.py` for the API). Hiding a link is never the protection.

## 2. Accounts and verification
* Sign-up collects name, mobile, email, password and consent. The mobile number must be confirmed with a six-digit one-time code before
  the citizen can file a complaint or add a photo. The email code is optional.
* Codes are really sent when an SMS provider (Twilio) or SMTP server is configured. Otherwise, and only in demo mode, the code is shown
  on the page and labelled "Demo mode: no real message was sent". Without either, no code is issued.
* One account per mobile number. Sign-in accepts the email or the mobile number. Sign-in attempts are throttled.
* Name, mobile and email stay private. Officers see them hidden (`R**** S*****`, `+91 98******10`). An officer may reveal them for one
  case with a written reason; every reveal is in the audit log. Never possible for confidential cases.

## 3. Tracing uploads
Every photo is tied to a confirmed account and gets a staff-only provenance record: device position (if the person allowed it), camera
details, capture time, EXIF position, AI-tool markers in the metadata, and reuse of the same or a similar picture on other complaints.
These are **signals for the officer, not proof**: metadata can be removed and positions can be faked. The stored photo has no metadata.

## 4. What each side sees (data abstraction)
* Citizen: what the problem is, where it stands, who has it, the expected date, the story so far, the photos, and what they can do.
  Not shown: AI confidence, priority score, policy rule, similar cases, model names, notification log, work orders.
* Officer: all of the above plus the decision dossier (confidence, rule, similar cases, priority breakdown), photo signals, masked contact,
  device location, audit log, work orders. Supervisors also see AI activity (agent traces), which are no longer public.

## 5. Languages
English, Hindi and Marathi everywhere: navigation, every page, forms, messages, errors, status lines, category / department / taluka names.
The server decides the language (cookie `nv_lang`, then the account) and writes it on `<html lang>`; templates use `{% t "key" %}`, scripts
use `T("key")` backed by `/i18n/<lang>.json`. The catalogue is `core/i18n/strings/*.py`; `tests/test_i18n.py` checks that no key is missing a
language and that placeholders match. AI reasoning, audit entries and traces are kept in English as the technical record.

## 6. Location
The browser's own permission prompt is shown when the citizen presses "Use my location" while filing, and when they add a photo.
Allowed: the position is stored with the complaint / photo (staff only) and the nearest taluka headquarters is suggested. Refused: nothing
breaks; the photo is flagged "location not shared" for the officer. The security header `Permissions-Policy: geolocation=()` that blocked
this in v3 is now `geolocation=(self)`.

## 7. Human review
The officer's inbox lists open cases held for a person that nobody has reviewed yet. The officer accepts the AI's routing or changes the
department (`POST /api/grievances/<ref>/review/`). The citizen's timeline then says "An officer checked your complaint" without a name.
The AI still cannot close or reject anything.

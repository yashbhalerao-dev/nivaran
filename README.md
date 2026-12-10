# Nivaran (निवारण)

An agentic AI system for district grievance redressal, with two separate experiences: one for citizens and one for officers.

A citizen registers (name, mobile number, e-mail), confirms the mobile number with a one-time code, and then describes a problem
in Marathi, Hindi or English (typed or spoken, with photos). Agents turn it into a structured complaint, the citizen confirms the
draft, a policy gate decides who handles it, and officers work it from their own dashboard with the reasons in front of them. Every
step is traced and written to an audit log. The AI never rejects a complaint and never closes one.

**Version 4.0 (Moss look, see the changelog).** Documentation: [API reference](docs/API.md) · [Architecture](docs/ARCHITECTURE.md) · [v4 design notes](docs/V4_DESIGN.md) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md)

## What the system guarantees

These rules are enforced in code and covered by tests (the mutation script breaks each one on purpose and checks that a test fails).

| Rule | Where it is enforced |
| --- | --- |
| The Grievance Category Master is the single source of truth (sensitive, identity_hiding, auto_resolution_allowed, SLA, department). Nothing hard-codes a category list. | `agents/policy.py` reads the row at run time |
| A sensitive case is never auto-resolved, never auto-closed. | policy gate, action layer (`set_status`) and `Grievance.save()` |
| The AI never rejects a complaint and never closes one. There is no `REJECTED` status. Only the citizen (or an officer) closes. | `grievances/models.py`, `agents/actions.py` |
| Low confidence or an undetermined category goes to a human (District Grievance Coordination Cell), never to a guess. | `agents/orchestrator.py` |
| Safety signals can only tighten handling (harassment, child safety, threats, live wires, confidential medical text). | `agents/lexicon.py` + policy |
| The citizen confirms the AI's draft before anything is filed. | `agents/chat.py`, `POST /api/grievances/submit/` |
| Every AI action is written to an append-only audit log as `{actor, model, confidence, timestamp, reasoning}` under `AI_SYSTEM`. | `grievances.AuditLog` |
| Complaints that must hide the complainant show no contact details or locality to officers, never appear on the map, in public figures or in exports, and accept no photos. | `api/serializers.py`, `api/views_v3.py`, `agents/photos.py` |
| Priority reflects severity, urgency and affected people, not the raw number of submissions. | `agents/priority.py` |
| Public traces never contain contact details or the secret part of a reference number; sensitive text is withheld. | `agents/tracing.py` |
| The citizen-facing timeline carries no officer name, email or internal note. | `api/views.py`, `agents/chat.py` |
| Officers see only their own department. The AI, a deadline sweep or an escalation never closes or rejects anything. | `api/permissions.py`, `agents/sla.py` |
| A photo comparison is advice for an officer; it never closes a complaint. | `agents/photos.py`, `agents/vision.py` |
| Citizens can download or erase their data; contact details are deleted from closed complaints after 90 days. | `agents/privacy.py` |
| Only a signed-in citizen with a confirmed mobile number can file, use the assistant or add a photo. Staff cannot file. Visitors cannot (unless a script-only switch is on). | `api/permissions.py` (`filer_error`) |
| A complaint belongs to the citizen who filed it. Anyone else gets "not found", and the photo files follow the same rule. | `api/permissions.py` (`owns`), `web/views.py` |
| A citizen cannot open any officer page, and an officer sees no citizen pages. The server decides, not the menu. | `accounts/access.py` |
| The citizen never sees the AI's confidence, priority score, policy rule, similar cases or its opinion of a photo. | `api/serializers.py`, `agents/photos.py` |
| Officers see the filer's name, mobile number and e-mail masked. Showing them is a separate act that needs a written reason, is limited per hour, is refused for confidential complaints and without consent, and is written to the audit log. | `api/views.py` (`ContactReveal`) |
| One-time codes are stored only as a salted hash, expire in 10 minutes, allow 5 guesses and 5 sends an hour. | `accounts/otp.py` |
| A photo's origin (camera data, a copy used by another account, the phone's position against the complaint's place) is shown to officers as signals to weigh, never as a verdict, and never to the citizen. | `agents/provenance.py` |
| Only supervisors see the AI activity log. | `api/views.py` (`Traces`) |

"Auto-resolution" means the AI completes the administrative step for a routine case: it records, routes, raises a work
order and sends an acknowledgement. The case then waits as `RESOLVED_PENDING` until the citizen confirms (or disputes it,
which reopens it for a human).

## What each person sees

The two sides are separate by design: different sign-in pages, different menus, different data. Each sees only what the job needs.

**Citizens** (account required; sign in at `/accounts/login/`)
- Register with name, mobile number and e-mail; confirm the mobile number (and, optionally, the e-mail) with a 6-digit code.
- Describe a problem by typing or speaking in Marathi, Hindi or English; check and edit the draft slip (category, department, place, deadline); allow or refuse the phone's location; file it.
- Add photos, follow the status and deadline from **My complaints**, read the department's replies, confirm or dispute the fix, rate the service.
- Get e-mail or WhatsApp updates if they ticked the consent box. Download or erase their data. Install the site as an app on a phone.
- Never see: officer names, internal notes, the AI's confidence or priority, policy rules, other people's complaints, or the AI activity log.

**Officers** (separate sign-in at `/officer/login/`; accounts are created by an administrator)
- A dashboard with what came in today, what is overdue, what is likely to miss its deadline and, first, what needs a person to look at it (cases the AI was not sure about, or that touch a sensitive matter). Only their own department.
- For every case: why the AI routed it that way, similar past cases, the priority breakdown, the deadline prediction, who else reported the same incident, the audit trail, work orders and photos with their origin signals.
- Review a case (accept the routing, or send it to another department), take it, add private notes, message the citizen (signed by the department), add before and after photos, set the status.
- Contact details appear masked; revealing them needs a reason and is logged.
- Never see: citizen pages, other departments' cases (supervisors do).

**Supervisors** also see every department, the insights page, the hotspot map, the CSV export, the deadline sweep and the AI activity log (`/officer/ai-activity/`).

**Everyone**: the open-figures page (how many filed, closed on time, by department) and the help pages, in English, Hindi and Marathi. The language switch in the menu changes every page, label and message; the choice is remembered in the browser and, for a signed-in citizen, on the account.

## Pipeline

```
Citizen (text / voice / photos)
   │
   ▼
Intake Agent ──► draft (category, place, urgency, language, confidence)      ← LLM, or offline rules engine
   │  citizen confirms or edits
   ▼
Vector RAG ──► top-k similar past cases (Mock Grievance History)             ← Gemini embeddings, or local hashed vectors
   ▼
Policy Agent ──► Category Master gate + safety net + confidence threshold    ← deterministic, explainable
   ▼
Duplicate detection ──► same incident? recurring problem?                    ← one incident, many references
   ▼
Priority Agent ──► score = severity + urgency + affected people (+ capped group effect)
   ▼
Decision ──► human review queue   |   AI administrative resolution (pending citizen confirmation)
   ▼
Action Agent ──► assign department and officer · work-order webhook (mock) · notify citizen
```

Every arrow is a span in a trace (`/officer/ai-activity/`, supervisors only) and, when keys are set, is exported to Langfuse. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for diagrams and the data model.

## Run it

### Locally (Python 3.11 or newer; the test suite was run on 3.11, 3.12 and 3.13)

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # optional; everything works with no keys
python manage.py migrate
python manage.py load_seed_data                        # 30 categories, departments, 800 historical cases + embeddings
python manage.py runserver
```

Open <http://localhost:8000/>. A `Makefile` wraps these steps (`make setup run`, `make check`).

### With Docker

```bash
cp .env.example .env        # set DJANGO_SECRET_KEY to any long random string
                            # to use another address than localhost, add it to DJANGO_ALLOWED_HOSTS (keep 127.0.0.1 for the health check)
docker compose up --build   # the app and PostgreSQL; migrates and loads the reference data on first start
```

The environment where this was built has no Docker daemon, so `docker build` and `docker compose up` themselves were not run.
What they run was: the entrypoint script (migrate, load the reference data only into an empty database, then start), gunicorn
with the compose file's production settings, and the browser flows against it. The first `docker compose up` on your machine is
the first test of the image itself.

### Demo accounts and demonstration data

To seed the homepage's one-click demo experience, run:

```bash
python manage.py seed_demo_data
```

This idempotently adds 15 synthetic citizens, 3 department officers, 2 supervisors and 40 synthetic grievances with linked
categories, departments, assignees and status events. It does not delete existing records. New demo accounts have unusable
passwords; the one-click flow starts Django sessions for fixed demo identities without exposing credentials. Demo sessions are
read-only for citizens and are scoped to demo-seed grievances for staff.

Set `NIVARAN_DEMO_LOGIN_ENABLED=true` in Vercel's Project Settings → Environment Variables to show the four homepage role cards.
It is disabled by default; only enable it when the database contains the synthetic demo records.

For a demonstration (never on a real system), create one account per role and a small set of clearly synthetic
complaints that show every behaviour:

```bash
python manage.py create_demo_users --password 'choose-a-password'
python manage.py create_demo_cases       # add --again to create them a second time
```

| Account | Role | Sees |
| --- | --- | --- |
| `citizen@nivaran.demo` (English), `citizen.mr@nivaran.demo` (Marathi) | citizen, mobile already confirmed | their own complaints under **My complaints** |
| `officer.works@nivaran.demo` | officer, Public Works | that department's cases only |
| `officer.power@nivaran.demo` | officer, Electricity | that department's cases only |
| `officer.water@nivaran.demo`, `officer.women@nivaran.demo` | officer, Water Supply / Women and Child | that department's cases only |
| `supervisor@nivaran.demo` | district supervisor | every department, insights, map, export, the AI activity log, the deadline sweep |

Citizens sign in at `/accounts/login/`, staff at `/officer/login/`; each door tells the wrong person where to go. All demo accounts use the password given to the command.

The demonstration data contains: a routine case the AI handles end to end, a sensitive case kept for a person, a safety
hazard sent for urgent review, three reports of one pothole grouped into one incident, a recurring problem escalated to
the coordination cell, a case whose deadline is at risk (alert sent), and one past its deadline (escalated).

Citizens can also sign up at `/accounts/signup/` (they always get the citizen role; the role cannot be chosen). Staff accounts are
created by an administrator (the command above, or `/admin/`).

**One-time codes.** With no SMS provider and no mail server configured, the code is shown on the verification page under the label
"Demo mode: no real message was sent", so the flow can be tried and recorded. Nothing is sent and nothing is claimed to be sent. With
Twilio SMS (`TWILIO_SMS_FROM`) or SMTP configured, the code goes out by that route and is not shown. A Twilio trial account only texts
numbers you have verified in Twilio, and the SMS route has not been run against the live service (see below).

## Configuration

Everything is optional locally. `.env.example` lists every variable, and a test fails if one is missing from it.

| Variable | Effect |
| --- | --- |
| `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS` | Required for production: a long random secret, `DJANGO_DEBUG=false`, and your domain. Debug defaults to off on Vercel. |
| `DATABASE_URL` | Neon or any PostgreSQL (use the pooled string for serverless). Empty means SQLite. |
| `GEMINI_API_KEY` | Intake, embeddings, photo comparison and server-side speech use Gemini (`gemini-2.5-flash`, `gemini-embedding-001`). Run `python manage.py embed_history` once after adding it. |
| `OPENAI_BASE_URL`, `OPENAI_API_KEY`, `OPENAI_MODEL` | Any OpenAI-compatible provider (Groq, OpenRouter, ...) with `LLM_PROVIDER=openai_compatible`. |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` | Export traces to Langfuse Cloud as public traces (`LANGFUSE_PUBLIC_TRACES=true`). The project is found automatically; `LANGFUSE_PROJECT_ID` is optional. |
| `CLOUDINARY_URL` (or the three `CLOUDINARY_*` parts) | Photos are stored on Cloudinary. Without it they are kept in the database. |
| `EMAIL_HOST`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | Send e-mail notifications and e-mail codes. Without a host, notifications are recorded as simulated. |
| `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_WHATSAPP_FROM` | Send WhatsApp notifications. Without them they are recorded as "simulated". |
| `NIVARAN_OTP_MODE` | `auto` (default) sends the code when SMS or mail is configured and shows it, labelled as a demo code, when not; `demo` always shows it. |
| `TWILIO_SMS_FROM` | A Twilio number or messaging service for one-time codes by SMS (uses the same account SID and token as WhatsApp). |
| `NIVARAN_ALLOW_ANONYMOUS` | `false` by default: only confirmed citizens file. `true` lets visitors file; meant for scripts and automated tests only, since it removes the traceability the accounts give. |
| `NIVARAN_THROTTLE_REVEAL` | How many contact reveals an officer may make per hour (default `60/hour`). |
| `NIVARAN_CONFIDENCE_THRESHOLD` | Below this the Policy Agent sends the case to a human (default 0.70). |
| `NIVARAN_WEBHOOK_URL` | Work orders are POSTed here (n8n, webhook.site). Empty means they are recorded locally as `MOCK_DISPATCHED`. |
| `NIVARAN_PUBLIC_TRACE_TEXT=0` | Remove complaint text from every public trace. |
| `NIVARAN_CONTACT_RETENTION_DAYS` | Days contact details are kept after a complaint closes (default 90). |
| `NIVARAN_HTTPS` | Production cookies are HTTPS-only. `false` is only for trying the container on `http://localhost` (the compose file sets it); remove it on a real domain. |
| `NIVARAN_TRUST_PROXY` | `true` when a trusted proxy sets `X-Forwarded-For`, so rate limits count the real visitor. |
| `NIVARAN_DEMO_MODE` | `false` removes the "synthetic data" notes in a real deployment. |
| `NIVARAN_DEMO_LOGIN_ENABLED` | `true` enables the homepage's CSRF-protected one-click demo login cards; default is `false`. Demo accounts remain scoped to synthetic grievances. |
| `NIVARAN_OFFICER_KEY` | Optional service key for scripts and evaluators (`X-Officer-Key`); it also lets them file. `demo-officer` when `DJANGO_DEBUG=true`, off otherwise. |
| `CRON_SECRET` | Secret for the scheduled deadline sweep. Empty means `/api/cron/sla/` refuses every call. |

With no model key the app falls back to a deterministic rules engine (nearest-neighbour vote over the history plus a
Marathi/Hindi/English lexicon). If a configured model errors or times out, the same fallback is used for that request
and the trace says so.

## Deploy: Vercel + Neon + Cloudinary

This is a Django WSGI app. Vercel detects `manage.py` and `config/wsgi.py`; `requirements.txt` already includes the runtime
dependencies. Vercel collects Django static files from `STATIC_ROOT` (and the configured static-file finders) and serves them
through its CDN. The Vercel config only needs to define the scheduled endpoint.

1. **Create Neon and initialize it once.** Use Neon’s **direct** connection URL for migrations and seeding; use the **pooled**
   URL (hostname contains `-pooler`) for the running Vercel app. Keep `sslmode=require` in both URLs. From PowerShell in the
   project root:
   ```powershell
   $env:DATABASE_URL = Read-Host "Neon direct connection URL"
   $env:DJANGO_SECRET_KEY = Read-Host "A long random Django secret key"
   $env:DJANGO_DEBUG = "false"
   python manage.py migrate --noinput
   python manage.py load_seed_data --if-empty
   # Optional: create synthetic demo accounts and sample grievances for homepage one-click logins.
   python manage.py seed_demo_data
   ```
   Generate a secret with `python -c "import secrets; print(secrets.token_urlsafe(50))"`. If using Gemini, also set
   `$env:GEMINI_API_KEY` before seeding, then run `python manage.py embed_history` once. Clear temporary variables when finished:
   ```powershell
   Remove-Item Env:DATABASE_URL, Env:DJANGO_SECRET_KEY, Env:DJANGO_DEBUG, Env:GEMINI_API_KEY -ErrorAction SilentlyContinue
   ```
   Run `python manage.py migrate --noinput` against the direct URL before deploying any future code change that adds or
   alters migrations.
2. **Import the GitHub repository in Vercel.** Use the repository root as the project root and let Vercel detect Django.
   Leave the Build Command and Output Directory at their defaults; do not add a legacy `@vercel/python` builder or a catch-all
   route. `.python-version` selects Python 3.12. Static collection is handled by Vercel.
3. **Add environment variables in Vercel → Project → Settings → Environment Variables.** Add production values only to
   Production. Use a separate Neon branch/database for Preview and Development rather than sharing production data.

   Required for a persistent production deployment:

   | Variable | Value |
   | --- | --- |
   | `DATABASE_URL` | Neon **pooled** URL, including `sslmode=require` |
   | `DJANGO_SECRET_KEY` | Unique long random secret; generate as above |
   | `DJANGO_DEBUG` | `false` |
   | `DJANGO_ALLOWED_HOSTS` | Vercel hostname(s), comma-separated; add the custom domain if used |
   | `DJANGO_CSRF_TRUSTED_ORIGINS` | Full origins including scheme, e.g. `https://your-app.vercel.app,https://your-domain.example` |
   | `CRON_SECRET` | Random secret for the configured deadline-sweep cron |

   To show homepage demo login cards, set `NIVARAN_DEMO_LOGIN_ENABLED=true` only after running
   `python manage.py seed_demo_data` against that Neon database. Leave it unset or set it to `false` to disable the cards.

   Recommended for real users: set `NIVARAN_DEMO_MODE=false`, `NIVARAN_PUBLIC_TRACE_TEXT=0`,
   `LANGFUSE_PUBLIC_TRACES=false`, `NIVARAN_TRUST_PROXY=true`, and `DB_CONN_MAX_AGE=0`. Leave `NIVARAN_HTTPS` unset
   (or `true`) so production cookies and HSTS remain secure. Do not set `NIVARAN_ALLOW_ANONYMOUS` or a demo
   `NIVARAN_OFFICER_KEY` in production.

   Optional integrations: `GEMINI_API_KEY` (or `OPENAI_API_KEY` plus `LLM_PROVIDER=openai_compatible`); `CLOUDINARY_URL`
   (recommended for photo storage, otherwise photo bytes are stored in Neon); SMTP variables (`EMAIL_HOST`,
   `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `DEFAULT_FROM_EMAIL`) and/or Twilio
   (`TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_SMS_FROM`, `TWILIO_WHATSAPP_FROM`) for real messages and OTPs;
   Langfuse (`LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, optionally `LANGFUSE_HOST`, `LANGFUSE_PROJECT_ID`) for traces;
   `NIVARAN_WEBHOOK_URL` for work-order delivery. The remaining tuning options are documented in `.env.example`.
   Keep all credentials in Vercel’s environment settings, never in Git.
   Before accepting real signups, configure Twilio SMS or SMTP for OTP delivery. With demo mode off and no delivery
   provider, the app correctly refuses to issue a code rather than exposing it on the page.
4. **Deploy.** A GitHub import deploys on push. To deploy from the CLI instead, from the project root run:
   ```powershell
   npx vercel@latest login
   npx vercel@latest link
   npx vercel@latest deploy --prod
   ```
5. **Verify.** Open `/api/health/`, check the home page and static assets, complete a signup/OTP flow using a configured
   messaging provider, and test a photo upload. `python scripts/verify_live.py --app-url https://your-app.vercel.app`
   checks configured services without printing keys. Vercel Cron invokes `/api/cron/sla/` daily at 03:30 UTC (09:00 India
   time) in production; the endpoint rejects requests unless the `CRON_SECRET` bearer token is valid. Vercel Cron jobs run
   only on production deployments.

Vercel Functions are stateless and their writable filesystem is temporary: do not use SQLite or local media storage in
production. This project uses Neon for persistent data and stores photos in Cloudinary or PostgreSQL. Vercel request bodies
are limited to about 4.5 MB, so the existing photo upload limit stays below that. Long-running worker processes are not
supported; the SLA sweep runs as a short HTTP request.

## Pages

| Path | Who | What |
| --- | --- | --- |
| `/` | visitor, citizen | Visitors see how to start; a citizen with a confirmed mobile number gets the chat with voice input (`mr-IN`, `hi-IN`, `en-IN`), the editable draft slip and the location prompt. Officers are sent to their dashboard |
| `/accounts/signup/`, `/accounts/login/` | visitor | Citizens register and sign in; the role cannot be chosen |
| `/accounts/verify/` | citizen | Confirm the mobile number (and e-mail) with a one-time code |
| `/my/` | citizen | Every complaint filed with the account, with what is waiting for them; download or erase my data |
| `/track/<reference>/` | citizen (owner) | Status, deadline, timeline, department replies, photos, confirm or dispute, rate the service. `/track/` leads to `/my/`; anyone else gets "not found" |
| `/transparency/` | everyone | Open figures: filed, closed on time, by department (groups under five hidden) |
| `/about/`, `/faq/`, `/contact/` | everyone | Rules the system cannot break, plain-language answers, contact form (honeypot, stored) |
| `/lang/`, `/i18n/<lang>.json` | everyone | Language switch (English, Hindi, Marathi) and the strings the browser scripts use |
| `/officer/login/` | staff | Separate sign-in for officers and supervisors |
| `/officer/` | officer | Dashboard: needs a person, overdue, at risk, queue with filters |
| `/officer/g/<reference>/` | officer | Explanation, review of the routing, masked contact and reveal, incident members, audit log, work orders, photos with origin signals, notes, message to the citizen |
| `/officer/insights/` | officer | Open cases per department by deadline state, slowest complaint types, who holds what |
| `/officer/map/` | officer | Hotspot map and table per taluka |
| `/officer/ai-activity/` and `/officer/ai-activity/<id>/` | supervisor | Agent runs with per-step timings (references masked, sensitive text withheld) |
| `/media/p/<token>/` | the complaint's owner, or staff who may see it | One stored photo, served as an image only and sandboxed |
| `/offline/`, `/manifest.webmanifest`, `/sw.js` | everyone | The installable-app files |

## API

JSON under `/api/`; the full list with request and response details is in [docs/API.md](docs/API.md), and a test fails
if a route is missing from it. Citizen endpoints need a signed-in citizen (and, for filing, a confirmed mobile number); officer endpoints need
a signed-in staff account (session cookie, CSRF enforced on writes) or the optional `X-Officer-Key` service header. Officers see their own
department; supervisors see everything. Add `?lang=en|hi|mr` to get names and messages in that language.

Work orders go to a mock webhook per department (`MOCK-WEBHOOK-Dxxx` from the department directory) unless `NIVARAN_WEBHOOK_URL` is set. Every payload is marked synthetic.

## Tests and checks

```bash
pip install -r requirements-dev.txt
pytest                                   # 279 tests, offline, SQLite
TEST_DATABASE_URL=postgres://user:pass@host/db pytest      # the same tests on PostgreSQL
ruff check .
python scripts/mutation_check.py         # breaks 25 safety rules on purpose; the tests must notice each one
```

With a running server in demo mode (`scripts/sandbox.sh` builds a demo database; the password is the one you gave `create_demo_users`):

```bash
python scripts/e2e.py --base http://127.0.0.1:8000 --password '...'        # both experiences in a real browser (needs: pip install playwright && playwright install chromium)
python scripts/a11y.py --password '...' --axe node_modules/axe-core/axe.min.js   # WCAG 2.1 A/AA scan with axe-core, every role and language (npm install axe-core)
python scripts/loadtest.py --base http://127.0.0.1:8000 --users 30 --key ...     # simulated visitors; filing uses the service key
DATABASE_URL=postgres://... python scripts/race_check.py                   # simultaneous complaints must join ONE incident
python scripts/verify_live.py                                              # your real keys: Gemini, Langfuse, database, Cloudinary, email
```

GitHub Actions (`.github/workflows/ci.yml`) runs lint, the tests on SQLite and PostgreSQL, the browser flows and the accessibility scan.

## What has and has not been verified

Measured on version 4 in the environment where this was built (SQLite):

- **Automated tests:** 279 passing. They cover registration and the one-time code (including the five-guess limit and expiry), who may file, the separation of citizen and officer pages and routes, owner-only access to complaints and photo files, masked contact details and the logged reveal, the review step, photo origin signals, the device position, and that all three languages are complete.
- **Safety rules:** 25 deliberate breakages (16 from version 3, such as removing the sensitive gate or the CSV formula guard, and 9 new ones: the guess counter, owner-only tracking, staff filing, visitor filing, the officer-page gate, the AI activity log, the audit entry for a reveal, the reveal block for confidential complaints, the photo-origin hiding). The tests caught all 25.
- **Real browser (Chromium):** `scripts/e2e.py` ran 115 checks and all passed with no console errors and no Content-Security-Policy violations. It signs up, confirms the mobile number with the demo code, files complaints in English and Hindi (location allowed, and refused), adds a photo, follows it, then signs in as an officer, reviews a case, sees the contact masked and reveals it with a reason, reads the photo's origin signals, and signs in as a supervisor for the insights, the map and the AI activity log. Pages were also checked in Marathi and at 390 px width: no raw translation keys and no sideways scrolling.
- **Accessibility:** axe-core, WCAG 2.1 A and AA plus best practice, 0 violations over 57 page views (visitor, citizen, officer and supervisor pages, each in English, Hindi and Marathi, and the main pages at phone width). The scan found one problem in the language switch, now fixed. Automated scans cover only part of what accessibility needs; keyboard and screen-reader testing is still to do.
- **Load, smoke only:** a 8-second run with 6 simulated people filing through the service key had no errors (median 30 ms; filing through the full pipeline about 0.9 s).

Measured on version 3 and **not repeated** for version 4: the test suite on PostgreSQL 16, the browser flows against gunicorn with production settings (plain HTTP and HTTPS with a self-signed certificate), the concurrency check (20 rounds of 6 complaints filed at once, all in one incident group), and the load test with 30 people. The agent pipeline they exercise was not changed, but the account and access layers in front of it were.

Not exercised, because the build environment cannot reach those services or has no Docker daemon:

- **Live Gemini, Langfuse, Neon, Cloudinary, e-mail and Twilio calls, including Twilio SMS for the one-time codes.** The code follows each provider's documented API and falls back safely on any error (a code that could not be sent is reported as not sent, never as sent), and `scripts/verify_live.py` exists so you can check each one with your own keys.
- **The Docker image and the Vercel deployment**, including the cron entry.
- Voice input depends on the browser: Chrome and Edge have it; elsewhere the server-side fallback needs a Gemini key, and typing always works.

Known limits:

- **One-time codes in demo mode** are shown on the page. That lets the flow be tried without an SMS provider, but it proves nothing about who owns the number; configure Twilio SMS or SMTP before real use.
- **Hindi and Marathi** text was written by the developers' assistant and has not been reviewed by native speakers. The AI's reasoning, the audit entries and the AI activity log stay in English, and a complaint keeps the language it was written in.
- **Photo origin signals** (camera data, the same picture used by another account, the phone's position against the complaint's place) help an officer decide. They cannot prove a picture is real or AI-generated; a picture from a screenshot or a messaging app has no camera data and is only flagged for a person to weigh.
- **No password reset and no change of mobile number** yet; an administrator has to help. Officer accounts are created by an administrator.
- **Location** is the phone's position, matched to the nearest taluka headquarters. There is no street-level address lookup.
- **Classifier accuracy.** On a hand-written set of 55 Marathi, Hindi, English and romanised complaints the offline engine gets about 89% of categories right and sends 9 of 9 sensitive ones to a human. Its vocabulary is limited, so some complaints are filed under the wrong category until a model key is set; the draft slip lets the citizen correct it, and a low confidence sends the case to a person.
- **Deadline prediction uses synthetic history.** The supplied history shows 40 to 100 percent of past cases per category missing their deadline, so the prior risk is high for most categories. That is a property of the synthetic data, not a finding.
- **Photo comparison** (a perceptual hash, or Gemini vision when configured) can be fooled. It is advice for an officer and never closes a complaint.
- Map positions are taluka headquarters, not exact addresses.

## How duplicate grouping and deadline prediction decide

*Same incident.* Two reports join one incident only if all of these hold: same category, same taluka, same locality
(or one is missing), the earlier one is still open and was filed within 14 days, and the descriptions are semantically
close (cosine similarity at least 0.42 with the local embedder, 0.72 with Gemini embeddings). Every report keeps its own
reference number, status, policy decision and audit trail. Priority counts *distinct* reporters (a pseudonymous hash of
the account, or of the contact details the citizen consented to share, or of the chat session) and the bonus is capped, so ten
messages from one person, or a flood of messages, cannot outrank a more serious case. If the same problem returns at
the same place three or more times in 90 days, the District Grievance Coordination Cell is told.

*Deadline risk.* For each category a Kaplan-Meier survival curve is fitted over the historical cases (unresolved ones are
right-censored). For an open case that is `t` days old with a deadline of `d` days, `P(miss) = S(d) / S(t)`. The odds are
then nudged by how loaded the department is compared with the others. An early warning goes to the department when
`P(miss) >= 0.70` and at least half of the window is used; after the deadline the case is escalated to the coordination
cell, its priority goes up one level and the citizen is told. Neither step closes or rejects anything.

*Hotspots.* One circle per taluka headquarters. Heat adds a weight per open case (low 1, medium 2, high 4, critical 8), so a few
urgent cases outweigh many minor ones. Confidential complaints are counted separately and never plotted.

## Layout

```
config/      Django settings, URLs, WSGI (Vercel entry), security headers
core/        Category Master, departments, historical cases, seed loader, demo-case command, the English/Hindi/Marathi catalogue (core/i18n), device-position helper
accounts/    roles (citizen, officer, supervisor, admin), sign-up, one-time codes, the two sign-in doors, page access rules, database-backed lockout
grievances/  Grievance, incident groups, events, audit log, work orders, notifications, photos, notes, chat sessions, contact messages
agents/      intake, retrieval, policy, priority, grouping, sla, orchestrator, actions, assignment, photos, vision, speech, privacy, tracing, LLM gateway
api/         REST endpoints and serialisers
web/         templates, CSS, vanilla JS (no build step), fonts, icons, vendored Leaflet
tests/       policy, guards, API, privacy, web, accounts, grouping, SLA, photos, v3 API, v4 access rules, languages, channels, docs, evaluation safety
scripts/     e2e, a11y, loadtest, race_check, mutation_check, verify_live, evaluation helpers
docs/        API reference, architecture, v4 design notes and UI contract
data/seed/   reference data (synthetic category master, departments, history)
```

Licences and credits: fonts Fraunces, Noto Serif Devanagari, Atkinson Hyperlegible and Hind (SIL OFL); icons Lucide (ISC); maps Leaflet (BSD-2) with OpenStreetMap tiles
(© OpenStreetMap contributors, ODbL). The reference dataset is synthetic.

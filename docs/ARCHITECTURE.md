# Architecture

Nivaran is one Django application. The browser talks to a JSON API and to a few server-rendered pages; the agents run
inside the request that files a complaint, and every step is traced and written to an audit log. There is no separate
worker to deploy, which is why it runs unchanged on a laptop, in Docker, or on Vercel with a Neon database.

```mermaid
flowchart LR
  subgraph Browser
    UI[Pages and vanilla JS<br/>no build step]
  end
  subgraph Django app
    API[REST API<br/>api/]
    WEB[Pages, PWA<br/>web/]
    AG[Agent pipeline<br/>agents/]
    DB[(Models<br/>grievances, core, accounts)]
  end
  UI --> API
  UI --> WEB
  API --> AG
  AG --> DB
  API --> DB
  AG -. optional .-> LLM[Gemini or any OpenAI-compatible model]
  AG -. optional .-> LF[Langfuse traces]
  AG -. optional .-> CL[Cloudinary photos]
  AG -. optional .-> TW[Email and WhatsApp]
  CRON[Daily cron] --> API
```

## Two experiences, one pipeline (v4)

The same pipeline serves two separate front doors. The split is enforced on the server (`accounts/access.py` for pages, `api/permissions.py` for the API), not by hiding menu items.

```mermaid
flowchart TB
  V[Visitor] -->|sign up, one-time code| C[Citizen<br/>my complaints, chat, tracking]
  C -->|files| P[Agent pipeline]
  P --> D[(Complaint + audit log)]
  O[Officer<br/>own department] -->|dashboard, review, reply| D
  S[Supervisor<br/>all departments] -->|plus insights, map, AI activity| D
  D -->|citizen view: status, deadline, replies| C
  D -->|officer view: reasons, scores, masked contact, photo signals| O
```

- **Citizen** pages and API: only the complaints they filed; no AI scores; filing needs a confirmed mobile number.
- **Officer** pages and API: their department only; the filer is masked and revealing is a logged, reasoned act; photo origin signals; the review step for what the AI was unsure about.
- **Supervisor**: every department, plus the AI activity log.
- One serializer family per audience (`api/serializers.py`), so a field a citizen must not see is not removed at the last minute but never included.

Everything marked "optional" is off until its key is set. Without any key the system uses a deterministic rules engine
and local text vectors, so it can always be run and tested offline.

## The agent pipeline

```mermaid
flowchart TD
  A[Citizen text or voice] --> B[Intake agent<br/>draft: category, place, urgency, language, confidence]
  B --> C{Citizen checks and confirms the draft}
  C --> D[Vector retrieval<br/>similar past cases]
  D --> E[Policy agent<br/>Category Master gate, safety signals, confidence threshold]
  E --> F[Duplicate detection<br/>same incident? recurrence?]
  F --> G[Priority agent<br/>severity, urgency, people affected, capped group effect]
  G --> H{Decision}
  H -- sensitive, low confidence, or not allowed --> I[Human review queue]
  H -- routine and confident --> J[Administrative resolution<br/>status RESOLVED_PENDING]
  I --> K[Action agent<br/>assign department and officer, work order, notify]
  J --> K
  K --> L[Citizen confirms or disputes]
  L -- confirms --> M[CLOSED]
  L -- disputes --> I
```

| Stage | Module | Notes |
| --- | --- | --- |
| Intake | `agents/intake.py`, `lexicon.py`, `llm.py` | A model drafts the structured complaint; without one, a rules engine (nearest-neighbour vote over the history plus a Marathi/Hindi/English lexicon). A model error falls back to the rules engine for that request. |
| Retrieval | `agents/retrieval.py`, `embeddings.py` | Cosine similarity over embeddings of the historical cases (Gemini embeddings, or local hashed vectors). |
| Policy | `agents/policy.py` | Reads the Category Master row at run time; nothing hard-codes a category. A sensitive category, a safety signal, low confidence or an undetermined category always goes to a person. |
| Grouping | `agents/grouping.py` | Same category, taluka, locality, within 14 days, similar text. Runs under a lock (see below). |
| Priority | `agents/priority.py` | Counts distinct reporters, with a capped bonus, so volume alone cannot raise priority. |
| Deadline risk | `agents/sla.py` | Kaplan-Meier curve per category; early warning and escalation, never closing anything. |
| Actions | `agents/actions.py`, `assignment.py`, `channels.py` | Department and least-loaded officer, mock work order (or webhook), consent-gated notifications. |
| Photos | `agents/images.py`, `photos.py`, `vision.py` | Strip, re-encode, store; advisory before/after comparison. |
| Tracing | `agents/tracing.py` | Every step is a span stored in the database and, when keys exist, exported to Langfuse with a public link. |
| Privacy | `agents/privacy.py` | Export, erase, and retention purge. |

## Guarantees and where they live

| Guarantee | Layers |
| --- | --- |
| A sensitive complaint is never auto-resolved or closed by the AI | policy gate, action layer, `Grievance.save()` |
| There is no way to reject a complaint | no such status in `Status` |
| Every AI action is auditable as `{actor, model, confidence, timestamp, reasoning}` | `actions.audit()` writing to an append-only `AuditLog` |
| Officers only see their department | `api/permissions.py` (`Access.visible`) applied to every staff query |
| Confidential complaints never reach the map, public figures or exports | filters in `api/views_v3.py`, tested and mutation-checked |
| A citizen sees only their own complaints and never the AI's scores; officers see the filer masked | `api/permissions.py`, `api/serializers.py`, tested and mutation-checked |

## Data model

```mermaid
erDiagram
  DEPARTMENT ||--o{ CATEGORY : handles
  CATEGORY ||--o{ GRIEVANCE : classifies
  DEPARTMENT ||--o{ GRIEVANCE : receives
  INCIDENT_GROUP ||--o{ GRIEVANCE : "groups duplicates"
  USER ||--o| PROFILE : has
  USER ||--o{ GRIEVANCE : files
  GRIEVANCE ||--o{ GRIEVANCE_EVENT : timeline
  GRIEVANCE ||--o{ WORK_ORDER : dispatches
  GRIEVANCE ||--o{ NOTIFICATION : sends
  GRIEVANCE ||--o{ ATTACHMENT : photos
  GRIEVANCE ||--o{ INTERNAL_NOTE : "staff only"
  GRIEVANCE ||--o{ AUDIT_LOG : "append-only"
  TRACE_RECORD ||--o{ SPAN_RECORD : steps
  HISTORICAL_CASE }o--|| CATEGORY : "reference history"
```

Status flow: `SUBMITTED` or `UNDER_HUMAN_REVIEW` to `ROUTED`, then `RESOLVED_PENDING` (waiting for the citizen), then `CLOSED`.
A dispute reopens a case for a person. Only a citizen or an officer moves a case to `CLOSED`.

## Concurrency

Complaints arrive in parallel, so the places where two requests could disagree are handled explicitly:

- **Duplicate grouping.** `grouping.join_incident` takes a lock for the category and taluka (a PostgreSQL transaction-scoped advisory lock; SQLite already runs write transactions one at a time), repeats the duplicate search under that lock, and merges two groups that were started at the same moment. A full `Grievance.save()` never writes the group, so a report that was loaded earlier cannot undo a grouping decision.
- **Codes.** Incident codes and reference numbers rely on database uniqueness plus a retry, not on counting rows.
- **SQLite.** WAL mode, a busy timeout and immediate write transactions.
- **Neon (pooled).** Server-side cursors are disabled and connections are not kept open between requests.

`scripts/race_check.py` files simultaneous complaints against a real PostgreSQL and fails if an incident is split.

## Frontend

Plain HTML, CSS and ES modules; no bundler. `web/static/web/js/core.js` has the small helpers (an element builder that never
uses `innerHTML`, the API client with CSRF, translations for English, Hindi and Marathi). Pages are templates in `web/templates/web/`.
The hotspot map uses a vendored Leaflet and OpenStreetMap tiles. The service worker caches only the app shell and static files, never
API responses, photos or pages that can contain personal data.

## Deployment shapes

| Shape | How |
| --- | --- |
| Local | `python manage.py runserver` with SQLite |
| Container | `docker compose up --build` (the app plus PostgreSQL; the entrypoint migrates and loads reference data once) |
| Vercel + Neon + Cloudinary | Vercel detects the Django WSGI app from `manage.py` and `config/wsgi.py`; a daily cron calls `/api/cron/sla/`; static files are collected and served through the Vercel CDN |

# Changelog

## 4.0.1 - "Moss" look (design experiment, branch `theme-moss`)

A different look for the same product. Nothing about behaviour, data, access rules, languages or the agent pipeline changed; only `web/static/web/app.css`, the font files, the icons and a few colour constants did.

- **Colour:** moss green (primary) and rose (accent) replace grape and gold. Yellow is kept only for the MEDIUM level so "moderate" still reads as yellow. No blue anywhere.
- **Shape:** soft sheets with hairline edges and diffuse shadows replace ink outlines and hard offset shadows. Pill buttons, dotted status badges instead of rubber stamps, a segmented control instead of folder tabs, a ledger-style table, one segmented strip for the dashboard counts.
- **Layout:** officer pages move the menu into a left rail (a top bar on phones), citizen pages keep a floating top bar. The home hero is an inset panel with a contour-line pattern, and the four steps become a connected journey.
- **Type:** Fraunces (headings) with Noto Serif Devanagari for Hindi and Marathi headings; Atkinson Hyperlegible (made for low-vision readers) with Hind for Devanagari text. All SIL OFL, served from the site, replacing Yatra One and Mukta.
- Class names, element ids, variable names (`--grape` now holds the moss green, `--gold` the rose) and every string are unchanged, so scripts and tests needed no edits apart from one theme-colour assertion.
- Checked again after the change: 279 tests, 115 end-to-end checks, 0 accessibility violations over 57 page views in English, Hindi and Marathi (desktop and phone). The map's heat colours are unchanged.

## 4.0.0 - two experiences, accounts you can trust

**Two separate experiences**
- Citizens and officers have different sign-in pages, menus, dashboards and data. The server enforces it: a citizen gets "forbidden" on every officer page and route, and officers are sent to their dashboard instead of the citizen pages.
- New officer dashboard: counts for what needs a person, overdue and at risk; a "needs review" queue; a human-review step on each case (accept the routing or send it to another department) that is recorded and shown to the citizen without naming the officer.
- Supervisors get the AI activity log (`/officer/ai-activity/`, no longer public) in addition to the insights page, the map and every department.

**Citizen accounts and verification**
- Registration with name, mobile number and e-mail; the mobile number is confirmed with a one-time code (the e-mail optionally). Only a confirmed citizen can file, use the assistant or add a photo; the old public tracking form is gone, complaints are followed from the account.
- Name, mobile and e-mail come from the verified account, never from the form. Officers see them masked; revealing them needs a reason, is rate-limited, refused for confidential complaints and without consent, and is audited.
- Demo mode: with no SMS or mail provider the code is shown on the page, labelled as a demo code.

**Tracing uploads**
- Every photo carries origin signals for officers only: missing camera data, the same picture used by another account, the phone's position against the complaint's place, an unconfirmed uploader. Signals, not verdicts.
- The browser's location is asked for when a complaint is filed and when a photo is added; it is optional and never blocks filing. The position sets the nearest taluka.

**Languages and simplicity**
- English, Hindi and Marathi everywhere: menus, pages, forms, messages, errors, categories, departments and talukas (669 strings; a test checks all three languages are complete).
- Data abstraction: each audience gets only the fields it needs. Citizens no longer see the AI's confidence, priority, policy rule or photo opinion. The current colours and layout are kept; extras were removed.

**Fixes found while testing**
- A wrong one-time code was not counted (the counter was rolled back with the error), so the five-guess limit never applied. Fixed and covered by a test.
- A citizen's real name or e-mail was written to the audit trail when they added a photo, which let officers see it despite the masking. Fixed and covered by a test.
- The Langfuse project lookup skipped its first attempt on a freshly started machine.

**Not changed:** the agent pipeline, the policy gate, the audit log, the rule that the AI never closes or rejects anything.

## 3.0.0 - production release

**Citizens**
- Add photos of the problem to a complaint; location data is stripped, the picture is re-encoded, duplicates and unusable images are refused. Not offered on confidential complaints.
- See the department's replies on the tracking page, confirm or dispute the fix, and rate the service (1 to 5, once, after closing).
- Email and WhatsApp (Twilio) updates, only with consent; messages are recorded as "simulated" until the credentials are set.
- Download or erase everything stored about them (`/my/`). Contact details are deleted from closed complaints after 90 days.
- Voice input in the browser, with a server-side transcription fallback for browsers that lack it.
- Installable app (web manifest, offline page); the service worker never caches personal data.
- Public transparency page with aggregate figures (groups under five are hidden).

**Officers and supervisors**
- Before and after photos with an advisory comparison (local perceptual hash, or Gemini vision when configured). It never closes a case.
- Internal notes (staff only) and a message to the citizen signed by the department.
- New complaints go to the least loaded officer of the department automatically.
- Hotspot map per taluka, weighted by priority so a few urgent cases outweigh many minor ones; confidential complaints are never plotted.
- CSV export with no complaint text or contact details, protected against spreadsheet formula injection, and audited.

**Platform**
- Content-Security-Policy with nonces, Permissions-Policy, scoped rate limits, database-backed sign-in lockout.
- Langfuse project auto-discovery and public trace links; PostgreSQL pooled-connection settings for Neon.
- SQLite runs in WAL mode with an immediate write lock; PostgreSQL uses an advisory lock when grouping duplicates.
- Dockerfile and docker-compose with PostgreSQL, Makefile, GitHub Actions (lint, tests on SQLite and PostgreSQL, browser flows, accessibility scan).
- Tooling: `scripts/e2e.py` (browser flows), `scripts/a11y.py` (axe-core), `scripts/loadtest.py`, `scripts/race_check.py`, `scripts/mutation_check.py`, `scripts/verify_live.py`.
- Debug mode defaults to off on Vercel.

**Fixed while testing**
- Two complaints about one incident filed at the same moment could end up in different incident groups. Fixed with a lock per category and taluka, a repeated duplicate search under the lock, merging of groups started at the same time, and a rule that a late full save cannot overwrite a report's group. Verified on PostgreSQL with 20 rounds of simultaneous complaints.
- Locking a matched report across an outer join failed on PostgreSQL (SQLite ignored it).
- Two incident groups could be given the same code under load.
- Langfuse's multi-status (207) answers were treated as failures.

## 2.0.0 - accounts and prediction

Accounts and roles, duplicate grouping with distinct-reporter priority, recurrence detection (three or more returns in 90 days escalate to the coordination cell), deadline-miss prediction (Kaplan-Meier), early alerts and escalation, supervisor insights, About, FAQ and Contact pages.

## 1.0.0 - core

Conversational intake in Marathi, Hindi and English, vector retrieval over the historical cases, Category Master policy gate, priority scoring, human review queue, audit log, tracing with Langfuse export, officer desk, public traces.

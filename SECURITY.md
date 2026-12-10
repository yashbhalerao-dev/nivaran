# Security

## Reporting a problem

Please report vulnerabilities privately to the maintainers (use the contact address your deployment publishes, or the
repository's private security advisory form). Do not open a public issue for a vulnerability. Include what you did, what
you expected and what happened. Please do not access or change other people's complaints while testing.

## What the system protects, and how

| Risk | Protection |
| --- | --- |
| The AI deciding something it must not (closing or rejecting a complaint, auto-resolving a sensitive one) | Three layers: the Category Master gate in `agents/policy.py`, the action layer, and a guard in `Grievance.save()`. There is no "rejected" status. A deadline sweep or an escalation never closes anything. |
| Staff seeing other departments' complaints | `api/permissions.py` scopes every query; officers see their own department, supervisors see all. The scoping is covered by tests. |
| Identity of people who report sensitive matters | Complaints flagged `identity_hiding` show no complainant contact details and no locality in officers' lists, are left off the hotspot map, and carry no taluka or locality in the CSV export. Photos are refused on them. |
| Opening someone else's complaint | A complaint filed from an account belongs to that citizen: every citizen route (`/api/track/...`, the tracking page, the photo files) answers "not found" to anyone else, signed in or not. Staff use the officer pages. |
| Guessing the one-time code | 6 digits, stored only as a salted HMAC, valid 10 minutes, 5 guesses per code (the count is kept even when the guess is wrong), 5 sends an hour, one account per mobile number. |
| An officer learning who filed a complaint | The name, mobile number and e-mail are masked in every officer view, including the audit trail. Showing them needs a reason of at least 5 characters, is limited per hour, is refused for confidential complaints and without the citizen's consent, and is written to the audit log with the officer's name. |
| Someone guessing a reference number | `NVR-2026-000123-K7Q2`: a running number plus four random characters. Public traces show only the masked form. |
| Password guessing | Django's PBKDF2 hashing and password validators. Sign-in attempts are counted in the database (per account and per address), so the lockout holds across serverless instances. Only hashes of the email and address are stored. |
| Cross-site scripting | A Content-Security-Policy with a per-request nonce (scripts only from this site or carrying the nonce), `frame-ancestors 'none'`, and a UI that builds pages with safe DOM calls, never `innerHTML` on user text. Uploaded photos are served from `/media/p/<token>/` with `nosniff` and a sandboxing policy. |
| Cross-site request forgery | Django CSRF on every write from a browser session. Cookies are `HttpOnly`, `SameSite=Lax`, and `Secure` when `DJANGO_DEBUG=false`. HSTS is on in production. (`NIVARAN_HTTPS=false` turns the HTTPS-only cookies off for trying the container on `http://localhost`; never use it on a real site.) |
| Hostile uploads | Photos are decoded and re-encoded as JPEG (this removes location data, camera details and any hidden payload), limited to 4 MB and a pixel budget (decompression bombs), checked for blank and tiny images, de-duplicated, and capped at four per stage. Audio for transcription is limited to 2 MB and to known formats. |
| Spreadsheet formula injection | CSV cells that begin with `=`, `+`, `-`, `@`, tab or carriage return are prefixed so they stay text. The export contains no complaint text or contact details. |
| Leaking contact details | Phone and email are used only if the citizen ticked the consent box, are masked for officers when the case is confidential, and are deleted from closed complaints after `NIVARAN_CONTACT_RETENTION_DAYS` (90 by default). Citizens can download or erase their data from the My complaints page. |
| Abuse and cost | Scoped rate limits (reads, uploads, speech, account actions), a honeypot on the contact form, and the speech endpoint is off unless a model key is set. |
| Secrets in the repository | None are stored. Keys come from environment variables; `.env` is git-ignored; `scripts/verify_live.py` never prints a key. |
| Tampering with history | `AuditLog` is append-only at the model level (saving over or deleting an entry raises an error). Every AI and every human action is recorded with actor, model, confidence, time and reasoning. |

## Things you must do when you deploy

1. Set `DJANGO_SECRET_KEY` to a long random value and `DJANGO_DEBUG=false`. The app refuses to start in production mode with the development key.
2. Set `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS` to your own domain.
3. Set `CRON_SECRET` (the scheduled job refuses every call without it) and leave `NIVARAN_OFFICER_KEY` empty unless you need a service key. Leave `NIVARAN_ALLOW_ANONYMOUS` off.
3a. Configure a real SMS provider (`TWILIO_SMS_FROM`) or a mail server so one-time codes are delivered and not shown on the page.
4. Create staff accounts with strong passwords (`create_demo_users` is for demonstrations only; do not use it on a real system, or change those passwords at once).
5. Set `NIVARAN_DEMO_MODE=false` so the pages stop saying the data is synthetic.
6. Rotate any key that has been shared in chat, email or screenshots.

## Known limits

- The offline classifier is a rules engine; it can be wrong, which is why low confidence and any sensitive signal go to a person.
- Photo comparison is advice for an officer. It can be fooled and never closes a complaint.
- Locations on the map are taluka level, not exact addresses.
- One-time codes are shown on the page in demo mode (no SMS or mail provider). That is only for demonstrations: with no real delivery, the code proves nothing about who owns the number. Configure Twilio SMS or SMTP before real use.
- The SMS and e-mail delivery of codes follows each provider's documented API but has not been run against the live services from the build environment.
- Photo origin signals (camera data, reuse by another account, the phone's position) help an officer decide; they cannot prove a picture is genuine or AI-generated.
- There is no password reset or change-of-mobile flow yet; an administrator has to help.
- The Hindi and Marathi text was written by the developers' assistant and needs review by native speakers before real use. The AI's reasoning, audit entries and the AI activity log stay in English.
- Sign-in lockout can be used to lock a known email for 15 minutes; we chose that over letting a guessing attack through.
- The software has not had an independent penetration test.

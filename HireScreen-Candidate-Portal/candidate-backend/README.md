# HireScreen Candidate API (Python / FastAPI)

Backend for the candidate portal. Step 1: **accounts** (sign up, verify email, sign in, forgot / reset password).
Step 2: **job board** (jobs copied from HR, search, filters).
Step 3: **applications** (apply with resume + questions, My Applications, a queue that survives HR outages).
Step 4: **emails** (application received, status changed) and a development-only HR simulator.
The real HR connection comes next.

## Run it (Windows PowerShell)

    cd candidate-backend
    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    copy .env.example .env
    alembic upgrade head
    uvicorn app.main:app --reload --port 8001

If PowerShell blocks `Activate.ps1`, run once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`
(or use `.\.venv\Scripts\activate.bat` in Command Prompt).

- API docs (development only): http://localhost:8001/docs
- Health check: http://localhost:8001/health
- Port 8001 is used because the HR portal backend already uses 8000.

## Email
With `SMTP_HOST` empty, every email (verification / reset link) is **printed in this terminal**, so you can test without a mail server.
To send real email, fill SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD and SMTP_FROM in `.env`
(port 587 + starttls, or port 465 + ssl).

## Tests
    pip install -r requirements-dev.txt
    pytest

## Endpoints (all JSON)
| Method | Path | Purpose |
|---|---|---|
| POST | /auth/signup | create account, send verification email |
| POST | /auth/resend-verification | send a new verification link |
| POST | /auth/verify-email | confirm email from the link token |
| POST | /auth/login | returns `{token, user}` |
| POST | /auth/forgot-password | always answers `{ok: true}` |
| POST | /auth/reset-password | set a new password from the emailed token |
| GET  | /auth/me | the signed-in candidate (Bearer token) |

Errors always look like `{"code": "...", "message": "...", "fields": {...}}`.

## Job board
Jobs are a **read-only copy** of HR's jobs. The server pulls them when it starts and then every `JOBS_SYNC_MINUTES` minutes.
Until the HR connection exists, "HR" is the file `sample_hr_jobs.json` (12 open jobs, 2 closed). Try it:

1. Start the server and sign in. The Open Jobs list shows the 12 open jobs.
2. Edit `sample_hr_jobs.json` (rename a job, change `"status": "Open"` to `"Closed"`, add a job).
3. Press "sync now" (PowerShell, with `SYNC_ADMIN_KEY=my-secret` in `.env`):

        curl.exe -X POST http://localhost:8001/jobs/sync -H "X-Admin-Key: my-secret"

   or run `python -m app.sync_jobs` (no key needed). The answer says how many jobs were added, updated, closed or reopened.

Rules: closed or paused jobs disappear from Open Jobs; pay range, notice period, match scores and other HR-internal
fields are never copied; if HR is down, the job board keeps its current jobs.

| Method | Path | Purpose |
|---|---|---|
| GET | /jobs | open jobs. Query: `q`, `department`, `location`, `type`, `tag`, `page`, `pageSize` (max 50) |
| GET | /jobs/filters | filter choices with counts + popular tags, from real open jobs |
| GET | /jobs/{id} | one open job with full description (404 `JOB_CLOSED` if it has closed) |
| POST | /jobs/sync | "sync now" (needs `X-Admin-Key` header) |

All `/jobs` reads need the candidate's Bearer token. `GET /jobs` answers
`{items, total, page, pageSize, totalPages}`; each item has `id, title, department, location, type, experience, skills, postedAt, summary`.

## Applications
`POST /jobs/{id}/apply` takes `multipart/form-data`: a file field **`resume`** plus one text field per question.
The questions live in `app/questionnaire.py` (`totalExperience`, `noticePeriod`, `expectedCtc` required;
`currentCtc`, `reasonForChange`, `competingOffers` optional). Edit that list to change the form: no database change needed.

| Method | Path | Purpose |
|---|---|---|
| POST | /jobs/{id}/apply | submit an application (resume PDF/DOCX up to 5 MB + answers). 201 on success |
| GET | /applications | the signed-in candidate's own applications, **status only**, newest first |

Errors you will see: `ALREADY_APPLIED` (409), `JOB_CLOSED` / `JOB_NOT_FOUND` (404), `RESUME_TOO_LARGE` (413),
`VALIDATION_ERROR` (400, with `fields.resume` / `fields.<question>`), `RATE_LIMITED` (429, 20 applications per hour).
`GET /jobs` and `GET /jobs/{id}` now also say `applied: true/false` for the signed-in candidate.

**Resume safety.** The extension and the real file content must both be PDF or DOCX. Files are saved under a random
name in `UPLOAD_DIR` (default `storage/resumes`, never served by the web server). The candidate's own file name is
only kept, cleaned, as a label for HR.

**HR queue (outbox).** An application and its place in the HR queue are saved in one step. Delivery to HR is tried
right away, and retried every `OUTBOX_RETRY_SECONDS` seconds with growing waits (30 s, 1 min, 2 min ... up to 1 hour)
until HR accepts it. If HR is down, the candidate still gets "Application received". Each application carries a
unique `applicationRef`, so a retry can never create a duplicate in HR.
For now "HR" is the folder `storage/hr_inbox`: after applying, you will find `HS-APP-10001.json` and the resume there.

Candidates never see answers, the resume, scores or notes: `GET /applications` returns only
`id, jobId, jobTitle, department, location, status, appliedAt, updatedAt, jobOpen`.
The six statuses are defined in `app/statuses.py`, together with how HR's own statuses map onto them.

## Database
The default is SQLite in `candidate.db`. Database schema changes are managed with Alembic migrations:

    alembic upgrade head

The backend reads Neon CLI's root `.env.local` values when present: the pooled `DATABASE_URL` is used by the API,
and the direct `DATABASE_URL_UNPOOLED` is used for Alembic migrations. Both are normalized to the `psycopg` 3 driver.
Alternatively, set `DATABASE_URL` in the backend `.env` to a Neon `postgresql+psycopg://` URL with `sslmode=require`.
Keep connection URLs private and out of Git. Run `alembic upgrade head` before starting the API.
This creates the schema but does not copy existing rows from SQLite.

## Before going live
- Set `APP_ENV=production`, a real `SECRET_KEY` (32+ chars) and SMTP settings (the app refuses to start without them).
- Serve over HTTPS. Behind a reverse proxy, make sure the real client IP reaches the app (rate limits use it).
- The rate limiter is in memory (one server process). Use Redis if you run several.

## Application emails and status changes (Step 4)
Candidates get two kinds of email, both short and plain:

1. **"We received your application"**: sent right after they apply.
2. **"Update on your application"**: sent when the status changes to Under review, Shortlisted, Interview scheduled, Selected or Not selected.

Each email has a greeting, the job title, the new status and a "View my applications" link (`FRONTEND_URL/applications`).
Nothing else is ever included: no scores, notes, HR names or pay details. If email sending fails, the application / status
change is still saved; the failure is only written to the server log.
A candidate is emailed only when the status they see really changes (HR switching between "New" and "On Hold" is the same
"Under review" to them, so no second email).

### Try the whole flow without HR (development only)
This fake-HR endpoint exists only when `APP_ENV=development` and needs `SYNC_ADMIN_KEY` in `.env` (any secret you make up).
In production the URL does not exist at all (404).

1. Sign up, verify (link is printed in the terminal), sign in, apply for a job. The terminal prints "We received your application".
   The reply of the apply call (or the My Applications list) contains the application id, e.g. `HS-APP-10001`.
2. Pretend HR shortlisted it (PowerShell):

        curl.exe -X POST http://localhost:8001/dev/applications/HS-APP-10001/hr-status `
          -H "X-Admin-Key: my-secret" -H "Content-Type: application/json" `
          -d '{\"hrStatus\":\"Shortlisted\"}'

   (In PowerShell the quotes inside `-d` need the backslashes shown. Or use the **/docs** page: open
   http://localhost:8001/docs, find `POST /dev/applications/{public_id}/hr-status`, press "Try it out", and type the key in `X-Admin-Key`.)
3. The terminal prints the "Update on your application" email and My Applications now shows "Shortlisted".

HR's own words accepted here: `New`, `On Hold`, `Shortlisted`, `Interview Scheduled`, `Selected`, `Rejected` (also `Not Selected`).
Anything else is ignored and the answer says `"changed": false`.

### Sending real email (SMTP) in plain language
SMTP is just "the mail server your app logs into to send email". **First test with the terminal** (leave `SMTP_HOST` empty):
every email is printed in the terminal, so you can check the wording without any mail server.

When you want real emails, put these in `.env` (never share this file or put it in a zip):

| Setting | What to put |
|---|---|
| `SMTP_HOST` | the mail server name, e.g. `smtp.gmail.com` |
| `SMTP_PORT` | `587` with `SMTP_SECURITY=starttls` (most common), or `465` with `SMTP_SECURITY=ssl` |
| `SMTP_USER` | the mailbox you log in with, e.g. `yourname@gmail.com` |
| `SMTP_PASSWORD` | its password (for Gmail: an **App Password**, see below) |
| `SMTP_FROM` | what candidates see as sender, e.g. `HireScreen Careers <yourname@gmail.com>` |

**Gmail:** a normal Gmail password will NOT work. Turn on 2-Step Verification for the account, then open
https://myaccount.google.com/apppasswords , create an app password (16 letters) and paste it (without spaces) as `SMTP_PASSWORD`.
Gmail only lets you send as the account itself, so `SMTP_FROM` should use that same address. Good enough for a demo;
for real hiring use a proper email service (e.g. your company mail, SendGrid, Amazon SES).

Check your settings by sending one test email (it shows the real error if something is wrong):

    python -m app.send_test_email your.own.address@gmail.com

Restart uvicorn after changing `.env`. Real emails may land in Spam at first; check there during the demo.

## Connecting to HR (Step 5: signed integration API)
By default the portal uses a **stand-in** for HR (a JSON file for jobs, a folder for applications). To use a real HR system,
or the **HR simulator** (separate folder `hr-simulator`, port 8002), add to `.env`:

    HR_BASE_URL=http://localhost:8002
    HR_SHARED_SECRET=<a long random secret, identical in the HR system's .env>
    STATUS_SYNC_SECONDS=60

Make a secret with: `python -c "import secrets; print(secrets.token_urlsafe(32))"` and restart uvicorn.
With `HR_BASE_URL` set, jobs, applications and status changes all go through the signed client; with it empty, nothing changes.

**How requests are protected.** Every call carries a timestamp, a one-time random nonce and an HMAC-SHA256 signature over
`timestamp.nonce.METHOD.path?query.sha256(body)`, made with the shared secret (the secret itself is never sent).
HR rejects requests older or newer than 5 minutes and remembers nonces so a copied request cannot be replayed.
The code for both sides is one file with no dependencies: `app/hr_signing.py`.

**What flows where**
- Jobs: pulled from `GET /integration/jobs` every `JOBS_SYNC_MINUTES` (and `POST /jobs/sync`).
- Applications: sent to `POST /integration/applications` as multipart (`payload` JSON + `resume` file) by the outbox.
  If HR is down they wait and are retried, never lost and never duplicated (HR dedupes on `applicationRef`).
- Status changes: pulled from `GET /integration/status-changes?since=...` every `STATUS_SYNC_SECONDS`
  (and `POST /admin/sync-statuses` with `X-Admin-Key`). Each real change updates *My Applications* and sends one email.
  Only the newest change of each application counts, repeats are ignored, and if HR is down nothing changes and the next
  pull continues from the same point.

**Production:** `HR_BASE_URL` must be `https://` (the backend refuses to start otherwise), and HR_SHARED_SECRET must be 16+ characters.
HR calls time out after `HR_TIMEOUT_SECONDS` (15) and redirects are never followed.

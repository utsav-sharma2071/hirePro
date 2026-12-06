# HireScreen Candidate Portal (backend + front end + HR simulator)

A separate portal where candidates sign up, browse open jobs, apply with a resume, and follow their application status.
It never touches the HR database: it talks to HR only through a **signed integration API** (see "Connecting to the real HR" below).

| Folder | What it is | Port |
|---|---|---|
| `candidate-backend/` | Python / FastAPI API for the portal (accounts, jobs copy, applications, emails, status sync) | 8001 |
| `candidate-portal/` | React + Vite + Tailwind front end (6 screens) | 5173 |
| `hr-simulator/` | A pretend HR system with the same 3 signed endpoints the real HR must offer, plus a control page | 8002 |
| `hr-review/` | Standalone, admin-key-protected HR application review screen | 3001 |

The existing HR portal (HireSCreen) uses port 8000 (API) and 3000 (screens).

Candidates see only these 6 statuses: Application received, Under review, Shortlisted, Interview scheduled, Selected, Not selected.
They never see match scores, HR notes, other candidates, or what they submitted.

---------------------------------------------------------------------

## 1. First-time setup (Windows PowerShell)

### Backend
```powershell
cd candidate-backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
copy .env.example .env
notepad .env
```
In `.env` set at least:
- `SECRET_KEY=` a long random value. Make one: `python -c "import secrets; print(secrets.token_urlsafe(48))"`
- `SYNC_ADMIN_KEY=` any password only you know (used for "sync now" and the development fake-HR endpoint)
- `JOB_LOCATION_KEYWORDS=India,Bangalore,...` (already in `.env.example`): only jobs whose main location contains one of these words are shown to candidates. Empty = all jobs.
- Leave `SMTP_HOST=` EMPTY for now: every email (verification link, "application received", "status changed") is then printed in the backend terminal.

(If PowerShell blocks `Activate.ps1`, run once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.)

Check everything works, then run:
```powershell
alembic upgrade head
pytest
uvicorn app.main:app --reload --port 8001
```
Health check: http://localhost:8001/health   API docs (development only): http://localhost:8001/docs

### Front end (second terminal)
```powershell
cd candidate-portal
copy .env.example .env
npm install
npm run dev
```
Open **http://localhost:5173** (use `localhost`, not `127.0.0.1`: the backend only allows the address in `FRONTEND_URL`).
`.env` has 3 switches, `VITE_USE_MOCK_AUTH / _JOBS / _APPLICATIONS`: `true` = fake data inside the browser, `false` = real backend.
Restart `npm run dev` after changing `.env`.

---------------------------------------------------------------------

## 2. Demo without any HR (built-in stand-in)
With `HR_BASE_URL` empty in the backend `.env`, jobs come from `candidate-backend/sample_hr_jobs.json` and applications are written to
`candidate-backend/storage/hr_inbox/`.

1. Sign up. The verification link is printed in the backend terminal. Open it, then sign in.
2. Open a job, apply with a PDF/DOCX (max 5 MB). My Applications shows "Application received".
3. Pretend to be HR (replace `HS-APP-10001` with the id shown, and `my-secret` with your SYNC_ADMIN_KEY):
```powershell
curl.exe -X POST http://localhost:8001/dev/applications/HS-APP-10001/hr-status -H "X-Admin-Key: my-secret" -H "Content-Type: application/json" -d "{\"hrStatus\":\"Shortlisted\"}"
```
HR words accepted: `New`, `On Hold`, `Shortlisted`, `Interview Scheduled`, `Selected`, `Rejected`. Refresh My Applications; the "status changed" email prints in the backend terminal.

## 3. Demo with the HR simulator (full signed flow)
See `hr-simulator/README.md`. In short: create the simulator's `.env`, put the SAME `HR_SHARED_SECRET` in both `.env` files, set a separate `HR_ADMIN_KEY`,
add `HR_BASE_URL=http://localhost:8002` to the backend `.env`, and run the simulator (`uvicorn simulator:get_app --factory --host 127.0.0.1 --port 8002`).
Start the HR review screen from `hr-review/` with `npm run dev`, then open http://localhost:3001. Its status updates sync to candidates through the signed HR integration.

---------------------------------------------------------------------

## 4. Connecting to the real HR (what the HR-side developer must build)
The candidate backend calls three endpoints on HR. Set `HR_BASE_URL` (https in production) and `HR_SHARED_SECRET` (16+ chars, identical on both sides).
The reference implementation is `hr-simulator/simulator.py`; the signing code is `candidate-backend/app/hr_signing.py` (standard library only: copy it to HR as is).

**Every request carries 3 headers:** `X-HS-Timestamp` (unix seconds), `X-HS-Nonce` (random, 16-128 chars), `X-HS-Signature` =
hex HMAC-SHA256(secret, `timestamp.nonce.METHOD.path_with_query.sha256_hex(body)`). HR must reject timestamps more than 5 minutes off, wrong signatures,
and repeated nonces. The secret is never sent.

| Call | HR must answer |
|---|---|
| `GET /integration/jobs` | JSON list of jobs, candidate-safe fields only (id, title, department, location, locationShort, experience, skills, description, education, status, acceptingCandidates, createdDate, employmentType). Never pay range, notice period, match scores or counts |
| `POST /integration/applications` (multipart: part `payload` = JSON, part `resume` = the file) | `{"hrCandidateId": "..."}`. Must be idempotent on `payload.applicationRef`: a repeat returns the same id, never a duplicate |
| `GET /integration/status-changes?since=<ISO time>` | list of `{"applicationRef", "hrStatus", "changedAt"}` |

Payload of an application: `{applicationRef, source:"Candidate Applied", jobId, appliedAt, candidate:{candidateRef, fullName, email, mobile},
answers:{totalExperience, noticePeriod, currentCtc, expectedCtc, reasonForChange, competingOffers, currentLocation}, resume:{fileName, type}}`.
HR statuses understood: New, On Hold, Shortlisted, Interview Scheduled, Selected, Rejected, Not Selected (anything else is ignored).

Known facts about the existing HireSCreen code that the HR side must handle: it has no "Interview Scheduled" status, job create/edit lives only in the
browser (no `POST/PUT /api/jobs`), no endpoint requires login, CORS is `*`, and resumes are stored in a public folder by original file name.
Do not copy that behaviour for candidate resumes: store them privately under random names.

---------------------------------------------------------------------

## 5. Status of the work
- DONE: accounts (sign up / verify email / sign in / forgot + reset password API), job board, applications, application + status emails, signed HR client, status sync, HR simulator.
- NOT DONE: the patch to the real HireSCreen (the 3 endpoints above + persistence), the forgot-password / reset-password screens in the front end (backend endpoints exist), real SMTP
  (a test from one machine failed with "Connection unexpectedly closed", likely network or antivirus; emails print in the terminal meanwhile), deployment.
- Before going live: `APP_ENV=production` (needs a 32+ char `SECRET_KEY` and `SMTP_HOST`), HTTPS, PostgreSQL via `DATABASE_URL`, private storage for resumes, and rotate the Clerk secret
  that was in `HireSCreen/.env`.

## Never put these in a zip or Git
`.env` files, `.venv`, `node_modules`, `storage/`, `candidate.db`, `hr-simulator/data/state.json`, `hr-simulator/data/resumes/`.

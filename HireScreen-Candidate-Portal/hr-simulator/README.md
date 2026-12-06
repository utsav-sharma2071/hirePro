# HR simulator

A pretend HR system for the candidate portal, so you can demo and test the **whole** flow before the real HR system
(HireScreen) is connected. It has the same three signed endpoints the real HR must offer, and a small web page
where **you play the HR person**.

| Endpoint | What it does |
|---|---|
| `GET /integration/jobs` | Jobs the portal may show (only safe fields: no pay range, match scores, applicant counts) |
| `POST /integration/applications` | Receives an application + resume. Repeating the same `applicationRef` never makes a duplicate |
| `GET /integration/status-changes?since=...` | Status changes the portal pulls and turns into emails |
| `http://localhost:8002/` | **Control page**: change an application's status, open/close jobs, add a job |

Every `/integration/...` call must be signed with the shared secret (5 minute window, each request usable only once),
exactly like the real HR will check. The HR review APIs and control page require a separate `HR_ADMIN_KEY`.
Run the simulator and review screen **only on your own computer**; they are not production authentication.

## 1. One-time setup (PowerShell)

```powershell
Set-Location .\hr-simulator
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Generate a second, different key for the HR screen:
```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Put the first secret in **two** places (it must be identical):

1. `hr-simulator\.env` → `HR_SHARED_SECRET=<the secret>`
2. `candidate-backend\.env` → add these lines:

```
HR_BASE_URL=http://localhost:8002
HR_SHARED_SECRET=<the same secret>
```

Put the second key in `hr-simulator\.env` as `HR_ADMIN_KEY=<the key>`. The review screen asks for this key when you sign in.

## 2. Check it works, then run it

```powershell
pytest
uvicorn simulator:get_app --factory --host 127.0.0.1 --port 8002
```

(`--factory` is needed: it lets the simulator read your secret when it starts.)
Leave this window open. Open http://localhost:8002/ to see the control page.

## 3. Run the HR review screen (another PowerShell window)

Use Node.js `^20.19.0` or `>=22.12.0`.

```powershell
Set-Location ..\hr-review
npm install
npm run dev
```

Open **http://localhost:3001** and sign in with `HR_ADMIN_KEY` from `hr-simulator\.env`.
The screen lists applications, candidate details and answers, provides a protected resume download, and updates HR status.
Those status changes flow back to the candidate portal on its next status sync.

## 4. Run the candidate backend against it (another PowerShell window)

```powershell
Set-Location ..\candidate-backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --port 8001
```

On start it prints `Job sync done` with the jobs it got from the simulator. If you see `HR not available` check that the
simulator is running and that both `HR_SHARED_SECRET` values are identical.

## 5. Demo script

1. Sign up on the portal, verify (link is printed in the backend terminal), sign in.
2. Open a job and apply with a PDF resume. The backend terminal prints "We received your application".
   Within about 30 seconds the application appears on the simulator control page with status **New**
   (the backend retries delivery every 30 s, and straight away after you apply).
3. Within about a minute the portal pulls **New** and the candidate sees **Under review** (+ an email in the terminal).
   To not wait, run: `curl.exe -X POST http://localhost:8001/admin/sync-statuses -H "X-Admin-Key: <your SYNC_ADMIN_KEY>"`
4. On the control page set the application to **Shortlisted**, then **Interview Scheduled**, then **Selected** (or **Rejected**).
   Each change shows up in *My Applications* and sends one email.
5. Close a job on the control page (**Closed**). After the next job sync (`POST /jobs/sync`, or within 5 minutes)
   it disappears from the job board, but a candidate who already applied still sees their application.

The admin key is sent only to the local simulator API and is kept in the current browser tab's session storage.
Do not expose either local app to the internet or use this key as production authentication.

## Files

- `simulator.py`: the app. `hs_signing.py`: the signature check (identical to `candidate-backend/app/hr_signing.py`; the real HR gets a copy too).
- `data/sample_jobs.json`: the starting jobs. `data/state.json`: everything that happens afterwards (delete it to start fresh).
- `data/resumes/`: received resumes (random file names).

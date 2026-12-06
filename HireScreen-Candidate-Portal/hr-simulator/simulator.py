"""A pretend HR system, for demos and testing before the real HR system is connected.

It offers the same 3 signed endpoints the real HR must offer:
    GET  /integration/jobs
    POST /integration/applications        (multipart: `payload` JSON + `resume` file)
    GET  /integration/status-changes?since=...
and it checks signatures exactly like the real thing (shared secret, 5 minute window, no replays).

Plus a small control page at http://localhost:8002/ where YOU play the HR person: change an application's status,
open or close jobs, add a job. Everything is kept in data/state.json.
The control page has no password: only run this on your own computer (the run command binds to 127.0.0.1).
"""
import base64
import hashlib
import hmac
import io
import json
import os
import re
import secrets
import tempfile
import threading
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timedelta, timezone
from email import policy
from email.parser import BytesParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import urllib.parse
from urllib.parse import parse_qs

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response

from hs_signing import NonceCache, SignatureError, verify_request
from scoring import BENCHMARK_SCORE, compute_match_score, extract_candidate_profile_from_resume, parse_jd_document

HERE = Path(__file__).resolve().parent
HR_STATUSES = ["New", "On Hold", "Shortlisted", "Interview Scheduled", "Selected", "Rejected", "Not Selected"]
NON_INTERVIEWABLE_STATUSES = {"Rejected", "Not Selected"}
INTERVIEW_ELIGIBLE_STATUSES = {"Shortlisted", "Interview Scheduled"}
JOB_STATUSES = ["Open", "Closed", "On Hold", "Draft"]
EMPLOYMENT_TYPES = ["Full-time", "Part-time", "Contract", "Internship"]
INTERVIEW_STATUSES = ["Scheduled", "Completed", "Not Taken", "Cancelled"]
INTERVIEW_RECOMMENDATIONS = ["Strong Hire", "Hire", "Hold", "No Hire"]
NOT_TAKEN_REASONS = [
    "Candidate No-Show",
    "Interviewer Unavailable",
    "Technical Issue",
    "Candidate Requested Reschedule",
    "Role Put On Hold",
    "Other",
]
SAFE_JOB_FIELDS = (  # the ONLY job fields that ever leave HR; pay range, match scores, counts etc. stay inside
    "id", "title", "department", "location", "locationShort", "experience", "skills", "description", "education",
    "status", "acceptingCandidates", "createdDate", "employmentType",
)
HR_JOB_FIELDS = SAFE_JOB_FIELDS + ("openings", "targetCTC", "noticePeriod", "priority")
MAX_BODY = 10 * 1024 * 1024
_REF_RE = re.compile(r"^[A-Za-z0-9\-]{1,40}$")


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(value: str) -> Optional[datetime]:
    text = (value or "").strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        return None
    return moment.astimezone(timezone.utc).replace(tzinfo=None) if moment.tzinfo else moment


def read_env_file(path: Path) -> Dict[str, str]:
    values: Dict[str, str] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def _clean_skills(raw: Any) -> List[str]:
    if isinstance(raw, str):
        items = [part.strip() for part in raw.split(",")]
    elif isinstance(raw, list):
        items = [str(part).strip() for part in raw]
    else:
        return []
    seen, out = set(), []
    for item in items:
        tag = item[:40]
        if tag and tag.lower() not in seen:
            seen.add(tag.lower())
            out.append(tag)
    return out[:20]


def _refresh_google_access_token(env: Dict[str, str]) -> Optional[str]:
    direct = env.get("GOOGLE_CALENDAR_ACCESS_TOKEN", "").strip()
    if direct:
        return direct
    client_id = env.get("GOOGLE_OAUTH_CLIENT_ID", "").strip()
    client_secret = env.get("GOOGLE_OAUTH_CLIENT_SECRET", "").strip()
    refresh_token = env.get("GOOGLE_OAUTH_REFRESH_TOKEN", "").strip()
    if not (client_id and client_secret and refresh_token):
        return None
    data = urllib.parse.urlencode({
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "grant_type": "refresh_token",
    }).encode("utf-8")
    req = urllib.request.Request("https://oauth2.googleapis.com/token", data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            return json.loads(resp.read().decode("utf-8")).get("access_token")
    except Exception:
        return None


def _create_google_meet_via_calendar(
    env: Dict[str, str],
    *,
    summary: str,
    date_str: str,
    time_str: str,
    attendees: List[str],
) -> Optional[str]:
    token = _refresh_google_access_token(env)
    if not token:
        return None
    try:
        start_dt = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %I:%M %p")
    except ValueError:
        start_dt = datetime.now()
    end_dt = start_dt + timedelta(minutes=45)
    body = {
        "summary": summary[:150],
        "start": {"dateTime": start_dt.strftime("%Y-%m-%dT%H:%M:%S"), "timeZone": env.get("GOOGLE_CALENDAR_TIMEZONE", "Asia/Kolkata")},
        "end": {"dateTime": end_dt.strftime("%Y-%m-%dT%H:%M:%S"), "timeZone": env.get("GOOGLE_CALENDAR_TIMEZONE", "Asia/Kolkata")},
        "attendees": [
            {"email": email}
            for email in attendees
            if email and not email.lower().endswith(("@example.com", ".example", ".local", ".test"))
        ],
        "conferenceData": {
            "createRequest": {
                "requestId": secrets.token_hex(8),
                "conferenceSolutionKey": {"type": "hangoutsMeet"},
            }
        },
    }
    req = urllib.request.Request(
        "https://www.googleapis.com/calendar/v3/calendars/primary/events?conferenceDataVersion=1",
        data=json.dumps(body).encode("utf-8"),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            created = json.loads(resp.read().decode("utf-8"))
        return created.get("hangoutLink") or None
    except Exception:
        return None


def _generate_meeting_link(platform: str) -> str:
    """Generates a fallback Google Meet / Zoom formatted URL when no URL or Calendar API token is provided."""
    if platform == "Zoom":
        meeting_num = int.from_bytes(secrets.token_bytes(5), "big") % 90_000_000_000 + 10_000_000_000
        return f"https://zoom.us/j/{meeting_num}"
    alphabet = "abcdefghijkmnpqrstuvwxyz"
    part = lambda n: "".join(secrets.choice(alphabet) for _ in range(n))
    return f"https://meet.google.com/{part(3)}-{part(4)}-{part(3)}"


def _normalize_meeting_link(
    raw_link: str,
    platform: str,
    *,
    env: Optional[Dict[str, str]] = None,
    summary: str = "",
    date_str: str = "",
    time_str: str = "",
    attendees: Optional[List[str]] = None,
) -> Tuple[str, bool]:
    cleaned = raw_link.strip()[:300]
    if cleaned:
        if not cleaned.lower().startswith(("http://", "https://")) and "." in cleaned:
            cleaned = f"https://{cleaned}"
        return cleaned, False
    if platform == "Google Meet" and env:
        real_meet = _create_google_meet_via_calendar(
            env,
            summary=summary or "HireScreen Interview",
            date_str=date_str,
            time_str=time_str,
            attendees=attendees or [],
        )
        if real_meet:
            return real_meet, True
    if platform in ("Google Meet", "Zoom"):
        return _generate_meeting_link(platform), True
    return "", False


def _merge_bcc_emails(*values: Any) -> str:
    seen = set()
    ordered: List[str] = []
    for raw in values:
        parts = raw if isinstance(raw, list) else str(raw or "").replace(";", ",").split(",")
        for part in parts:
            addr = str(part or "").strip()
            if "@" not in addr or "." not in addr.split("@", 1)[-1]:
                continue
            key = addr.lower()
            if key not in seen:
                seen.add(key)
                ordered.append(addr[:120])
    return ", ".join(ordered)[:500]


def _build_job_record(body: Dict[str, Any], job_id: str, existing: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    title = str(body.get("title", existing.get("title", "") if existing else "")).strip()[:150]
    location = str(body.get("location", existing.get("location", "Remote") if existing else "Remote")).strip()[:150] or "Remote"
    location_short = str(body.get("locationShort", existing.get("locationShort", "") if existing else "")).strip()[:80] or location
    status = str(body.get("status", existing.get("status", "Open") if existing else "Open")).strip()
    if status not in JOB_STATUSES:
        status = "Open"
    emp_type = str(body.get("employmentType", existing.get("employmentType", "Full-time") if existing else "Full-time")).strip()
    if emp_type not in EMPLOYMENT_TYPES:
        emp_type = "Full-time"
    skills = _clean_skills(body["skills"]) if "skills" in body else (existing.get("skills", []) if existing else [])
    base = dict(existing) if existing else {}
    try:
        openings = max(1, min(100, int(body.get("openings", base.get("openings", 1)))))
    except (TypeError, ValueError):
        openings = 1
    base.update({
        "id": job_id,
        "code": job_id,
        "title": title,
        "department": str(body.get("department", base.get("department", "General"))).strip()[:100] or "General",
        "location": location,
        "locationShort": location_short,
        "experience": str(body.get("experience", base.get("experience", "2 - 4 Years"))).strip()[:50] or "2 - 4 Years",
        "skills": skills,
        "description": str(body.get("description", base.get("description", "Added from the HR portal."))).strip()[:5000],
        "education": str(body.get("education", base.get("education", "Bachelor's Degree or equivalent"))).strip()[:300] or "Any degree",
        "status": status,
        "acceptingCandidates": status == "Open",
        "createdDate": base.get("createdDate") or datetime.now().strftime("%d %b %Y"),
        "employmentType": emp_type,
        "openings": openings,
        "targetCTC": str(body.get("targetCTC", base.get("targetCTC", "Competitive"))).strip()[:80] or "Competitive",
        "noticePeriod": str(body.get("noticePeriod", base.get("noticePeriod", "Max 30 Days"))).strip()[:60] or "Max 30 Days",
        "priority": str(body.get("priority", base.get("priority", "Standard"))).strip()[:40] or "Standard",
    })
    return base


def _job_counts(applications: Dict[str, Any], job_id: str) -> Dict[str, Any]:
    matching = [a for a in applications.values() if str(a.get("jobId", "")) == str(job_id)]
    scores = [int(a["matchScore"]) for a in matching if isinstance(a.get("matchScore"), (int, float))]
    return {
        "applicantCount": len(matching),
        "newCount": sum(1 for a in matching if a.get("hrStatus") == "New"),
        "shortlistedCount": sum(1 for a in matching if a.get("hrStatus") == "Shortlisted"),
        "interviewCount": sum(1 for a in matching if a.get("hrStatus") == "Interview Scheduled"),
        "selectedCount": sum(1 for a in matching if a.get("hrStatus") == "Selected"),
        "avgMatch": round(sum(scores) / len(scores)) if scores else None,
    }


def _candidate_admin_request(url: str, admin_key: str, method: str = "POST", timeout: float = 15.0) -> Dict[str, Any]:
    req = urllib.request.Request(
        url,
        data=b"" if method == "POST" else None,
        headers={"X-Admin-Key": admin_key, "Accept": "application/json"},
        method=method,
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        body = exc.read(1000).decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code}: {body}") from exc
    except Exception as exc:
        raise RuntimeError(str(exc)) from exc


def _post_candidate_sync(url: str, admin_key: str, timeout: float = 15.0) -> Dict[str, Any]:
    return _candidate_admin_request(url, admin_key, method="POST", timeout=timeout)


def _probe_candidate_health(base_url: str, timeout: float = 2.0) -> bool:
    if not base_url:
        return False
    req = urllib.request.Request(f"{base_url.rstrip('/')}/health", method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status == 200
    except Exception:
        return False


def _hash_password(password: str, salt: Optional[str] = None) -> str:
    salt = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"{salt}${dk.hex()}"


def _verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, hex_digest = stored_hash.split("$", 1)
    except ValueError:
        return False
    expected = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
    return hmac.compare_digest(expected, hex_digest)


def _issue_hr_token(secret: str, user: Dict[str, Any], ttl_seconds: int = 28800) -> str:
    payload = {
        "uid": user["id"],
        "email": user["email"],
        "name": user["name"],
        "role": user["role"],
        "title": user.get("title", ""),
        "exp": int(datetime.now(timezone.utc).timestamp()) + ttl_seconds,
    }
    raw = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode("utf-8")).decode("ascii")
    sig = hmac.new(secret.encode("utf-8"), raw.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{raw}.{sig}"


def _verify_hr_token(secret: str, token: str) -> Optional[Dict[str, Any]]:
    try:
        raw, sig = token.split(".", 1)
        expected = hmac.new(secret.encode("utf-8"), raw.encode("ascii"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        payload = json.loads(base64.urlsafe_b64decode(raw.encode("ascii")).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(datetime.now(timezone.utc).timestamp()):
            return None
        return payload
    except Exception:
        return None


def _norm_email(value: Any) -> str:
    return str(value or "").strip().lower()


def _norm_phone(value: Any) -> str:
    digits = re.sub(r"\D", "", str(value or ""))
    return digits[-10:] if len(digits) >= 10 else digits


def _mask_pan(pan: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9]", "", str(pan or "")).upper()
    if len(clean) != 10:
        return ""
    return f"{clean[:3]}****{clean[7:]}"


class Store:
    """All simulator data in Neon PostgreSQL (when DATABASE_URL is set) or a local JSON file, saved after every change."""

    def __init__(self, state_path: Path, jobs_seed: Path, resume_dir: Path, db_url: str = ""):
        self.path, self.resume_dir = state_path, resume_dir
        self.db_url = self._normalize_db_url(db_url)
        self.lock = threading.RLock()
        if self.db_url:
            self._init_pg()
            loaded = self._load_pg_state()
            if loaded is not None:
                self.data = loaded
            else:
                self.data = self._default_data(jobs_seed, fallback_path=state_path)
                self.save()
        elif state_path.exists():
            self.data = json.loads(state_path.read_text(encoding="utf-8"))
        else:
            self.data = self._default_data(jobs_seed)
            self.save()
        self.data.setdefault("candidates", {})
        self.data.setdefault("mergeQueue", [])
        self.data.setdefault("interviews", {})
        self.data.setdefault("activity", [])
        self.data.setdefault("emailLog", [])
        self.data.setdefault("users", [])
        self.data.setdefault("next_interview", 1)
        self.data.setdefault("next_golden", 1001)

    @staticmethod
    def _normalize_db_url(url: str) -> str:
        raw = (url or "").strip()
        if raw.startswith("postgresql+psycopg://"):
            return "postgresql://" + raw[len("postgresql+psycopg://"):]
        if raw.startswith("postgres://"):
            return "postgresql://" + raw[len("postgres://"):]
        return raw if raw.startswith("postgresql://") else ""

    @staticmethod
    def _default_data(jobs_seed: Path, fallback_path: Optional[Path] = None) -> Dict[str, Any]:
        if fallback_path is not None and fallback_path.exists():
            try:
                return json.loads(fallback_path.read_text(encoding="utf-8"))
            except Exception:
                pass
        jobs = json.loads(jobs_seed.read_text(encoding="utf-8")) if jobs_seed.exists() else []
        return {
            "jobs": jobs,
            "applications": {},
            "candidates": {},
            "mergeQueue": [],
            "interviews": {},
            "activity": [],
            "emailLog": [],
            "users": [],
            "next_candidate": 1001,
            "next_job": 901,
            "next_interview": 1,
            "next_golden": 1001,
        }

    def _pg_connect(self):
        import psycopg
        return psycopg.connect(self.db_url, autocommit=True)

    def _init_pg(self) -> None:
        with self._pg_connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS hr_simulator_state (
                    id INTEGER PRIMARY KEY,
                    data JSONB NOT NULL,
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS hr_simulator_resumes (
                    stored_name TEXT PRIMARY KEY,
                    content BYTEA NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
                """
            )

    def _load_pg_state(self) -> Optional[Dict[str, Any]]:
        with self._pg_connect() as conn:
            row = conn.execute("SELECT data FROM hr_simulator_state WHERE id = 1").fetchone()
            if row and isinstance(row[0], dict):
                return row[0]
            if row and isinstance(row[0], str):
                return json.loads(row[0])
        return None

    def save(self) -> None:
        if self.db_url:
            payload = json.dumps(self.data, ensure_ascii=False)
            with self._pg_connect() as conn:
                conn.execute(
                    """
                    INSERT INTO hr_simulator_state (id, data, updated_at)
                    VALUES (1, %s::jsonb, NOW())
                    ON CONFLICT (id) DO UPDATE
                    SET data = EXCLUDED.data, updated_at = NOW()
                    """,
                    (payload,),
                )
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(self.data, handle, indent=2, ensure_ascii=False)
        os.replace(tmp, self.path)

    def save_resume_bytes(self, stored_name: str, data: bytes) -> None:
        if self.db_url:
            with self._pg_connect() as conn:
                conn.execute(
                    """
                    INSERT INTO hr_simulator_resumes (stored_name, content)
                    VALUES (%s, %s)
                    ON CONFLICT (stored_name) DO UPDATE SET content = EXCLUDED.content
                    """,
                    (stored_name, data),
                )
        try:
            self.resume_dir.mkdir(parents=True, exist_ok=True)
            (self.resume_dir / stored_name).write_bytes(data)
        except OSError:
            if not self.db_url:
                raise

    def load_resume_bytes(self, stored_name: str) -> Optional[bytes]:
        if not re.fullmatch(r"[0-9a-f]{32}\.(?:pdf|docx)", stored_name or ""):
            return None
        local_path = self.resume_dir / stored_name
        if local_path.is_file():
            try:
                return local_path.read_bytes()
            except OSError:
                pass
        if self.db_url:
            with self._pg_connect() as conn:
                row = conn.execute(
                    "SELECT content FROM hr_simulator_resumes WHERE stored_name = %s",
                    (stored_name,),
                ).fetchone()
                if row and row[0] is not None:
                    return bytes(row[0])
        return None

    def job(self, job_id: str) -> Optional[dict]:
        return next((j for j in self.data["jobs"] if str(j.get("id")) == str(job_id)), None)


def create_app(
    secret: Optional[str] = None,
    state_path: Optional[Path] = None,
    jobs_seed: Optional[Path] = None,
    admin_key: Optional[str] = None,
) -> FastAPI:
    env = {**read_env_file(HERE / ".env"), **os.environ}
    secret = secret if secret is not None else env.get("HR_SHARED_SECRET", "").strip()
    admin_key = admin_key if admin_key is not None else env.get("HR_ADMIN_KEY", "").strip()
    candidate_backend_url = env.get("CANDIDATE_BACKEND_URL", "").strip().rstrip("/")
    sync_admin_key = env.get("SYNC_ADMIN_KEY", "").strip()
    candidate_portal_url = env.get("CANDIDATE_PORTAL_URL", "http://localhost:5173").strip() or "http://localhost:5173"
    demo_password = env.get("HR_DEMO_PASSWORD", "HireScreen@123").strip() or "HireScreen@123"
    groq_api_key = env.get("GROQ_API_KEY", "").strip()
    groq_model = env.get("GROQ_MODEL", "").strip()
    if len(secret) < 16:
        raise SystemExit("HR_SHARED_SECRET is missing or too short (min 16 characters). Copy .env.example to .env and set it "
                         "to the same value as in the candidate backend's .env.")
    neon_env = read_env_file(HERE.parent / ".env.local")
    db_url = "" if state_path is not None else (env.get("DATABASE_URL") or neon_env.get("DATABASE_URL") or "").strip()
    store = Store(
        state_path or HERE / "data" / "state.json",
        jobs_seed or HERE / "data" / "sample_jobs.json",
        (state_path.parent if state_path else HERE / "data") / "resumes",
        db_url=db_url,
    )
    with store.lock:
        if not store.data.get("users"):
            store.data["users"] = [
                {
                    "id": "usr-hr-1",
                    "email": "hr@hirescreen.local",
                    "name": "Rishabh Sharma",
                    "title": "Senior Talent Acquisition Lead",
                    "role": "hr",
                    "passwordHash": _hash_password(demo_password),
                },
                {
                    "id": "usr-int-1",
                    "email": "interviewer@hirescreen.local",
                    "name": "Ananya Rao",
                    "title": "Engineering Panel Interviewer",
                    "role": "interviewer",
                    "passwordHash": _hash_password(demo_password),
                },
            ]
            store.save()
    nonces = NonceCache()
    app = FastAPI(title="HireScreen HR simulator", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.store = store
    cors_origins = [
        "http://localhost:3001",
        "http://127.0.0.1:3001",
        "https://hr-review-sable.vercel.app",
    ]
    for extra in (env.get("HR_REVIEW_URL", ""), *env.get("CORS_ORIGINS", "").split(",")):
        origin = extra.strip().rstrip("/")
        if origin and origin not in cors_origins:
            cors_origins.append(origin)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_origin_regex=r"https://hr-review-[a-z0-9-]+-dashingcluster\.vercel\.app",
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"],
        allow_headers=["Content-Type", "X-HR-Admin-Key", "Authorization"],
    )

    def _record_activity(kind: str, title: str, detail: str, ref: Optional[str] = None, actor: str = "") -> None:
        events = store.data.setdefault("activity", [])
        events.insert(0, {
            "id": secrets.token_hex(6),
            "kind": kind,
            "title": title[:160],
            "detail": detail[:300],
            "ref": ref,
            "actor": actor[:80] if actor else "",
            "createdAt": now_iso(),
        })
        del events[100:]

    def _record_email_event(kind: str, to_email: str, subject: str, ref: str, status: str = "Queued for Candidate Sync") -> None:
        logs = store.data.setdefault("emailLog", [])
        logs.insert(0, {
            "id": secrets.token_hex(6),
            "kind": kind,
            "to": to_email,
            "subject": subject[:160],
            "ref": ref,
            "status": status,
            "createdAt": now_iso(),
        })
        del logs[100:]

    def _find_candidate_match(candidate: Dict[str, Any], pan: str = "") -> Tuple[Optional[str], Optional[Dict[str, Any]], str]:
        c_email = _norm_email(candidate.get("email"))
        c_phone = _norm_phone(candidate.get("mobile"))
        c_name = str(candidate.get("fullName") or "").strip().lower()
        c_pan = re.sub(r"[^A-Za-z0-9]", "", pan or "").upper()
        for existing in store.data["candidates"].values():
            if c_pan and existing.get("pan") and c_pan == existing.get("pan"):
                return "exact", existing, "Matched by PAN"
            if c_email and c_email == _norm_email(existing.get("email")):
                return "exact", existing, "Matched by email"
            ex_phone = _norm_phone(existing.get("mobile"))
            ex_name = str(existing.get("fullName") or "").strip().lower()
            if c_phone and ex_phone and c_phone == ex_phone:
                if c_name and ex_name and (c_name == ex_name or c_name.split()[0] == ex_name.split()[0]):
                    return "exact", existing, "Matched by mobile & name"
                return "uncertain", existing, "Same mobile number with different email/name"
            if c_name and ex_name and c_name == ex_name:
                return "uncertain", existing, "Same full name with different contact details"
        return None, None, ""

    def _create_golden_record(application: Dict[str, Any], pan: str = "") -> Dict[str, Any]:
        cand = application.get("candidate") if isinstance(application.get("candidate"), dict) else {}
        gid = f"HR-CAN-{store.data['next_golden']}"
        store.data["next_golden"] += 1
        record = {
            "id": gid,
            "fullName": cand.get("fullName", ""),
            "email": cand.get("email", ""),
            "mobile": cand.get("mobile", ""),
            "pan": re.sub(r"[^A-Za-z0-9]", "", pan or "").upper(),
            "latestResumeFile": application.get("resumeFile", ""),
            "latestResumeName": application.get("resumeName", "resume"),
            "resumeHistory": [{
                "applicationRef": application["applicationRef"],
                "jobId": application.get("jobId", ""),
                "resumeFile": application.get("resumeFile", ""),
                "resumeName": application.get("resumeName", "resume"),
                "uploadedAt": application.get("receivedAt", now_iso()),
            }],
            "applicationRefs": [application["applicationRef"]],
            "createdAt": application.get("receivedAt", now_iso()),
            "updatedAt": now_iso(),
        }
        store.data["candidates"][gid] = record
        return record

    def _link_golden_record(application: Dict[str, Any], pan: str = "") -> str:
        cand = application.get("candidate") if isinstance(application.get("candidate"), dict) else {}
        kind, matched, reason = _find_candidate_match(cand, pan)
        if kind == "exact" and matched is not None:
            ref = application["applicationRef"]
            if ref not in matched.setdefault("applicationRefs", []):
                matched["applicationRefs"].append(ref)
            matched["fullName"] = cand.get("fullName") or matched.get("fullName", "")
            matched["email"] = cand.get("email") or matched.get("email", "")
            matched["mobile"] = cand.get("mobile") or matched.get("mobile", "")
            if pan and not matched.get("pan"):
                matched["pan"] = re.sub(r"[^A-Za-z0-9]", "", pan).upper()
            matched["latestResumeFile"] = application.get("resumeFile", matched.get("latestResumeFile", ""))
            matched["latestResumeName"] = application.get("resumeName", matched.get("latestResumeName", ""))
            matched.setdefault("resumeHistory", []).append({
                "applicationRef": ref,
                "jobId": application.get("jobId", ""),
                "resumeFile": application.get("resumeFile", ""),
                "resumeName": application.get("resumeName", "resume"),
                "uploadedAt": application.get("receivedAt", now_iso()),
            })
            matched["updatedAt"] = now_iso()
            application["goldenCandidateId"] = matched["id"]
            _record_activity(
                "golden_record_updated",
                f"Updated Golden Record {matched['id']} for {matched['fullName']}",
                f"{reason} • Latest resume kept ({application.get('resumeName', '')})",
                ref=ref,
            )
            return matched["id"]

        created = _create_golden_record(application, pan)
        application["goldenCandidateId"] = created["id"]
        if kind == "uncertain" and matched is not None:
            store.data.setdefault("mergeQueue", []).insert(0, {
                "id": f"MRG-{secrets.token_hex(4).upper()}",
                "incomingCandidateId": created["id"],
                "existingCandidateId": matched["id"],
                "incomingRef": application["applicationRef"],
                "reason": reason,
                "status": "pending",
                "createdAt": now_iso(),
            })
            _record_activity(
                "merge_flagged",
                f"Potential duplicate flagged for {cand.get('fullName', 'Candidate')}",
                f"{reason} ({created['id']} ↔ {matched['id']})",
                ref=application["applicationRef"],
            )
        return created["id"]

    def _score_application(application: Dict[str, Any]) -> None:
        job = store.job(str(application.get("jobId", ""))) or {}
        stored_name = str(application.get("resumeFile", ""))
        resume_bytes = store.load_resume_bytes(stored_name)
        resume_path = store.resume_dir / stored_name if re.fullmatch(r"[0-9a-f]{32}\.(?:pdf|docx)", stored_name) else None
        scored = compute_match_score(
            application,
            job,
            resume_path,
            groq_api_key=groq_api_key,
            groq_model=groq_model,
            resume_bytes=resume_bytes,
            resume_filename=stored_name,
        )
        application["matchScore"] = scored["matchScore"]
        application["matchDetails"] = scored["matchDetails"]
        if scored.get("detectedPan"):
            gid = application.get("goldenCandidateId")
            if gid and gid in store.data["candidates"] and not store.data["candidates"][gid].get("pan"):
                store.data["candidates"][gid]["pan"] = scored["detectedPan"]

    def _ensure_scores() -> bool:
        changed = False
        for application in store.data["applications"].values():
            if not application.get("goldenCandidateId") or application.get("goldenCandidateId") not in store.data["candidates"]:
                _link_golden_record(application)
                changed = True
            details = application.get("matchDetails")
            if (
                not isinstance(application.get("matchScore"), (int, float))
                or not isinstance(details, dict)
                or "meetsBenchmark" not in details
            ):
                _score_application(application)
                changed = True
        if changed:
            store.save()
        return changed

    def error(status: int, code: str, message: str) -> JSONResponse:
        return JSONResponse({"code": code, "message": message}, status_code=status)

    def require_admin_key(request: Request) -> None:
        if not admin_key:
            raise HTTPException(status_code=503, detail="HR_ADMIN_KEY is not configured.")
        if not secrets.compare_digest(request.headers.get("X-HR-Admin-Key", ""), admin_key):
            raise HTTPException(status_code=401, detail="The HR admin key is missing or incorrect.")

    def require_hr_auth(request: Request) -> Dict[str, Any]:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[len("Bearer "):].strip()
            claims = _verify_hr_token(secret, token)
            if claims is None:
                raise HTTPException(status_code=401, detail="Your HR session has expired. Please sign in again.")
            request.state.hr_user = claims
            return claims
        require_admin_key(request)
        user = {"uid": "admin", "email": "admin@hirescreen.local", "name": "HR Admin", "title": "Admin Key Session", "role": "hr"}
        request.state.hr_user = user
        return user

    def require_hr_role(user: Dict[str, Any] = Depends(require_hr_auth)) -> Dict[str, Any]:
        if user.get("role") != "hr":
            raise HTTPException(status_code=403, detail="This action requires HR role permissions.")
        return user

    def check_signature(request: Request, body: bytes) -> Optional[JSONResponse]:
        raw_path = request.scope.get("raw_path")
        path = raw_path.decode("latin-1") if raw_path else request.url.path
        query = request.scope.get("query_string", b"").decode("latin-1")
        try:
            verify_request(secret, request.headers, request.method, path + ("?" + query if query else ""), body, nonces)
        except SignatureError as exc:
            return error(401, "BAD_SIGNATURE", f"Request is not properly signed ({exc.reason}).")
        return None

    # ---------------- the 3 signed endpoints ----------------

    @app.get("/integration/jobs")
    async def integration_jobs(request: Request):
        if (failure := check_signature(request, b"")) is not None:
            return failure
        with store.lock:
            jobs = [{k: job.get(k) for k in SAFE_JOB_FIELDS if k in job} for job in store.data["jobs"]]
        for job in jobs:
            job.setdefault("employmentType", "Full-time")
        return jobs

    @app.post("/integration/applications")
    async def integration_applications(request: Request):
        body = await request.body()
        if len(body) > MAX_BODY:
            return error(413, "TOO_LARGE", "Request is too large.")
        if (failure := check_signature(request, body)) is not None:
            return failure
        try:
            message = BytesParser(policy=policy.default).parsebytes(
                b"Content-Type: " + request.headers.get("content-type", "").encode("latin-1") + b"\r\n\r\n" + body
            )
            parts = {part.get_param("name", header="content-disposition"): part for part in message.iter_parts()}
            payload = json.loads(parts["payload"].get_content())
            resume = parts["resume"]
            resume_bytes = resume.get_content()
            if not isinstance(resume_bytes, bytes):
                resume_bytes = str(resume_bytes).encode("utf-8")
        except Exception:
            return error(400, "BAD_REQUEST", "Expected a multipart body with a `payload` JSON part and a `resume` file part.")
        ref = payload.get("applicationRef") if isinstance(payload, dict) else None
        if not isinstance(ref, str) or not _REF_RE.match(ref):
            return error(400, "BAD_REQUEST", "applicationRef is missing or invalid.")
        candidate = payload.get("candidate") if isinstance(payload.get("candidate"), dict) else {}
        if not candidate.get("email") or not candidate.get("fullName"):
            return error(400, "BAD_REQUEST", "candidate.fullName and candidate.email are required.")
        with store.lock:
            existing = store.data["applications"].get(ref)
            if existing:  # a retry of something we already have: same answer, no duplicate
                return {"hrCandidateId": existing["hrCandidateId"]}
            if store.job(payload.get("jobId")) is None:
                return error(404, "JOB_NOT_FOUND", "No such job.")
            resume_info = payload.get("resume") if isinstance(payload.get("resume"), dict) else {}
            suffix = ".docx" if resume_info.get("type") == "docx" else ".pdf"
            stored = secrets.token_hex(16) + suffix  # random name, never the candidate's file name
            store.save_resume_bytes(stored, resume_bytes)
            hr_id = f"SIM-{store.data['next_candidate']}"
            store.data["next_candidate"] += 1
            now = now_iso()
            store.data["applications"][ref] = {
                "applicationRef": ref, "hrCandidateId": hr_id, "jobId": payload.get("jobId"), "candidate": candidate,
                "answers": payload.get("answers") or {}, "appliedAt": payload.get("appliedAt"),
                "resumeFile": stored, "resumeName": (resume.get_filename() or "resume")[:120],
                "hrStatus": "New", "receivedAt": now, "statusChangedAt": now,
                "notes": [],
                "statusHistory": [{"hrStatus": "New", "changedAt": now, "note": "Application received from candidate portal."}],
            }
            _link_golden_record(store.data["applications"][ref], pan=str(candidate.get("pan", "")))
            _score_application(store.data["applications"][ref])
            job_obj = store.job(str(payload.get("jobId", ""))) or {}
            _record_activity(
                "application_received",
                f"{candidate.get('fullName', 'Candidate')} applied via Candidate Portal",
                f"{job_obj.get('title') or payload.get('jobId')} • Match {store.data['applications'][ref]['matchScore']}%",
                ref=ref,
            )
            _record_email_event(
                "Application Received",
                candidate.get("email", ""),
                f"Application received: {job_obj.get('title') or payload.get('jobId')}",
                ref=ref,
                status="Sent by Candidate Portal",
            )
            store.save()
            return {"hrCandidateId": hr_id}

    @app.get("/integration/status-changes")
    async def integration_status_changes(request: Request):
        if (failure := check_signature(request, b"")) is not None:
            return failure
        since_text = (parse_qs(request.scope.get("query_string", b"").decode("latin-1")).get("since") or [""])[0]
        since = parse_iso(since_text) if since_text else None
        if since_text and since is None:
            return error(400, "BAD_REQUEST", "since must be an ISO time like 2026-11-30T10:00:00Z.")
        with store.lock:
            changes = []
            for a in store.data["applications"].values():
                if since is not None and (parse_iso(a["statusChangedAt"]) or datetime.min) < since:
                    continue
                entry: Dict[str, Any] = {
                    "applicationRef": a["applicationRef"],
                    "hrStatus": a["hrStatus"],
                    "changedAt": a["statusChangedAt"],
                }
                if a["hrStatus"] == "Interview Scheduled":
                    latest_iv = None
                    latest_id = a.get("latestInterviewId")
                    if latest_id and latest_id in store.data["interviews"]:
                        cand_iv = store.data["interviews"][latest_id]
                        if cand_iv.get("status") == "Scheduled":
                            latest_iv = cand_iv
                    if latest_iv is None:
                        matching_ivs = [
                            iv for iv in store.data["interviews"].values()
                            if iv.get("applicationRef") == a["applicationRef"] and iv.get("status") == "Scheduled"
                        ]
                        if matching_ivs:
                            matching_ivs.sort(key=lambda iv: iv.get("createdAt", ""), reverse=True)
                            latest_iv = matching_ivs[0]
                    if latest_iv is not None:
                        entry["interviewDetails"] = {
                            "interviewId": latest_iv.get("id", ""),
                            "round": latest_iv.get("round", ""),
                            "date": latest_iv.get("date", ""),
                            "time": latest_iv.get("time", ""),
                            "duration": latest_iv.get("duration", ""),
                            "platform": latest_iv.get("platform", ""),
                            "meetingLink": latest_iv.get("meetingLink", ""),
                            "interviewerName": latest_iv.get("interviewerName", ""),
                            "interviewerEmail": latest_iv.get("interviewerEmail", ""),
                            "bccEmails": latest_iv.get("bccEmails") or latest_iv.get("interviewerEmail", ""),
                            "focusAreas": latest_iv.get("focusAreas", ""),
                        }
                changes.append(entry)
        return sorted(changes, key=lambda c: c["changedAt"])

    # ---------------- control page & HR portal APIs ----------------

    @app.post("/hr-admin/auth/login")
    async def hr_admin_login(request: Request):
        body = await request.json()
        email = _norm_email(body.get("email")) if isinstance(body, dict) else ""
        password = str(body.get("password", "")) if isinstance(body, dict) else ""
        if not email or not password:
            return error(400, "BAD_REQUEST", "Email and password are required.")
        with store.lock:
            user = next((u for u in store.data.get("users", []) if _norm_email(u.get("email")) == email), None)
        if user is None or not _verify_password(password, user.get("passwordHash", "")):
            return error(401, "INVALID_CREDENTIALS", "Invalid HR email or password.")
        token = _issue_hr_token(secret, user)
        return {
            "token": token,
            "user": {"id": user["id"], "email": user["email"], "name": user["name"], "title": user.get("title", ""), "role": user["role"]},
        }

    @app.get("/hr-admin/auth/me")
    async def hr_admin_me(user: Dict[str, Any] = Depends(require_hr_auth)):
        return {"user": user}

    def _update_application_status(ref: str, status: str, note: str = "", changed_by: str = "HR Reviewer") -> Optional[dict]:
        with store.lock:
            application = store.data["applications"].get(ref)
            if application is None:
                return None
            now = now_iso()
            history = application.setdefault(
                "statusHistory",
                [{"hrStatus": application.get("hrStatus", "New"), "changedAt": application.get("receivedAt", now), "note": "Initial status", "changedBy": "System"}],
            )
            application["hrStatus"] = status
            application["statusChangedAt"] = now
            history.append({"hrStatus": status, "changedAt": now, "note": note.strip()[:500], "changedBy": changed_by})
            cand = application.get("candidate") or {}
            name = cand.get("fullName") or ref
            _record_activity("status_changed", f"{name} moved to {status}", f"{ref} ({application.get('jobId', '')}) by {changed_by}", ref=ref, actor=changed_by)
            if status in ("Shortlisted", "Interview Scheduled", "Selected", "Not Selected", "Rejected"):
                _record_email_event(
                    f"Status: {status}",
                    cand.get("email", ""),
                    f"Application update ({status}) for {application.get('jobId', '')}",
                    ref=ref,
                    status="Pending Candidate Sync",
                )
            store.save()
            return {"applicationRef": ref, "hrStatus": status, "statusChangedAt": now, "changedBy": changed_by}

    @app.get("/hr-admin/applications")
    async def hr_admin_applications(user: Dict[str, Any] = Depends(require_hr_auth)):
        with store.lock:
            _ensure_scores()
            pending_merges = sum(1 for m in store.data.get("mergeQueue", []) if m.get("status") == "pending")
            items = []
            for application in store.data["applications"].values():
                candidate = application.get("candidate") if isinstance(application.get("candidate"), dict) else {}
                answers = application.get("answers") if isinstance(application.get("answers"), dict) else {}
                job = store.job(str(application.get("jobId", ""))) or {}
                notes = application.get("notes") if isinstance(application.get("notes"), list) else []
                gid = application.get("goldenCandidateId", "")
                golden = store.data["candidates"].get(gid) or {}
                items.append({
                    "applicationRef": application.get("applicationRef", ""),
                    "hrCandidateId": application.get("hrCandidateId", ""),
                    "goldenCandidateId": gid,
                    "goldenAppCount": len(golden.get("applicationRefs", [])) or 1,
                    "jobId": application.get("jobId", ""),
                    "jobTitle": job.get("title", ""),
                    "jobDepartment": job.get("department", ""),
                    "jobLocation": job.get("location", ""),
                    "name": candidate.get("fullName", ""),
                    "email": candidate.get("email", ""),
                    "mobile": candidate.get("mobile", ""),
                    "currentLocation": answers.get("currentLocation", ""),
                    "totalExperience": answers.get("totalExperience", ""),
                    "noticePeriod": answers.get("noticePeriod", ""),
                    "currentCtc": answers.get("currentCtc", ""),
                    "expectedCtc": answers.get("expectedCtc", ""),
                    "hrStatus": application.get("hrStatus", "New"),
                    "matchScore": int(application.get("matchScore", 0)),
                    "matchDetails": application.get("matchDetails") or {},
                    "appliedAt": application.get("appliedAt", ""),
                    "receivedAt": application.get("receivedAt", ""),
                    "statusChangedAt": application.get("statusChangedAt", ""),
                    "resumeName": application.get("resumeName", "resume"),
                    "source": application.get("source", "Candidate Portal"),
                    "notesCount": len(notes),
                })
        items.sort(key=lambda item: item["receivedAt"], reverse=True)
        return {"items": items, "statuses": HR_STATUSES, "benchmarkScore": BENCHMARK_SCORE, "pendingMerges": pending_merges}

    @app.get("/hr-admin/applications/{ref}")
    async def hr_admin_application(ref: str, user: Dict[str, Any] = Depends(require_hr_auth)):
        with store.lock:
            _ensure_scores()
            application = store.data["applications"].get(ref)
            if application is None:
                return error(404, "NOT_FOUND", "No such application.")
            candidate = application.get("candidate") if isinstance(application.get("candidate"), dict) else {}
            job = store.job(str(application.get("jobId", ""))) or {}
            notes = application.get("notes") if isinstance(application.get("notes"), list) else []
            history = application.get("statusHistory") if isinstance(application.get("statusHistory"), list) else []
            if not history:
                history = [{"hrStatus": application.get("hrStatus", "New"), "changedAt": application.get("statusChangedAt") or application.get("receivedAt", ""), "note": "Initial status", "changedBy": "System"}]
            interviews = [
                iv for iv in store.data["interviews"].values()
                if iv.get("applicationRef") == ref
            ]
            interviews.sort(key=lambda iv: (iv.get("date", ""), iv.get("time", "")), reverse=True)
            gid = application.get("goldenCandidateId", "")
            golden = store.data["candidates"].get(gid) or {}
            return {
                "applicationRef": application.get("applicationRef", ref),
                "hrCandidateId": application.get("hrCandidateId", ""),
                "goldenCandidateId": gid,
                "goldenRecord": {
                    "id": gid,
                    "applicationRefs": golden.get("applicationRefs", [ref]),
                    "resumeHistory": list(reversed(golden.get("resumeHistory", []))),
                    "maskedPan": _mask_pan(golden.get("pan", "")),
                    "latestResumeName": golden.get("latestResumeName", application.get("resumeName", "resume")),
                },
                "jobId": application.get("jobId", ""),
                "jobTitle": job.get("title", ""),
                "jobDepartment": job.get("department", ""),
                "jobLocation": job.get("location", ""),
                "candidate": {
                    "fullName": candidate.get("fullName", ""),
                    "email": candidate.get("email", ""),
                    "mobile": candidate.get("mobile", ""),
                },
                "answers": application.get("answers") if isinstance(application.get("answers"), dict) else {},
                "hrStatus": application.get("hrStatus", "New"),
                "matchScore": int(application.get("matchScore", 0)),
                "matchDetails": application.get("matchDetails") or {},
                "appliedAt": application.get("appliedAt", ""),
                "receivedAt": application.get("receivedAt", ""),
                "statusChangedAt": application.get("statusChangedAt", ""),
                "resumeName": application.get("resumeName", "resume"),
                "notes": list(reversed(notes)),
                "statusHistory": list(reversed(history)),
                "interviews": interviews,
            }

    @app.put("/hr-admin/applications/{ref}/profile")
    async def hr_admin_correct_profile(ref: str, request: Request, user: Dict[str, Any] = Depends(require_hr_role)):
        body = await request.json()
        if not isinstance(body, dict):
            return error(400, "BAD_REQUEST", "Invalid JSON body.")
        with store.lock:
            application = store.data["applications"].get(ref)
            if application is None:
                return error(404, "NOT_FOUND", "No such application.")
            candidate = application.setdefault("candidate", {})
            answers = application.setdefault("answers", {})
            overrides = application.setdefault("intelligenceOverrides", {})
            for field in ("fullName", "email", "mobile"):
                if field in body and str(body[field]).strip():
                    candidate[field] = str(body[field]).strip()[:150]
            if "currentLocation" in body:
                answers["currentLocation"] = str(body["currentLocation"]).strip()[:120]
            for ov_key in ("totalExperienceYears", "relevantExperienceYears", "careerGapsSummary", "activationStatus", "inactiveSince"):
                if ov_key in body:
                    overrides[ov_key] = body[ov_key]
            gid = application.get("goldenCandidateId")
            if gid and gid in store.data["candidates"]:
                golden = store.data["candidates"][gid]
                golden["fullName"] = candidate.get("fullName", golden.get("fullName", ""))
                golden["email"] = candidate.get("email", golden.get("email", ""))
                golden["mobile"] = candidate.get("mobile", golden.get("mobile", ""))
                if body.get("pan"):
                    clean_pan = re.sub(r"[^A-Za-z0-9]", "", str(body["pan"])).upper()
                    if len(clean_pan) == 10:
                        golden["pan"] = clean_pan
                golden["updatedAt"] = now_iso()
            _score_application(application)
            _record_activity(
                "profile_corrected",
                f"HR corrected parsed profile for {candidate.get('fullName', ref)}",
                f"{ref} updated by {user['name']}",
                ref=ref,
                actor=user["name"],
            )
            store.save()
            return {
                "applicationRef": ref,
                "matchScore": application["matchScore"],
                "matchDetails": application["matchDetails"],
                "candidate": candidate,
            }

    @app.get("/hr-admin/merge-queue")
    async def hr_admin_merge_queue(user: Dict[str, Any] = Depends(require_hr_auth)):
        with store.lock:
            _ensure_scores()
            items = []
            for m in store.data.get("mergeQueue", []):
                inc = store.data["candidates"].get(m.get("incomingCandidateId", ""))
                ext = store.data["candidates"].get(m.get("existingCandidateId", ""))
                items.append({
                    **m,
                    "incoming": {"id": inc["id"], "fullName": inc.get("fullName"), "email": inc.get("email"), "mobile": inc.get("mobile"), "latestResumeName": inc.get("latestResumeName")} if inc else None,
                    "existing": {"id": ext["id"], "fullName": ext.get("fullName"), "email": ext.get("email"), "mobile": ext.get("mobile"), "latestResumeName": ext.get("latestResumeName")} if ext else None,
                })
        return {"items": items}

    @app.post("/hr-admin/merge-queue/{merge_id}/resolve")
    async def hr_admin_resolve_merge(merge_id: str, request: Request, user: Dict[str, Any] = Depends(require_hr_role)):
        body = await request.json()
        action = body.get("action") if isinstance(body, dict) else None
        if action not in ("merge", "dismiss"):
            return error(400, "BAD_REQUEST", "action must be 'merge' or 'dismiss'.")
        with store.lock:
            item = next((m for m in store.data.get("mergeQueue", []) if m.get("id") == merge_id), None)
            if item is None:
                return error(404, "NOT_FOUND", "Merge item not found.")
            if item.get("status") != "pending":
                return {"item": item}
            if action == "merge":
                inc_id = item.get("incomingCandidateId")
                ext_id = item.get("existingCandidateId")
                inc = store.data["candidates"].get(inc_id)
                ext = store.data["candidates"].get(ext_id)
                if inc and ext and inc_id != ext_id:
                    for ref in inc.get("applicationRefs", []):
                        if ref not in ext.setdefault("applicationRefs", []):
                            ext["applicationRefs"].append(ref)
                        if ref in store.data["applications"]:
                            store.data["applications"][ref]["goldenCandidateId"] = ext_id
                    ext.setdefault("resumeHistory", []).extend(inc.get("resumeHistory", []))
                    ext["latestResumeFile"] = inc.get("latestResumeFile") or ext.get("latestResumeFile", "")
                    ext["latestResumeName"] = inc.get("latestResumeName") or ext.get("latestResumeName", "")
                    if inc.get("pan") and not ext.get("pan"):
                        ext["pan"] = inc["pan"]
                    ext["updatedAt"] = now_iso()
                    store.data["candidates"].pop(inc_id, None)
                item["status"] = "merged"
                _record_activity("golden_record_merged", f"Merged duplicate record {inc_id} into {ext_id}", item.get("reason", ""), ref=item.get("incomingRef"), actor=user["name"])
            else:
                item["status"] = "dismissed"
                _record_activity("merge_dismissed", f"Kept records separate ({item.get('incomingCandidateId')})", item.get("reason", ""), ref=item.get("incomingRef"), actor=user["name"])
            item["resolvedAt"] = now_iso()
            item["resolvedBy"] = user["name"]
            store.save()
        return {"item": item}

    @app.post("/hr-admin/applications/{ref}/rescore")
    async def hr_admin_rescore(ref: str, user: Dict[str, Any] = Depends(require_hr_auth)):
        with store.lock:
            application = store.data["applications"].get(ref)
            if application is None:
                return error(404, "NOT_FOUND", "No such application.")
            _score_application(application)
            store.save()
            return {"applicationRef": ref, "matchScore": application["matchScore"], "matchDetails": application["matchDetails"]}

    @app.post("/hr-admin/applications/bulk-status")
    async def hr_admin_bulk_status(request: Request, user: Dict[str, Any] = Depends(require_hr_role)):
        body = await request.json()
        refs = body.get("applicationRefs") if isinstance(body, dict) else None
        status = body.get("hrStatus") if isinstance(body, dict) else None
        note = str(body.get("note", "")) if isinstance(body, dict) else ""
        if not isinstance(refs, list) or not refs:
            return error(400, "BAD_REQUEST", "applicationRefs must be a non-empty list.")
        if status not in HR_STATUSES:
            return error(400, "BAD_REQUEST", f"hrStatus must be one of: {', '.join(HR_STATUSES)}")
        with store.lock:
            updated: List[str] = []
            for ref in refs:
                if isinstance(ref, str) and _update_application_status(ref, status, note, changed_by=user["name"]):
                    updated.append(ref)
        return {"updated": updated, "count": len(updated), "hrStatus": status}

    @app.post("/hr-admin/applications/upload-resumes")
    async def hr_admin_upload_resumes(request: Request, user: Dict[str, Any] = Depends(require_hr_role)):
        ct = request.headers.get("content-type", "")
        if "multipart/form-data" not in ct.lower():
            return error(400, "BAD_REQUEST", "Expected multipart/form-data with jobId and resumes.")
        body = await request.body()
        if len(body) > 55 * 1024 * 1024:
            return error(413, "TOO_LARGE", "Total upload batch must be 55 MB or smaller.")
        try:
            message = BytesParser(policy=policy.default).parsebytes(
                b"Content-Type: " + ct.encode("latin-1") + b"\r\n\r\n" + body
            )
        except Exception:
            return error(400, "BAD_REQUEST", "Could not parse multipart upload.")

        job_id = ""
        file_parts = []
        for part in message.iter_parts():
            name = part.get_param("name", header="content-disposition")
            if name == "jobId":
                content = part.get_content()
                job_id = (content.decode("utf-8", errors="ignore") if isinstance(content, bytes) else str(content)).strip()
            elif name in ("resumes", "resume", "files", "file"):
                file_parts.append(part)

        if not job_id:
            return error(400, "BAD_REQUEST", "Please select a job requisition.")
        if not file_parts:
            return error(400, "BAD_REQUEST", "Please attach at least one PDF or DOCX resume.")
        if len(file_parts) > 20:
            return error(400, "BAD_REQUEST", "You can upload up to 20 resumes per batch.")

        with store.lock:
            job_obj = store.job(job_id)
        if job_obj is None:
            return error(404, "JOB_NOT_FOUND", "Selected job requisition was not found.")

        def _validate_upload(filename: str, data: bytes) -> Tuple[Optional[str], str]:
            ext = os.path.splitext((filename or "").lower())[1]
            if ext not in (".pdf", ".docx"):
                return None, "Only PDF or DOCX files are supported."
            if not data:
                return None, "The uploaded file is empty."
            if len(data) > 5 * 1024 * 1024:
                return None, "Each resume must be 5 MB or smaller."
            if ext == ".pdf":
                return ("pdf", "") if data.startswith(b"%PDF-") else (None, "File does not look like a valid PDF.")
            try:
                with zipfile.ZipFile(io.BytesIO(data)) as archive:
                    names = archive.namelist()
                    if "word/document.xml" not in names or "word/vbaProject.bin" in names:
                        raise zipfile.BadZipFile("invalid docx")
                    if sum(info.file_size for info in archive.infolist()) > 100 * 1024 * 1024:
                        raise zipfile.BadZipFile("too large")
            except (zipfile.BadZipFile, ValueError, OSError):
                return None, "File does not look like a valid DOCX."
            return "docx", ""

        results: List[Dict[str, Any]] = []
        uploaded_count = 0
        failed_count = 0

        for part in file_parts:
            orig_name = str(part.get_filename() or "resume.pdf")[:120]
            raw = part.get_content()
            file_bytes = raw if isinstance(raw, bytes) else str(raw).encode("utf-8")
            kind, err_msg = _validate_upload(orig_name, file_bytes)
            if kind is None:
                failed_count += 1
                results.append({"fileName": orig_name, "ok": False, "error": err_msg})
                continue

            profile = extract_candidate_profile_from_resume(
                file_bytes, orig_name, groq_api_key=groq_api_key, groq_model=groq_model
            )
            with store.lock:
                seq = store.data["next_candidate"]
                store.data["next_candidate"] += 1
                ref = f"HS-HR-{seq}"
                hr_id = f"SIM-{seq}"
                stored = secrets.token_hex(16) + f".{kind}"
                store.save_resume_bytes(stored, file_bytes)

                email_addr = profile.get("email") or f"hr-upload-{seq}@unverified.local"
                candidate_obj = {
                    "fullName": profile.get("fullName") or "Uploaded Candidate",
                    "email": email_addr,
                    "mobile": profile.get("mobile") or "",
                }
                answers_obj = {
                    "totalExperience": profile.get("totalExperience") or "",
                    "currentLocation": profile.get("currentLocation") or "",
                    "noticePeriod": "",
                }
                now = now_iso()
                application = {
                    "applicationRef": ref,
                    "hrCandidateId": hr_id,
                    "jobId": job_id,
                    "candidate": candidate_obj,
                    "answers": answers_obj,
                    "appliedAt": now,
                    "resumeFile": stored,
                    "resumeName": orig_name,
                    "source": "HR Upload",
                    "uploadedBy": user.get("name", "HR"),
                    "hrStatus": "New",
                    "receivedAt": now,
                    "statusChangedAt": now,
                    "notes": [],
                    "statusHistory": [{
                        "hrStatus": "New",
                        "changedAt": now,
                        "note": f"Resume uploaded by {user.get('name', 'HR')}.",
                    }],
                }
                store.data["applications"][ref] = application
                _link_golden_record(application, pan=str(profile.get("detectedPan") or ""))
                _score_application(application)
                md = application.get("matchDetails") or {}
                if not md.get("extractedSkills") and profile.get("skills"):
                    md["extractedSkills"] = profile["skills"]
                _record_activity(
                    "application_received",
                    f"{candidate_obj['fullName']} uploaded by {user.get('name', 'HR')}",
                    f"{job_obj.get('title') or job_id} • Match {application.get('matchScore', 0)}%",
                    ref=ref,
                    actor=user.get("name", ""),
                )
                store.save()

            uploaded_count += 1
            results.append({
                "fileName": orig_name,
                "ok": True,
                "applicationRef": ref,
                "candidateName": candidate_obj["fullName"],
                "email": email_addr,
                "matchScore": int(application.get("matchScore", 0)),
                "extractedSkills": md.get("extractedSkills") or [],
                "matchedSkills": md.get("matchedSkills") or [],
                "missingSkills": md.get("missingSkills") or [],
                "analysisProvider": md.get("analysisProvider", "rule-based"),
            })

        return {
            "jobId": job_id,
            "jobTitle": job_obj.get("title", ""),
            "uploadedCount": uploaded_count,
            "failedCount": failed_count,
            "results": results,
        }

    @app.get("/hr-admin/applications/{ref}/resume")
    async def hr_admin_resume(ref: str, inline: bool = False, user: Dict[str, Any] = Depends(require_hr_auth)):
        with store.lock:
            application = store.data["applications"].get(ref)
            if application is None:
                return error(404, "NOT_FOUND", "No such application.")
            stored_name = str(application.get("resumeFile", ""))
            resume_bytes = store.load_resume_bytes(stored_name)
            if resume_bytes is None:
                return error(404, "NOT_FOUND", "The resume is unavailable.")
            filename = str(application.get("resumeName", "resume")).replace('"', "")[:120] or "resume"
            media_type = (
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                if stored_name.endswith(".docx") else "application/pdf"
            )
        disposition = "inline" if inline and media_type == "application/pdf" else "attachment"
        return Response(
            content=resume_bytes,
            media_type=media_type,
            headers={"Content-Disposition": f'{disposition}; filename="{filename}"'},
        )

    @app.post("/hr-admin/applications/{ref}/status")
    async def hr_admin_set_status(ref: str, request: Request, user: Dict[str, Any] = Depends(require_hr_role)):
        body = await request.json()
        status = body.get("hrStatus") if isinstance(body, dict) else None
        note = str(body.get("note", "")) if isinstance(body, dict) else ""
        if status not in HR_STATUSES:
            return error(400, "BAD_REQUEST", f"hrStatus must be one of: {', '.join(HR_STATUSES)}")
        updated = _update_application_status(ref, status, note, changed_by=user["name"])
        if updated is None:
            return error(404, "NOT_FOUND", "No such application.")
        return updated

    @app.post("/hr-admin/applications/{ref}/notes")
    async def hr_admin_add_note(ref: str, request: Request, user: Dict[str, Any] = Depends(require_hr_auth)):
        body = await request.json()
        text = str(body.get("text", "")).strip()[:2000] if isinstance(body, dict) else ""
        author = str(body.get("author") or user["name"] or "HR Reviewer").strip()[:80]
        if not text:
            return error(400, "BAD_REQUEST", "Note text is required.")
        with store.lock:
            application = store.data["applications"].get(ref)
            if application is None:
                return error(404, "NOT_FOUND", "No such application.")
            notes = application.setdefault("notes", [])
            entry = {"id": secrets.token_hex(6), "author": author, "text": text, "createdAt": now_iso()}
            notes.append(entry)
            store.save()
            all_notes = list(reversed(notes))
        return {"note": entry, "notes": all_notes}

    @app.post("/hr-admin/jobs/parse-jd")
    async def hr_admin_parse_jd(request: Request, user: Dict[str, Any] = Depends(require_hr_role)):
        body = await request.body()
        if not body or len(body) > MAX_BODY:
            return error(400, "BAD_REQUEST", "JD file must be under 10 MB.")
        ct = request.headers.get("content-type", "")
        if "multipart/form-data" in ct.lower():
            try:
                message = BytesParser(policy=policy.default).parsebytes(
                    b"Content-Type: " + ct.encode("latin-1") + b"\r\n\r\n" + body
                )
                file_part = next(
                    (p for p in message.iter_parts() if p.get_param("name", header="content-disposition") in ("file", "jd")),
                    None,
                )
                if file_part is None:
                    return error(400, "BAD_REQUEST", "Expected a `file` multipart field.")
                filename = str(file_part.get_filename() or "jd.pdf")
                raw = file_part.get_content()
                file_bytes = raw if isinstance(raw, bytes) else str(raw).encode("utf-8")
            except Exception:
                return error(400, "BAD_REQUEST", "Could not read uploaded JD file.")
        else:
            filename = "jd.txt"
            file_bytes = body
        parsed = parse_jd_document(file_bytes, filename)
        return {"fileName": filename[:120], **parsed}

    @app.get("/hr-admin/jobs")
    async def hr_admin_jobs(user: Dict[str, Any] = Depends(require_hr_auth)):
        with store.lock:
            _ensure_scores()
            apps = store.data["applications"]
            items = [
                {k: job.get(k) for k in HR_JOB_FIELDS if k in job} | _job_counts(apps, str(job.get("id", "")))
                for job in store.data["jobs"]
            ]
        for job in items:
            job.setdefault("employmentType", "Full-time")
            job.setdefault("skills", [])
            job.setdefault("openings", 1)
            job.setdefault("targetCTC", "Competitive")
            job.setdefault("noticePeriod", "Max 30 Days")
            job.setdefault("priority", "Standard")
        return {"items": items, "statuses": JOB_STATUSES, "employmentTypes": EMPLOYMENT_TYPES}

    @app.post("/hr-admin/jobs")
    async def hr_admin_create_job(request: Request, user: Dict[str, Any] = Depends(require_hr_role)):
        body = await request.json()
        if not isinstance(body, dict) or not str(body.get("title", "")).strip():
            return error(400, "BAD_REQUEST", "title is required.")
        with store.lock:
            job_id = f"REQ-{store.data['next_job']}"
            store.data["next_job"] += 1
            record = _build_job_record(body, job_id)
            store.data["jobs"].insert(0, record)
            _record_activity("job_created", f"Created requisition {job_id}: {record['title']}", f"{record['department']} • {record['location']}", ref=job_id, actor=user["name"])
            store.save()
            counts = _job_counts(store.data["applications"], job_id)
        return {"job": {k: record.get(k) for k in HR_JOB_FIELDS if k in record} | counts}

    @app.put("/hr-admin/jobs/{job_id}")
    async def hr_admin_update_job(job_id: str, request: Request, user: Dict[str, Any] = Depends(require_hr_role)):
        body = await request.json()
        if not isinstance(body, dict):
            return error(400, "BAD_REQUEST", "Invalid JSON body.")
        with store.lock:
            job = store.job(job_id)
            if job is None:
                return error(404, "NOT_FOUND", "No such job.")
            updated = _build_job_record(body, job_id, existing=job)
            if not updated["title"]:
                return error(400, "BAD_REQUEST", "title is required.")
            job.update(updated)
            for app_obj in store.data["applications"].values():
                if str(app_obj.get("jobId", "")) == str(job_id):
                    _score_application(app_obj)
            _record_activity("job_updated", f"Updated requisition {job_id}: {job['title']}", f"Status: {job['status']}", ref=job_id, actor=user["name"])
            store.save()
            counts = _job_counts(store.data["applications"], job_id)
        return {"job": {k: job.get(k) for k in HR_JOB_FIELDS if k in job} | counts}

    @app.post("/hr-admin/jobs/{job_id}/status")
    async def hr_admin_set_job_status(job_id: str, request: Request, user: Dict[str, Any] = Depends(require_hr_role)):
        body = await request.json()
        status = body.get("status") if isinstance(body, dict) else None
        if status not in JOB_STATUSES:
            return error(400, "BAD_REQUEST", f"status must be one of: {', '.join(JOB_STATUSES)}")
        with store.lock:
            job = store.job(job_id)
            if job is None:
                return error(404, "NOT_FOUND", "No such job.")
            job["status"], job["acceptingCandidates"] = status, status == "Open"
            _record_activity("job_updated", f"Requisition {job_id} marked {status}", job.get("title", ""), ref=job_id, actor=user["name"])
            store.save()
        return {"id": job_id, "status": status, "acceptingCandidates": status == "Open"}

    def _enrich_interview(iv: Dict[str, Any]) -> Dict[str, Any]:
        app_obj = store.data["applications"].get(iv.get("applicationRef", "")) or {}
        candidate = app_obj.get("candidate") if isinstance(app_obj.get("candidate"), dict) else {}
        job = store.job(str(app_obj.get("jobId", ""))) or {}
        return {
            **iv,
            "candidateName": candidate.get("fullName", iv.get("candidateName", "Candidate")),
            "candidateEmail": candidate.get("email", iv.get("candidateEmail", "")),
            "jobId": app_obj.get("jobId", iv.get("jobId", "")),
            "jobTitle": job.get("title", iv.get("jobTitle", "")),
            "matchScore": int(app_obj.get("matchScore", 0)),
        }

    @app.get("/hr-admin/interviews")
    async def hr_admin_interviews(user: Dict[str, Any] = Depends(require_hr_auth)):
        with store.lock:
            _ensure_scores()
            items = [_enrich_interview(iv) for iv in store.data["interviews"].values()]
        items.sort(key=lambda iv: (iv.get("createdAt", ""), iv.get("updatedAt", ""), iv.get("id", "")), reverse=True)
        return {
            "items": items,
            "statuses": INTERVIEW_STATUSES,
            "recommendations": INTERVIEW_RECOMMENDATIONS,
            "notTakenReasons": NOT_TAKEN_REASONS,
        }

    @app.post("/hr-admin/interviews")
    async def hr_admin_create_interview(request: Request, user: Dict[str, Any] = Depends(require_hr_role)):
        body = await request.json()
        if not isinstance(body, dict):
            return error(400, "BAD_REQUEST", "Invalid JSON body.")
        ref = str(body.get("applicationRef", "")).strip()
        round_name = str(body.get("round", "")).strip()[:80]
        date_str = str(body.get("date", "")).strip()[:20]
        time_str = str(body.get("time", "")).strip()[:20]
        interviewer_name = str(body.get("interviewerName", "")).strip()[:100]
        if not ref or not round_name or not date_str or not time_str or not interviewer_name:
            return error(400, "BAD_REQUEST", "applicationRef, round, date, time, and interviewerName are required.")
        with store.lock:
            _ensure_scores()
            app_obj = store.data["applications"].get(ref)
            if app_obj is None:
                return error(404, "NOT_FOUND", "No such application.")
            if app_obj.get("hrStatus") in NON_INTERVIEWABLE_STATUSES:
                return error(400, "CANDIDATE_REJECTED", "Rejected or Not Selected candidates cannot be scheduled for an interview.")
            if app_obj.get("hrStatus") not in INTERVIEW_ELIGIBLE_STATUSES:
                return error(400, "NOT_SHORTLISTED", "Only Shortlisted candidates can be scheduled for an interview.")
            iv_id = f"INT-{store.data['next_interview']:04d}"
            store.data["next_interview"] += 1
            now = now_iso()
            platform = str(body.get("platform", "Google Meet")).strip()[:40] or "Google Meet"
            raw_link = str(body.get("meetingLink", ""))
            primary_email = str(body.get("interviewerEmail", "")).strip()[:120]
            bcc_emails = _merge_bcc_emails(primary_email, body.get("bccEmails"))
            cand = app_obj.get("candidate") or {}
            cand_name = cand.get("fullName") or ref
            attendee_list = [cand.get("email", "")] + [e.strip() for e in bcc_emails.split(",") if e.strip()]
            link, auto_generated = _normalize_meeting_link(
                raw_link,
                platform,
                env=env,
                summary=f"{round_name}: {cand_name}",
                date_str=date_str,
                time_str=time_str,
                attendees=attendee_list,
            )
            record = {
                "id": iv_id,
                "applicationRef": ref,
                "round": round_name,
                "platform": platform,
                "date": date_str,
                "time": time_str,
                "duration": str(body.get("duration", "45 min")).strip()[:20] or "45 min",
                "interviewerName": interviewer_name,
                "interviewerEmail": primary_email,
                "bccEmails": bcc_emails,
                "interviewerRole": str(body.get("interviewerRole", "")).strip()[:120],
                "meetingLink": link,
                "meetingAutoGenerated": auto_generated,
                "focusAreas": str(body.get("focusAreas", "")).strip()[:1000],
                "status": "Scheduled",
                "notTakenReason": None,
                "scorecard": None,
                "createdBy": user["name"],
                "createdAt": now,
                "updatedAt": now,
            }
            store.data["interviews"][iv_id] = record
            app_obj["latestInterviewId"] = iv_id
            if body.get("autoUpdateStatus", True):
                _update_application_status(ref, "Interview Scheduled", f"{round_name} scheduled for {date_str} at {time_str}", changed_by=user["name"])
            else:
                app_obj["statusChangedAt"] = now
            target_display = f"{cand.get('email', '')}" + (f" (BCC: {bcc_emails})" if bcc_emails else "")
            _record_email_event(
                "Interview Invite",
                target_display,
                f"{round_name} ({platform}) on {date_str} at {time_str}" + (f" • {link}" if link else ""),
                ref=ref,
                status="Pending Candidate Sync",
            )
            _record_activity("interview_scheduled", f"Scheduled {round_name} for {cand_name}", f"{date_str} at {time_str} ({platform})", ref=ref, actor=user["name"])
            store.save()
            enriched = _enrich_interview(record)
        return {"interview": enriched}

    @app.put("/hr-admin/interviews/{interview_id}")
    async def hr_admin_update_interview(interview_id: str, request: Request, user: Dict[str, Any] = Depends(require_hr_auth)):
        body = await request.json()
        if not isinstance(body, dict):
            return error(400, "BAD_REQUEST", "Invalid JSON body.")
        with store.lock:
            record = store.data["interviews"].get(interview_id)
            if record is None:
                return error(404, "NOT_FOUND", "No such interview.")
            status = body.get("status")
            if status is not None:
                if status not in INTERVIEW_STATUSES:
                    return error(400, "BAD_REQUEST", f"status must be one of: {', '.join(INTERVIEW_STATUSES)}")
                record["status"] = status
                if status == "Not Taken":
                    reason = str(body.get("notTakenReason", "")).strip()[:500]
                    if not reason:
                        return error(400, "BAD_REQUEST", "notTakenReason is required when marking an interview as Not Taken.")
                    record["notTakenReason"] = reason
                    _record_activity(
                        "interview_not_taken",
                        f"Interview marked Not Taken ({record['applicationRef']})",
                        f"{record['round']} • {reason}",
                        ref=record["applicationRef"],
                        actor=user["name"],
                    )
                    decision_status = body.get("decisionStatus")
                    if decision_status in HR_STATUSES and user.get("role") == "hr":
                        _update_application_status(
                            record["applicationRef"],
                            decision_status,
                            f"{record['round']} not taken: {reason}",
                            changed_by=user["name"],
                        )
            if isinstance(body.get("scorecard"), dict):
                sc = body["scorecard"]
                try:
                    rating = max(1, min(5, int(sc.get("rating", 3))))
                except (TypeError, ValueError):
                    rating = 3
                rec = str(sc.get("recommendation", "Hire")).strip()
                if rec not in INTERVIEW_RECOMMENDATIONS:
                    rec = "Hire"
                record["scorecard"] = {
                    "rating": rating,
                    "recommendation": rec,
                    "feedback": str(sc.get("feedback", "")).strip()[:2000],
                    "submittedBy": user["name"],
                    "submittedAt": now_iso(),
                }
                if status is None:
                    record["status"] = "Completed"
                decision_status = body.get("decisionStatus")
                if decision_status in HR_STATUSES and user.get("role") == "hr":
                    _update_application_status(
                        record["applicationRef"],
                        decision_status,
                        f"{record['round']} scorecard: {rec} ({rating}/5)",
                        changed_by=user["name"],
                    )
                _record_activity(
                    "scorecard_submitted",
                    f"Scorecard submitted for {record['applicationRef']}",
                    f"{record['round']} • {rec} ({rating}/5)",
                    ref=record["applicationRef"],
                    actor=user["name"],
                )
            record["updatedAt"] = now_iso()
            store.save()
            enriched = _enrich_interview(record)
        return {"interview": enriched}

    @app.get("/hr-admin/activity")
    async def hr_admin_activity(limit: int = 30, user: Dict[str, Any] = Depends(require_hr_auth)):
        with store.lock:
            items = list(store.data.get("activity", []))[:max(1, min(100, limit))]
        return {"items": items}

    @app.get("/hr-admin/email-log")
    def hr_admin_email_log(limit: int = 30, user: Dict[str, Any] = Depends(require_hr_auth)):
        with store.lock:
            items = list(store.data.get("emailLog", []))[:max(1, min(100, limit))]
        queue = None
        if candidate_backend_url and sync_admin_key:
            try:
                queue = _candidate_admin_request(f"{candidate_backend_url}/admin/email-queue", sync_admin_key, method="GET", timeout=5.0)
            except Exception:
                queue = None
        return {"items": items, "queue": queue}

    @app.post("/hr-admin/email-queue/drain")
    def hr_admin_drain_email_queue(user: Dict[str, Any] = Depends(require_hr_role)):
        if not candidate_backend_url or not sync_admin_key:
            return {"configured": False}
        return {"configured": True, **_candidate_admin_request(f"{candidate_backend_url}/admin/email-queue/drain", sync_admin_key, method="POST")}

    @app.post("/hr-admin/email-queue/retry-dead")
    def hr_admin_retry_dead_emails(user: Dict[str, Any] = Depends(require_hr_role)):
        if not candidate_backend_url or not sync_admin_key:
            return {"configured": False}
        return {"configured": True, **_candidate_admin_request(f"{candidate_backend_url}/admin/email-queue/retry-dead", sync_admin_key, method="POST")}

    @app.get("/hr-admin/integration-health")
    def hr_admin_integration_health(user: Dict[str, Any] = Depends(require_hr_auth)):
        with store.lock:
            jobs = store.data["jobs"]
            apps = store.data["applications"]
            summary = {
                "jobsTotal": len(jobs),
                "jobsOpen": sum(1 for j in jobs if j.get("status") == "Open" and j.get("acceptingCandidates") is not False),
                "applicationsTotal": len(apps),
                "needsReview": sum(1 for a in apps.values() if a.get("hrStatus") == "New"),
                "goldenCandidates": len(store.data.get("candidates", {})),
                "pendingMerges": sum(1 for m in store.data.get("mergeQueue", []) if m.get("status") == "pending"),
            }
        return {
            "hrApiReachable": True,
            "candidatePortalUrl": candidate_portal_url,
            "candidateBackendUrl": candidate_backend_url or None,
            "candidateSyncConfigured": bool(candidate_backend_url and sync_admin_key),
            "candidateBackendReachable": _probe_candidate_health(candidate_backend_url) if candidate_backend_url else False,
            "summary": summary,
            "checkedAt": now_iso(),
        }

    @app.post("/hr-admin/sync-candidate-portal")
    def hr_admin_sync_candidate_portal(user: Dict[str, Any] = Depends(require_hr_role)):
        if not candidate_backend_url or not sync_admin_key:
            return {
                "configured": False,
                "synced": False,
                "message": "Set CANDIDATE_BACKEND_URL and SYNC_ADMIN_KEY in hr-simulator/.env to trigger immediate sync from HR. Scheduled background polling remains active.",
            }
        jobs_result: Optional[Dict[str, Any]] = None
        statuses_result: Optional[Dict[str, Any]] = None
        errors: List[str] = []
        try:
            jobs_result = _post_candidate_sync(f"{candidate_backend_url}/jobs/sync", sync_admin_key)
        except Exception as exc:
            errors.append(f"Jobs sync failed: {exc}")
        try:
            statuses_result = _post_candidate_sync(f"{candidate_backend_url}/admin/sync-statuses", sync_admin_key)
        except Exception as exc:
            errors.append(f"Status sync failed: {exc}")
        return {
            "configured": True,
            "synced": len(errors) == 0,
            "jobs": jobs_result,
            "statuses": statuses_result,
            "error": "; ".join(errors) if errors else None,
            "syncedAt": now_iso(),
        }

    @app.get("/sim/state", dependencies=[Depends(require_admin_key)])
    async def sim_state():
        with store.lock:
            applications = [
                {k: a[k] for k in ("applicationRef", "hrCandidateId", "jobId", "hrStatus", "statusChangedAt", "receivedAt")}
                | {"name": a["candidate"].get("fullName", ""), "email": a["candidate"].get("email", "")}
                for a in store.data["applications"].values()
            ]
            jobs = [{k: j.get(k) for k in ("id", "title", "department", "status", "acceptingCandidates")} for j in store.data["jobs"]]
        return {"hrStatuses": HR_STATUSES, "jobStatuses": JOB_STATUSES, "applications": applications, "jobs": jobs}

    @app.post("/sim/applications/{ref}/status", dependencies=[Depends(require_admin_key)])
    async def sim_set_status(ref: str, request: Request):
        body = await request.json()
        status = body.get("hrStatus") if isinstance(body, dict) else None
        if status not in HR_STATUSES:
            return error(400, "BAD_REQUEST", f"hrStatus must be one of: {', '.join(HR_STATUSES)}")
        updated = _update_application_status(ref, status)
        if updated is None:
            return error(404, "NOT_FOUND", "No such application.")
        return {"applicationRef": ref, "hrStatus": status}

    @app.post("/sim/jobs/{job_id}/status", dependencies=[Depends(require_admin_key)])
    async def sim_set_job_status(job_id: str, request: Request):
        body = await request.json()
        status = body.get("status") if isinstance(body, dict) else None
        if status not in JOB_STATUSES:
            return error(400, "BAD_REQUEST", f"status must be one of: {', '.join(JOB_STATUSES)}")
        with store.lock:
            job = store.job(job_id)
            if job is None:
                return error(404, "NOT_FOUND", "No such job.")
            job["status"], job["acceptingCandidates"] = status, status == "Open"
            store.save()
        return {"id": job_id, "status": status}

    @app.post("/sim/jobs", dependencies=[Depends(require_admin_key)])
    async def sim_add_job(request: Request):
        body = await request.json()
        title = str(body.get("title", "")).strip()[:150] if isinstance(body, dict) else ""
        if not title:
            return error(400, "BAD_REQUEST", "title is required.")
        with store.lock:
            job_id = f"REQ-{store.data['next_job']}"
            store.data["next_job"] += 1
            store.data["jobs"].append({
                "id": job_id, "code": job_id, "title": title,
                "department": str(body.get("department", "General"))[:100], "location": str(body.get("location", "Remote"))[:150],
                "locationShort": str(body.get("location", "Remote"))[:80], "experience": str(body.get("experience", "2 - 4 Years"))[:50],
                "skills": [str(s)[:40] for s in body.get("skills", [])][:20] if isinstance(body.get("skills"), list) else [],
                "description": str(body.get("description", "Added from the simulator."))[:5000], "education": "Any degree",
                "status": "Open", "acceptingCandidates": True, "createdDate": datetime.now().strftime("%d %b %Y"),
                "employmentType": "Full-time",
            })
            store.save()
        return {"id": job_id}

    @app.get("/", response_class=HTMLResponse)
    async def control_page():
        return CONTROL_PAGE

    return app


CONTROL_PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>HR simulator</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
 body{font:14px system-ui,sans-serif;margin:24px;max-width:1000px;color:#111}
 table{border-collapse:collapse;width:100%;margin:8px 0 28px} th,td{border:1px solid #ccc;padding:6px 8px;text-align:left}
 th{background:#f3f4f6} button,select,input{font:inherit;padding:4px 8px} .muted{color:#666} .ok{color:#15803d}
</style></head><body>
<h1>HR simulator</h1>
<p class="muted">Local simulator controls. For the standalone application review screen, open <a href="http://localhost:3001">http://localhost:3001</a>.
Status changes are picked up by the candidate portal on its next status pull. Enter the local HR admin key below.</p>
<section id="auth"><label for="key">HR admin key </label><input id="key" type="password" autocomplete="current-password">
<button id="connect">Connect</button></section>
<section id="controls" hidden>
<h2>Applications</h2><table id="apps"><thead><tr><th>Ref</th><th>Candidate</th><th>Job</th><th>HR status</th><th>Changed</th><th>Set status</th></tr></thead><tbody></tbody></table>
<h2>Jobs</h2><table id="jobs"><thead><tr><th>Id</th><th>Title</th><th>Department</th><th>Status</th><th>Set status</th></tr></thead><tbody></tbody></table>
<h3>Add a job</h3>
<p><input id="t" placeholder="Title" size="30"> <input id="d" placeholder="Department" size="18"> <input id="l" placeholder="Location" size="18">
<button id="add">Add job</button></p></section><p id="msg" class="ok"></p>
<script>
const $ = (s) => document.querySelector(s);
let adminKey = sessionStorage.getItem('hrAdminKey') || '';
function cell(tr, text){ const td = document.createElement('td'); td.textContent = text; tr.appendChild(td); return td; }
function picker(options, current, onPick){
  const td = document.createElement('td'), sel = document.createElement('select');
  options.forEach(o => { const op = document.createElement('option'); op.textContent = o; op.selected = o === current; sel.appendChild(op); });
  const b = document.createElement('button'); b.textContent = 'Set'; b.onclick = () => onPick(sel.value);
  td.append(sel, ' ', b); return td;
}
async function request(url, options){
  const response = await fetch(url, {...options, headers:{...(options && options.headers || {}), 'X-HR-Admin-Key':adminKey}});
  const body = await response.json();
  if (!response.ok) throw new Error(body.detail || body.message || 'Request failed');
  return body;
}
async function post(url, data){
  try { await request(url, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)}); $('#msg').textContent='Saved.'; await load(); }
  catch(e) { $('#msg').textContent=e.message; }
}
async function load(){
  if (!adminKey) return;
  let s;
  try { s = await request('/sim/state'); }
  catch(e) { $('#msg').textContent=e.message+' Reload the page to try another key.'; clearInterval(refreshTimer); return; }
  const ab = $('#apps tbody'); ab.replaceChildren();
  s.applications.forEach(a => { const tr = document.createElement('tr');
    cell(tr, a.applicationRef); cell(tr, a.name + ' <' + a.email + '>'); cell(tr, a.jobId); cell(tr, a.hrStatus); cell(tr, a.statusChangedAt);
    tr.appendChild(picker(s.hrStatuses, a.hrStatus, v => post('/sim/applications/' + encodeURIComponent(a.applicationRef) + '/status', {hrStatus: v}))); ab.appendChild(tr); });
  if (!s.applications.length) { const tr = document.createElement('tr'); const td = cell(tr, 'No applications yet.'); td.colSpan = 6; ab.appendChild(tr); }
  const jb = $('#jobs tbody'); jb.replaceChildren();
  s.jobs.forEach(j => { const tr = document.createElement('tr');
    cell(tr, j.id); cell(tr, j.title); cell(tr, j.department); cell(tr, j.status);
    tr.appendChild(picker(s.jobStatuses, j.status, v => post('/sim/jobs/' + encodeURIComponent(j.id) + '/status', {status: v}))); jb.appendChild(tr); });
}
let refreshTimer;
async function connect(key){
  adminKey = key.trim();
  if (!adminKey) return;
  try {
    await request('/sim/state');
    sessionStorage.setItem('hrAdminKey', adminKey);
    $('#auth').hidden = true; $('#controls').hidden = false; $('#msg').textContent = '';
    await load(); clearInterval(refreshTimer); refreshTimer = setInterval(load, 5000);
  } catch(e) { adminKey = ''; sessionStorage.removeItem('hrAdminKey'); $('#msg').textContent = e.message; }
}
$('#connect').onclick = () => connect($('#key').value);
$('#add').onclick = () => { post('/sim/jobs', {title: $('#t').value, department: $('#d').value || 'General', location: $('#l').value || 'Remote'}); };
if (adminKey) { $('#auth').hidden = true; $('#controls').hidden = false; connect(adminKey); }
</script></body></html>"""


app = None  # created lazily so importing this file (e.g. in tests) never needs the secret


def get_app() -> FastAPI:
    global app
    if app is None:
        app = create_app()
    return app

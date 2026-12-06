"""Copies jobs from HR into our own `jobs` table.

Rules:
- Only a short list of safe fields is copied. Pay range, notice period, match scores, applicant counts and
  anything else internal to HR is never stored here, so it can never leak to a candidate.
- A job that HR closes (or stops listing) is marked closed, never deleted. If HR reopens it, it becomes open again.
- If HR cannot be reached, or sends an empty list while we have open jobs, nothing changes.
"""
import json
import logging
from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from .hr_client import HrClient, HrUnavailable
from .models import Job, SyncState
from .security import utcnow

logger = logging.getLogger("candidate.jobs")

EMPLOYMENT_TYPES = ("Full-time", "Part-time", "Contract", "Internship")
_COPIED_FIELDS = (
    "title", "department", "location", "location_short", "employment_type",
    "experience", "education", "description", "skills_json",
)


@dataclass
class SyncResult:
    created: int = 0
    updated: int = 0
    closed: int = 0
    reopened: int = 0
    skipped: int = 0
    open_total: int = 0

    def to_dict(self) -> dict:
        return asdict(self)


# ---------- cleaning one HR job ----------

def _text(value: Any, limit: int) -> str:
    if value is None:
        return ""
    return str(value).strip()[:limit]


def _parse_date(value: Any) -> Optional[datetime]:
    text = _text(value, 40)
    for fmt in ("%d %b %Y", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def _skills(value: Any) -> List[str]:
    if not isinstance(value, list):
        return []
    seen, out = set(), []
    for item in value:
        tag = _text(item, 40)
        if tag and tag.lower() not in seen:
            seen.add(tag.lower())
            out.append(tag)
    return out[:30]


def _employment_type(value: Any) -> str:
    wanted = _text(value, 30).lower()
    for option in EMPLOYMENT_TYPES:
        if option.lower() == wanted:
            return option
    return "Full-time"  # HR does not send a type yet


def in_wanted_location(data: Dict[str, Any], keywords: Sequence[str]) -> bool:
    """No keywords = every job is wanted. Otherwise location or location_short must contain one of them (any letter case)."""
    if not keywords:
        return True
    where = f"{data.get('location_short') or ''} {data.get('location') or ''}".lower()
    return any(k.lower() in where for k in keywords)


def is_open(raw: Dict[str, Any]) -> bool:
    return _text(raw.get("status"), 20).lower() == "open" and raw.get("acceptingCandidates") is not False


def clean_job(raw: Any) -> Optional[Dict[str, Any]]:
    """Returns the safe fields of one HR job, or None if the row is unusable."""
    if not isinstance(raw, dict):
        return None
    hr_id = _text(raw.get("id") or raw.get("code"), 50)
    title = _text(raw.get("title"), 200)
    if not hr_id or not title:
        return None
    location = _text(raw.get("location") or raw.get("locationShort"), 200)
    return {
        "hr_job_id": hr_id,
        "title": title,
        "department": _text(raw.get("department"), 120),
        "location": location,
        "location_short": _text(raw.get("locationShort"), 120) or location,
        "employment_type": _employment_type(raw.get("employmentType")),
        "experience": _text(raw.get("experience"), 60),
        "education": _text(raw.get("education"), 300),
        "description": _text(raw.get("description"), 8000),
        "skills_json": json.dumps(_skills(raw.get("skills")), ensure_ascii=False),
        "_posted_at": _parse_date(raw.get("createdDate") or raw.get("postedAt")),
    }


# ---------- the sync itself ----------

def sync_jobs(db: Session, client: HrClient, location_keywords: Sequence[str] = ()) -> SyncResult:
    now = utcnow()
    state = db.get(SyncState, 1)
    if state is None:
        state = SyncState(id=1, jobs_seen=0)
        db.add(state)
    state.last_attempt_at = now

    try:
        raw_jobs = client.fetch_jobs()
        if not isinstance(raw_jobs, list):
            raise HrUnavailable("HR sent an answer we do not understand")
        existing = {j.hr_job_id: j for j in db.scalars(select(Job))}
        if not raw_jobs and any(j.is_open for j in existing.values()):
            raise HrUnavailable("HR sent an empty job list; keeping the current jobs")
    except Exception as exc:
        state.last_error = str(exc)[:300]
        db.commit()
        raise

    result = SyncResult()
    seen = set()
    for raw in raw_jobs:
        data = clean_job(raw)
        if data is None or data["hr_job_id"] in seen:
            result.skipped += 1
            continue
        if not in_wanted_location(data, location_keywords):
            # Not a location we hire for: never shown. If we had it before, it is closed below (old applications stay visible).
            result.skipped += 1
            continue
        seen.add(data["hr_job_id"])
        posted_at = data.pop("_posted_at")
        open_now = is_open(raw)
        job = existing.get(data["hr_job_id"])

        if job is None:
            db.add(Job(**data, is_open=open_now, posted_at=posted_at or now,
                       closed_at=None if open_now else now, created_at=now, updated_at=now))
            result.created += 1
            continue

        changed = any(getattr(job, f) != data[f] for f in _COPIED_FIELDS)
        for f in _COPIED_FIELDS:
            setattr(job, f, data[f])
        if posted_at and job.posted_at != posted_at:
            job.posted_at, changed = posted_at, True
        if job.is_open and not open_now:
            job.is_open, job.closed_at, changed = False, now, True
            result.closed += 1
        elif not job.is_open and open_now:
            job.is_open, job.closed_at, changed = True, None, True
            result.reopened += 1
        if changed:
            job.updated_at = now
            result.updated += 1

    for hr_id, job in existing.items():  # HR no longer lists it: close it, keep it for old applications
        if hr_id not in seen and job.is_open:
            job.is_open, job.closed_at, job.updated_at = False, now, now
            result.closed += 1

    state.last_success_at, state.last_error, state.jobs_seen = now, None, len(seen)
    db.flush()
    result.open_total = sum(1 for j in db.scalars(select(Job)) if j.is_open)
    db.commit()
    return result


def run_sync_safely(session_factory: sessionmaker, client: HrClient, location_keywords: Sequence[str] = ()) -> None:
    """Used by the background timer: problems are logged, never raised."""
    db = session_factory()
    try:
        result = sync_jobs(db, client, location_keywords)
        logger.info("Job sync done: %s", result.to_dict())
    except Exception as exc:
        db.rollback()
        logger.warning("Job sync failed, keeping existing jobs: %s", exc)
    finally:
        db.close()

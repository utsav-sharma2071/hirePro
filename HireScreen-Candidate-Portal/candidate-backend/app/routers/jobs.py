"""Job board for signed-in candidates. Read-only: jobs only change through the HR sync."""
import hmac
import json
import math
from typing import List, Optional, Sequence

from fastapi import APIRouter, Depends, Header, Query, Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..deps import get_current_account, get_db, get_settings
from ..config import Settings
from ..cooldown import application_eligibility
from ..errors import ApiError
from ..job_sync import sync_jobs
from ..models import Account, Application, Job
from ..security import utcnow

router = APIRouter(prefix="/jobs", tags=["jobs"], dependencies=[Depends(get_current_account)])
admin_router = APIRouter(prefix="/jobs", tags=["jobs-admin"])

POPULAR_TAGS = 8


# ---------- what a candidate is allowed to see ----------

def _summary(text: str, limit: int = 160) -> str:
    text = " ".join((text or "").split())
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(".,;:") + "…"


def public_job(job: Job, full: bool = False, applied: bool = False, reapply_after: Optional[str] = None) -> dict:
    data = {
        "id": job.hr_job_id,
        "title": job.title,
        "department": job.department,
        "location": job.location,
        "type": job.employment_type,
        "experience": job.experience,
        "skills": job.skills,
        "postedAt": job.posted_at.date().isoformat(),
        "applied": applied,  # has the signed-in candidate already applied (or in 3-month cooldown)?
    }
    if reapply_after:
        data["reapplyAfter"] = reapply_after
    if full:
        data["description"] = job.description
        data["education"] = job.education
    else:
        data["summary"] = _summary(job.description)
    return data


def _eligibility_map(db: Session, account_id: int, job_ids: Sequence[int]) -> dict:
    if not job_ids:
        return {}
    rows = db.scalars(
        select(Application)
        .where(Application.account_id == account_id, Application.job_id.in_(job_ids))
        .order_by(Application.created_at.desc(), Application.id.desc())
    ).all()
    now = utcnow()
    out = {}
    for app_obj in rows:
        if app_obj.job_id in out:
            continue
        blocked, _, reapply_after = application_eligibility(app_obj, now)
        out[app_obj.job_id] = (blocked, reapply_after)
    return out


def _like_safe(text: str) -> str:
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _contains(column, text: str):
    return func.lower(column).like(f"%{_like_safe(text.lower())}%", escape="\\")


def _equals(column, text: str):
    return func.lower(column) == text.strip().lower()


# ---------- endpoints ----------

@router.get("")
def list_jobs(
    q: str = Query("", max_length=100),
    department: str = Query("", max_length=120),
    location: str = Query("", max_length=120),
    type: str = Query("", max_length=30),
    tag: str = Query("", max_length=40),
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(10, ge=1, le=50, alias="pageSize"),
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
):
    stmt = select(Job).where(Job.is_open.is_(True))

    for word in q.split()[:6]:  # every word must appear somewhere in the job
        stmt = stmt.where(or_(*[
            _contains(col, word)
            for col in (Job.title, Job.department, Job.location, Job.skills_json, Job.description)
        ]))
    if department.strip():
        stmt = stmt.where(_equals(Job.department, department))
    if location.strip():
        stmt = stmt.where(_equals(Job.location_short, location))
    if type.strip():
        stmt = stmt.where(_equals(Job.employment_type, type))
    if tag.strip():
        stmt = stmt.where(_contains(Job.skills_json, json.dumps(tag.strip(), ensure_ascii=False)))

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.order_by(Job.posted_at.desc(), Job.title.asc(), Job.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    eligibility = _eligibility_map(db, account.id, [j.id for j in rows])
    return {
        "items": [
            public_job(
                j,
                applied=eligibility.get(j.id, (False, None))[0],
                reapply_after=eligibility.get(j.id, (False, None))[1],
            )
            for j in rows
        ],
        "total": total,
        "page": page,
        "pageSize": page_size,
        "totalPages": math.ceil(total / page_size) if total else 0,
    }


@router.get("/filters")
def job_filters(db: Session = Depends(get_db)):
    """Filter choices and popular tags, counted from the jobs that are open right now."""
    jobs: List[Job] = db.scalars(select(Job).where(Job.is_open.is_(True))).all()

    def counted(values):
        counts = {}
        for v in values:
            if v:
                counts[v] = counts.get(v, 0) + 1
        return [{"value": k, "count": c} for k, c in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0].lower()))]

    tag_counts = {}
    for job in jobs:
        for t in job.skills:
            tag_counts[t] = tag_counts.get(t, 0) + 1
    popular = sorted(tag_counts.items(), key=lambda kv: (-kv[1], kv[0].lower()))[:POPULAR_TAGS]

    return {
        "departments": counted(j.department for j in jobs),
        "locations": counted(j.location_short for j in jobs),
        "types": counted(j.employment_type for j in jobs),
        "popularTags": [{"tag": t, "count": c} for t, c in popular],
        "totalOpen": len(jobs),
    }


@router.get("/{job_id}")
def get_job(job_id: str, account: Account = Depends(get_current_account), db: Session = Depends(get_db)):
    job = db.scalar(select(Job).where(Job.hr_job_id == job_id))
    if job is None:
        raise ApiError(404, "JOB_NOT_FOUND", "We could not find this job.")
    if not job.is_open:
        raise ApiError(404, "JOB_CLOSED", "This position is no longer accepting applications.")
    eligibility = _eligibility_map(db, account.id, [job.id])
    blocked, reapply_after = eligibility.get(job.id, (False, None))
    return public_job(job, full=True, applied=blocked, reapply_after=reapply_after)


# ---------- "sync now" (for you / HR staff, not for candidates) ----------

@admin_router.post("/sync")
def sync_now(
    request: Request,
    x_admin_key: Optional[str] = Header(default=None),
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
):
    if not settings.sync_admin_key:
        raise ApiError(403, "SYNC_DISABLED", "Manual sync is switched off. Set SYNC_ADMIN_KEY to use it.")
    if not x_admin_key or not hmac.compare_digest(x_admin_key.encode("utf-8"), settings.sync_admin_key.encode("utf-8")):
        raise ApiError(403, "FORBIDDEN", "Wrong admin key.")
    try:
        result = sync_jobs(db, request.app.state.hr_client, settings.job_location_keywords)
    except Exception as exc:
        raise ApiError(502, "HR_UNAVAILABLE", f"Could not update jobs from HR: {exc}")
    return result.to_dict()

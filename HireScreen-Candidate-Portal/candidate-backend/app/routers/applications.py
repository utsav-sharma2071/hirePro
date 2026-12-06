"""Apply to a job, and see the status of your own applications. Nothing else about an application is ever shown."""
import json
from pathlib import Path
from typing import Dict

from fastapi import APIRouter, BackgroundTasks, Depends, Request
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import Settings
from ..cooldown import application_eligibility
from ..deps import get_current_account, get_db, get_limiter, get_mailer, get_settings
from ..emailer import Mailer, application_received_email, applications_link, send_safely
from ..errors import ApiError
from ..models import Account, Application, HrOutbox, Job
from ..outbox import run_outbox_safely
from ..questionnaire import clean_answers
from ..rate_limit import RateLimiter
from ..security import utcnow
from ..statuses import RECEIVED
from ..uploads import (
    MAX_RESUME_BYTES,
    TOO_LARGE_MESSAGE,
    check_resume,
    delete_resume,
    read_limited,
    resolve_dir,
    safe_display_name,
    save_resume,
)

router = APIRouter(tags=["applications"], dependencies=[Depends(get_current_account)])

FORM_OVERHEAD_BYTES = 256 * 1024  # room for the text fields around the file in the upload


def _iso(moment) -> str:
    return moment.isoformat() + "Z"  # stored times are UTC


def public_application(application: Application, job_open: bool) -> dict:
    """What a candidate may see: which job, when, and the status. No answers, no resume, no HR details."""
    return {
        "id": application.public_id,
        "jobId": application.job_hr_id,
        "jobTitle": application.job_title,
        "department": application.job_department,
        "location": application.job_location,
        "status": application.status,
        "appliedAt": _iso(application.created_at),
        "updatedAt": _iso(application.status_updated_at),
        "jobOpen": job_open,
    }


def _validation_error(fields: Dict[str, str]) -> ApiError:
    return ApiError(400, "VALIDATION_ERROR", next(iter(fields.values())), fields)


def _create_application(
    db: Session, account: Account, job: Job, answers: Dict[str, str], upload_dir: Path,
    data: bytes, kind: str, original_name: str,
) -> Application:
    stored_name = save_resume(upload_dir, data, kind)
    try:
        now = utcnow()
        application = Application(
            account_id=account.id,
            job_id=job.id,
            job_hr_id=job.hr_job_id,
            job_title=job.title,
            job_department=job.department,
            job_location=job.location,
            status=RECEIVED,
            status_updated_at=now,
            created_at=now,
            answers_json=json.dumps(answers, ensure_ascii=False),
            resume_stored_name=stored_name,
            resume_original_name=original_name,
            resume_kind=kind,
            resume_size=len(data),
            resume_data=data,
        )
        db.add(application)
        db.flush()
        application.public_id = f"HS-APP-{10000 + application.id}"
        db.add(HrOutbox(application_id=application.id, state="pending", next_attempt_at=now, created_at=now))
        db.commit()  # the application and its place in the HR queue are saved together
        return application
    except IntegrityError:
        db.rollback()
        delete_resume(upload_dir, stored_name)
        raise ApiError(409, "ALREADY_APPLIED", "You have already applied for this job.")
    except Exception:
        db.rollback()
        delete_resume(upload_dir, stored_name)
        raise


@router.post("/jobs/{job_id}/apply", status_code=201)
async def apply(
    job_id: str,
    request: Request,
    background: BackgroundTasks,
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    limiter: RateLimiter = Depends(get_limiter),
    mailer: Mailer = Depends(get_mailer),
):
    """multipart/form-data: the `resume` file plus one text field per question (see app/questionnaire.py)."""
    if not limiter.allow(f"apply:{account.id}", settings.apply_limit_per_hour, 3600):
        raise ApiError(429, "RATE_LIMITED", "Too many applications in a short time. Please try again later.")

    # Cheap checks first, before reading the upload.
    job = db.scalar(select(Job).where(Job.hr_job_id == job_id))
    if job is None:
        raise ApiError(404, "JOB_NOT_FOUND", "We could not find this job.")
    if not job.is_open:
        raise ApiError(404, "JOB_CLOSED", "This position is no longer accepting applications.")
    latest = db.scalar(
        select(Application)
        .where(Application.account_id == account.id, Application.job_id == job.id)
        .order_by(Application.created_at.desc(), Application.id.desc())
    )
    blocked, is_cooldown, reapply_after = application_eligibility(latest, utcnow())
    if blocked:
        if is_cooldown:
            raise ApiError(
                409,
                "REAPPLICATION_COOLDOWN",
                f"You were not selected for this role recently. You can reapply on {reapply_after} (3-month cooldown).",
            )
        raise ApiError(409, "ALREADY_APPLIED", "You have already applied for this job.")

    length = request.headers.get("content-length", "")
    if not length.isdigit():
        raise ApiError(411, "LENGTH_REQUIRED", "Your application could not be read. Please try again.")
    if int(length) > MAX_RESUME_BYTES + FORM_OVERHEAD_BYTES:
        raise ApiError(413, "RESUME_TOO_LARGE", TOO_LARGE_MESSAGE, {"resume": TOO_LARGE_MESSAGE})

    form = await request.form()
    answers, errors = clean_answers(form)

    upload = form.get("resume")
    data, kind, original_name = b"", None, ""
    if upload is None or isinstance(upload, str):
        errors["resume"] = "Please attach your resume."
    else:
        data = await read_limited(upload)
        original_name = safe_display_name(upload.filename)
        kind, file_error = check_resume(upload.filename, data)
        if file_error:
            errors["resume"] = file_error
    if errors:
        raise _validation_error(errors)

    application = await run_in_threadpool(
        _create_application, db, account, job, answers, resolve_dir(settings.upload_dir), data, kind, original_name
    )

    # Try to hand it to HR right away. If HR is down it stays in the outbox and is retried automatically.
    background.add_task(
        run_outbox_safely, request.app.state.session_factory, request.app.state.hr_client, resolve_dir(settings.upload_dir)
    )

    # "We received your application" email. In the background: if email fails, the application is still saved.
    subject, text, body = application_received_email(
        account.full_name, application.job_title, applications_link(settings.frontend_url)
    )
    background.add_task(send_safely, mailer, account.email, subject, text, body)
    return public_application(application, job_open=True)


@router.get("/applications")
def my_applications(account: Account = Depends(get_current_account), db: Session = Depends(get_db)):
    """Only the signed-in candidate's own applications, newest first, with status only."""
    rows = db.execute(
        select(Application, Job.is_open)
        .join(Job, Job.id == Application.job_id)
        .where(Application.account_id == account.id)
        .order_by(Application.created_at.desc(), Application.id.desc())
    ).all()
    items = [public_application(app, bool(is_open)) for app, is_open in rows]
    return {"items": items, "total": len(items)}

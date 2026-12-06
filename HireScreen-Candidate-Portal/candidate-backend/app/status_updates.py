"""Changing an application's status because HR changed it, and enqueueing candidate email notifications."""
import logging
from typing import Optional

from fastapi import BackgroundTasks
from sqlalchemy.orm import Session, sessionmaker

from .config import Settings
from .email_queue import enqueue_email, run_email_queue_safely
from .emailer import Mailer, applications_link, rejection_email, status_changed_email
from .models import Application
from .security import utcnow
from .statuses import ALLOWED_STATUSES, INTERVIEW_SCHEDULED, NOT_SELECTED, RECEIVED, map_hr_status

logger = logging.getLogger("candidate.status")


def _session_factory_from_db(db: Session) -> sessionmaker:
    return sessionmaker(bind=db.get_bind(), autoflush=False, expire_on_commit=False)


def _merge_valid_emails(*values: object) -> Optional[str]:
    seen = set()
    ordered = []
    for raw in values:
        if not raw:
            continue
        for part in str(raw).replace(";", ",").split(","):
            addr = part.strip()
            if "@" not in addr or "." not in addr.split("@", 1)[-1]:
                continue
            key = addr.lower()
            if key not in seen:
                seen.add(key)
                ordered.append(addr[:120])
    return ", ".join(ordered)[:500] or None


def apply_hr_status(
    db: Session,
    application: Application,
    hr_status: object,
    mailer: Mailer,
    settings: Settings,
    background: Optional[BackgroundTasks] = None,
    interview_details: Optional[dict] = None,
) -> bool:
    """Returns True if the candidate-facing status changed (or a new interview round was scheduled)."""
    new_status = map_hr_status(hr_status)
    if new_status is None:
        logger.info("Ignored unknown HR status %r for %s", hr_status, application.public_id)
        return False

    interview_id = (
        str(interview_details.get("interviewId") or "").strip()
        if isinstance(interview_details, dict)
        else ""
    )
    is_new_interview_round = (
        new_status == INTERVIEW_SCHEDULED
        and application.status == INTERVIEW_SCHEDULED
        and bool(interview_id)
    )
    if new_status == application.status and not is_new_interview_round:
        return False

    now = utcnow()
    application.status = new_status
    application.status_updated_at = now
    db.flush()

    queued = None
    if new_status in ALLOWED_STATUSES and new_status != RECEIVED:
        account = application.account
        link = applications_link(settings.frontend_url)
        if new_status == NOT_SELECTED:
            subject, text, body = rejection_email(account.full_name, application.job_title, link)
            kind = "rejection"
            priority = 5
            bcc_emails = None
            idem_key = f"status:{application.id}:{new_status}:{now.isoformat()}"
        elif new_status == INTERVIEW_SCHEDULED:
            subject, text, body = status_changed_email(
                account.full_name, application.job_title, new_status, link, interview_details=interview_details
            )
            kind = "interview_scheduled"
            priority = 1
            bcc_emails = (
                _merge_valid_emails(interview_details.get("interviewerEmail"), interview_details.get("bccEmails"))
                if isinstance(interview_details, dict)
                else None
            )
            idem_key = (
                f"interview:{application.id}:{interview_id}"
                if interview_id
                else f"status:{application.id}:{new_status}:{now.isoformat()}"
            )
        else:
            subject, text, body = status_changed_email(
                account.full_name, application.job_title, new_status, link, interview_details=interview_details
            )
            kind = "status_changed"
            priority = 5
            bcc_emails = None
            idem_key = f"status:{application.id}:{new_status}:{now.isoformat()}"

        queued = enqueue_email(
            db,
            idempotency_key=idem_key,
            to_email=account.email,
            bcc_emails=bcc_emails,
            subject=subject,
            text_body=text,
            html_body=body,
            kind=kind,
            application_id=application.id,
            priority=priority,
            max_attempts=settings.email_queue_max_attempts,
            now=now,
        )
    db.commit()

    if is_new_interview_round and queued is None:
        return False

    if queued is not None:
        sf = _session_factory_from_db(db)
        if background is not None:
            background.add_task(
                run_email_queue_safely,
                sf,
                mailer,
                batch_size=settings.email_queue_batch_size,
                rate_per_second=settings.email_rate_per_second,
            )
        elif settings.email_queue_poll_seconds == 0:
            run_email_queue_safely(
                sf,
                mailer,
                batch_size=settings.email_queue_batch_size,
                rate_per_second=settings.email_rate_per_second,
            )
    return True

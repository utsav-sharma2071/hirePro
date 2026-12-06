"""Operator-only calls about the HR connection (need the X-Admin-Key header)."""
from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from ..config import Settings
from ..deps import get_db, get_mailer, get_settings, require_admin_key
from ..email_queue import get_email_queue_stats, process_email_queue, retry_dead_emails
from ..emailer import Mailer
from ..errors import ApiError
from ..hr_client import HrUnavailable
from ..status_sync import sync_statuses

router = APIRouter(prefix="/admin", tags=["hr-admin"], dependencies=[Depends(require_admin_key)])


@router.post("/sync-statuses")
def sync_statuses_now(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    mailer: Mailer = Depends(get_mailer),
):
    """Pull HR's status changes right now (the timer does this every STATUS_SYNC_SECONDS)."""
    try:
        result = sync_statuses(db, request.app.state.hr_client, mailer, settings).to_dict()
        wake = getattr(request.app.state, "email_wake", None)
        if wake is not None:
            wake.set()
        return result
    except HrUnavailable as exc:
        raise ApiError(502, "HR_UNAVAILABLE", f"Could not read status changes from HR: {exc}")


@router.get("/email-queue")
def email_queue_status(limit: int = 20, db: Session = Depends(get_db)):
    """Queue depth and dead-letter inspection for scalable candidate email delivery."""
    return get_email_queue_stats(db, limit=max(1, min(100, limit)))


@router.post("/email-queue/drain")
def drain_email_queue(
    request: Request,
    settings: Settings = Depends(get_settings),
    mailer: Mailer = Depends(get_mailer),
):
    """Process one batch from the candidate email queue immediately."""
    return process_email_queue(
        request.app.state.session_factory,
        mailer,
        batch_size=settings.email_queue_batch_size,
        rate_per_second=settings.email_rate_per_second,
    )


@router.post("/email-queue/retry-dead")
def retry_dead_letter_emails(request: Request, limit: int = 100, db: Session = Depends(get_db)):
    """Move dead-letter emails back to pending and wake the queue worker."""
    requeued = retry_dead_emails(db, limit=max(1, min(500, limit)))
    wake = getattr(request.app.state, "email_wake", None)
    if wake is not None and requeued > 0:
        wake.set()
    return {"requeued": requeued}

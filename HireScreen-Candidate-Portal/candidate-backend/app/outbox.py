"""Delivers applications to HR from the outbox, so an HR outage never loses an application.

An application and its outbox row are saved together. Delivery is tried right after the candidate applies,
and again on a timer with growing waits (30 s, 1 min, 2 min ... at most 1 hour) until HR accepts it.
Nothing is ever dropped; a stuck item stays visible with its last error.
"""
import json
import logging
import threading
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from .hr_client import HrClient
from .models import Application, HrOutbox
from .security import utcnow
from .uploads import resume_path

logger = logging.getLogger("candidate.outbox")

SOURCE = "Candidate Applied"
_lock = threading.Lock()  # one delivery run at a time, so the same application is never sent twice at once


def build_payload(application: Application) -> Dict[str, Any]:
    account = application.account
    try:
        answers = json.loads(application.answers_json or "{}")
    except ValueError:
        answers = {}
    return {
        "applicationRef": application.public_id,
        "source": SOURCE,
        "jobId": application.job_hr_id,
        "appliedAt": application.created_at.isoformat() + "Z",
        "candidate": {
            "candidateRef": account.public_id,
            "fullName": account.full_name,
            "email": account.email,
            "mobile": account.mobile,
        },
        "answers": answers,
        "resume": {"fileName": application.resume_original_name, "type": application.resume_kind},
    }


def _backoff(attempts: int) -> timedelta:
    return timedelta(seconds=min(30 * 2 ** max(attempts - 1, 0), 3600))


def process_outbox(
    session_factory: sessionmaker,
    client: HrClient,
    upload_dir: Path,
    now: Optional[datetime] = None,
    limit: int = 20,
) -> int:
    """Tries every application that is due. Returns how many were delivered."""
    now = now or utcnow()
    delivered = 0
    with _lock:
        db: Session = session_factory()
        try:
            due = db.scalars(
                select(HrOutbox)
                .where(HrOutbox.state == "pending", HrOutbox.next_attempt_at <= now)
                .order_by(HrOutbox.id)
                .limit(limit)
            ).all()
            for item in due:
                application = item.application
                try:
                    target_path = resume_path(upload_dir, application.resume_stored_name)
                    if application.resume_data is not None and not target_path.is_file():
                        upload_dir.mkdir(parents=True, exist_ok=True)
                        target_path.write_bytes(application.resume_data)
                    hr_id = client.submit_application(build_payload(application), target_path)
                except Exception as exc:
                    item.attempts += 1
                    item.last_error = str(exc)[:300]
                    item.next_attempt_at = now + _backoff(item.attempts)
                    logger.warning("Could not deliver %s to HR (try %s): %s", application.public_id, item.attempts, exc)
                else:
                    item.state, item.sent_at, item.last_error = "sent", now, None
                    item.attempts += 1
                    application.hr_candidate_id = str(hr_id)[:60]
                    delivered += 1
                    logger.info("Delivered %s to HR as %s", application.public_id, hr_id)
                db.commit()
        finally:
            db.close()
    return delivered


def run_outbox_safely(session_factory: sessionmaker, client: HrClient, upload_dir: Path) -> None:
    """Used by background tasks and the timer: problems are logged, never raised."""
    try:
        process_outbox(session_factory, client, upload_dir)
    except Exception:
        logger.exception("Outbox run failed")

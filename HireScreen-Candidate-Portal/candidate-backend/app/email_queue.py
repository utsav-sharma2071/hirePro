"""Persistent, idempotent email queue with pooled SMTP delivery, backoff retries, and dead-letter handling."""
import logging
import os
import random
import threading
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from .emailer import Mailer
from .models import EmailOutbox
from .security import utcnow

logger = logging.getLogger("candidate.email_queue")

_claim_lock = threading.Lock()
DEFAULT_LEASE_SECONDS = 300


def _backoff(attempts: int) -> timedelta:
    base = min(30 * (2 ** max(attempts - 1, 0)), 3600)
    jitter = random.uniform(0, min(15.0, base * 0.1))
    return timedelta(seconds=base + jitter)


def enqueue_email(
    db: Session,
    *,
    idempotency_key: str,
    to_email: str,
    subject: str,
    text_body: str,
    html_body: Optional[str] = None,
    bcc_emails: Optional[str] = None,
    kind: str = "status_changed",
    application_id: Optional[int] = None,
    priority: int = 5,
    max_attempts: int = 8,
    now: Optional[datetime] = None,
) -> Optional[EmailOutbox]:
    """Enqueues an email inside the caller's session idempotently."""
    now = now or utcnow()
    existing = db.scalar(select(EmailOutbox).where(EmailOutbox.idempotency_key == idempotency_key))
    if existing is not None:
        return None
    row = EmailOutbox(
        idempotency_key=idempotency_key[:120],
        application_id=application_id,
        kind=kind[:32],
        to_email=to_email[:254],
        bcc_emails=(bcc_emails or "").strip()[:500] or None,
        subject=subject[:240],
        text_body=text_body,
        html_body=html_body,
        priority=priority,
        state="pending",
        attempts=0,
        max_attempts=max(1, max_attempts),
        next_attempt_at=now,
        created_at=now,
    )
    try:
        with db.begin_nested():
            db.add(row)
            db.flush()
    except IntegrityError:
        return None
    return row


def _claim_due_batch(
    db: Session,
    *,
    batch_size: int,
    worker_id: str,
    now: datetime,
    lease_seconds: int = DEFAULT_LEASE_SECONDS,
) -> List[Tuple[int, str, str, str, Optional[str], Optional[str]]]:
    """Atomically claims due rows and sets a lease so multi-worker deployments do not double-send."""
    dialect = db.bind.dialect.name if db.bind is not None else "sqlite"
    stmt = (
        select(EmailOutbox)
        .where(
            or_(
                (EmailOutbox.state == "pending") & (EmailOutbox.next_attempt_at <= now),
                (EmailOutbox.state == "processing")
                & (EmailOutbox.locked_until.is_not(None))
                & (EmailOutbox.locked_until <= now),
            )
        )
        .order_by(EmailOutbox.priority.asc(), EmailOutbox.id.asc())
        .limit(batch_size)
    )
    if dialect == "postgresql":
        stmt = stmt.with_for_update(skip_locked=True)

    rows = db.scalars(stmt).all()
    if not rows:
        return []
    lease_until = now + timedelta(seconds=lease_seconds)
    payload: List[Tuple[int, str, str, str, Optional[str], Optional[str]]] = []
    for row in rows:
        row.state = "processing"
        row.locked_until = lease_until
        row.locked_by = worker_id[:80]
        payload.append((row.id, row.to_email, row.subject, row.text_body, row.html_body, row.bcc_emails))
    db.commit()
    return payload


def _deliver_batch(
    mailer: Mailer,
    batch: List[Tuple[int, str, str, str, Optional[str], Optional[str]]],
    rate_per_second: float,
) -> List[Tuple[int, Optional[str]]]:
    send_batch = getattr(mailer, "send_batch", None)
    if callable(send_batch):
        return send_batch(batch, rate_per_second=rate_per_second)
    results: List[Tuple[int, Optional[str]]] = []
    for item_id, to_email, subject, text_body, html_body, bcc_emails in batch:
        try:
            if bcc_emails:
                mailer.send(to_email, subject, text_body, html_body, bcc=bcc_emails)
            else:
                mailer.send(to_email, subject, text_body, html_body)
            results.append((item_id, None))
        except Exception as exc:
            results.append((item_id, str(exc)[:500] or type(exc).__name__))
    return results


def process_email_queue(
    session_factory: sessionmaker,
    mailer: Mailer,
    *,
    batch_size: int = 50,
    rate_per_second: float = 10.0,
    worker_id: Optional[str] = None,
    now: Optional[datetime] = None,
    lease_seconds: int = DEFAULT_LEASE_SECONDS,
) -> Dict[str, int]:
    """Claims one due batch, delivers outside DB locks, and updates sent/pending/dead states."""
    current = now or utcnow()
    wid = worker_id or f"worker-{os.getpid()}"

    with _claim_lock:
        db = session_factory()
        try:
            claimed = _claim_due_batch(
                db,
                batch_size=max(1, batch_size),
                worker_id=wid,
                now=current,
                lease_seconds=lease_seconds,
            )
        finally:
            db.close()

    if not claimed:
        return {"claimed": 0, "sent": 0, "retried": 0, "dead": 0}

    results = _deliver_batch(mailer, claimed, rate_per_second)
    result_map = dict(results)
    finish_time = now or utcnow()
    counts = {"claimed": len(claimed), "sent": 0, "retried": 0, "dead": 0}

    db = session_factory()
    try:
        rows = db.scalars(select(EmailOutbox).where(EmailOutbox.id.in_([item[0] for item in claimed]))).all()
        for row in rows:
            err = result_map.get(row.id)
            row.attempts += 1
            row.locked_until = None
            row.locked_by = None
            if err is None:
                row.state = "sent"
                row.sent_at = finish_time
                row.last_error = None
                counts["sent"] += 1
            else:
                row.last_error = err[:500]
                if row.attempts >= row.max_attempts:
                    row.state = "dead"
                    counts["dead"] += 1
                    logger.error("Email queue item %s moved to dead-letter after %s attempts: %s", row.id, row.attempts, err)
                else:
                    row.state = "pending"
                    row.next_attempt_at = finish_time + _backoff(row.attempts)
                    counts["retried"] += 1
                    logger.warning("Email queue item %s retry #%s scheduled: %s", row.id, row.attempts, err)
        db.commit()
    finally:
        db.close()
    return counts


def run_email_queue_safely(
    session_factory: sessionmaker,
    mailer: Mailer,
    *,
    batch_size: int = 50,
    rate_per_second: float = 10.0,
) -> Dict[str, int]:
    """Background worker wrapper: logs exceptions instead of crashing the loop."""
    try:
        return process_email_queue(
            session_factory,
            mailer,
            batch_size=batch_size,
            rate_per_second=rate_per_second,
        )
    except Exception:
        logger.exception("Email queue worker failed")
        return {"claimed": 0, "sent": 0, "retried": 0, "dead": 0}


def get_email_queue_stats(db: Session, limit: int = 20) -> Dict[str, Any]:
    rows = db.execute(select(EmailOutbox.state, func.count()).group_by(EmailOutbox.state)).all()
    counts = {"pending": 0, "processing": 0, "sent": 0, "dead": 0}
    for state, count in rows:
        if state in counts:
            counts[state] = int(count)
    dead_items = db.scalars(
        select(EmailOutbox).where(EmailOutbox.state == "dead").order_by(EmailOutbox.id.desc()).limit(limit)
    ).all()
    return {
        **counts,
        "total": sum(counts.values()),
        "recentDead": [
            {
                "id": item.id,
                "kind": item.kind,
                "to": item.to_email,
                "subject": item.subject,
                "attempts": item.attempts,
                "lastError": item.last_error,
                "createdAt": item.created_at.isoformat() + "Z",
            }
            for item in dead_items
        ],
    }


def retry_dead_emails(db: Session, limit: int = 100) -> int:
    now = utcnow()
    rows = db.scalars(
        select(EmailOutbox).where(EmailOutbox.state == "dead").order_by(EmailOutbox.id.asc()).limit(limit)
    ).all()
    for row in rows:
        row.state = "pending"
        row.attempts = 0
        row.next_attempt_at = now
        row.locked_until = None
        row.locked_by = None
        row.last_error = None
    db.commit()
    return len(rows)

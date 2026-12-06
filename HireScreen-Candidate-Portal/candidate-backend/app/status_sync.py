"""Pulls status changes from HR and applies them to the candidate's applications.

Rules:
- HR is asked for changes since the last one we processed (minus a small overlap so nothing falls in a gap).
  Because of the overlap the same change can arrive twice; that is harmless (an unchanged status sends no email).
- If HR changed one application several times, only its LATEST change counts, so an overlap can never replay old
  statuses or send a candidate a stream of outdated emails.
- A change for an application we do not know, or with a status we do not understand, is skipped.
- If HR is unreachable, nothing changes and the next run tries again from the same point.
"""
import logging
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from .config import Settings
from .emailer import Mailer
from .hr_client import HrClient, HrUnavailable
from .models import Application, StatusSyncState
from .security import utcnow
from .status_updates import apply_hr_status
from .statuses import map_hr_status

logger = logging.getLogger("candidate.status")

OVERLAP = timedelta(seconds=60)
MAX_CHANGES_PER_RUN = 5000


@dataclass
class StatusSyncResult:
    received: int = 0  # entries HR sent
    applied: int = 0  # applications whose status really changed
    unchanged: int = 0  # already showing that status
    unknown: int = 0  # not one of our applications, or a status we do not understand
    failed: int = 0

    def to_dict(self) -> dict:
        return asdict(self)


def parse_time(value: Any) -> Optional[datetime]:
    """HR's time as a naive UTC datetime, or None if it cannot be read."""
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        return None
    if moment.tzinfo is not None:
        moment = moment.astimezone(timezone.utc).replace(tzinfo=None)
    return moment


def format_time(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def _state(db: Session) -> StatusSyncState:
    state = db.get(StatusSyncState, 1)
    if state is None:
        state = StatusSyncState(id=1, changes_seen=0)
        db.add(state)
        db.flush()
    return state


def _latest_per_application(changes: List[Any]) -> Tuple[List[Tuple[str, Any, Optional[dict]]], int]:
    """Keeps only the newest change of each application. Returns ([(ref, hrStatus, interviewDetails)], number_of_bad_entries)."""
    newest: Dict[str, Tuple[datetime, int, Any, Optional[dict]]] = {}
    bad = 0
    for position, change in enumerate(changes):
        if not isinstance(change, dict) or not isinstance(change.get("applicationRef"), str) or not change["applicationRef"].strip():
            bad += 1
            continue
        moment = parse_time(change.get("changedAt")) or datetime.min
        key = change["applicationRef"].strip()
        iv = change.get("interviewDetails") if isinstance(change.get("interviewDetails"), dict) else None
        if key not in newest or (moment, position) >= newest[key][:2]:
            newest[key] = (moment, position, change.get("hrStatus"), iv)
    ordered = sorted(newest.items(), key=lambda item: item[1][:2])
    return [(ref, value[2], value[3]) for ref, value in ordered], bad


def sync_statuses(db: Session, client: HrClient, mailer: Mailer, settings: Settings) -> StatusSyncResult:
    state = _state(db)
    state.last_attempt_at = utcnow()
    cursor = parse_time(state.cursor)
    since = format_time(cursor - OVERLAP) if cursor else ""
    try:
        changes = client.fetch_status_changes(since)
    except HrUnavailable as exc:
        state.last_error = str(exc)[:300]
        db.commit()
        raise
    if not isinstance(changes, list):
        state.last_error = "HR sent status changes in an unexpected shape"
        db.commit()
        raise HrUnavailable(state.last_error)
    changes = changes[:MAX_CHANGES_PER_RUN]

    result = StatusSyncResult(received=len(changes))
    latest, bad = _latest_per_application(changes)
    result.unknown += bad
    for ref, hr_status, interview_details in latest:
        if len(ref) > 20 or map_hr_status(hr_status) is None:  # not one of our ids, or a status we do not understand
            result.unknown += 1
            continue
        application = db.scalar(select(Application).where(Application.public_id == ref))
        if application is None:
            result.unknown += 1
            continue
        try:
            if apply_hr_status(db, application, hr_status, mailer, settings, None, interview_details=interview_details):
                result.applied += 1
            else:
                result.unchanged += 1
        except Exception:
            db.rollback()
            result.failed += 1
            logger.exception("Could not apply the HR status change for %s", ref)

    if result.failed == 0:  # only move forward when everything was handled, otherwise try the same changes again
        times = [t for t in (parse_time(c.get("changedAt")) for c in changes if isinstance(c, dict)) if t]
        newest = max(times) if times else None
        if newest and (cursor is None or newest > cursor):
            state.cursor = format_time(newest)
        state.last_success_at, state.last_error = utcnow(), None
    else:
        state.last_error = f"{result.failed} status change(s) could not be applied"
    state.changes_seen = (state.changes_seen or 0) + result.received
    db.commit()
    return result


def run_status_sync_safely(session_factory: sessionmaker, client: HrClient, mailer: Mailer, settings: Settings) -> None:
    """Used by the background timer: problems are logged, never raised."""
    db = session_factory()
    try:
        result = sync_statuses(db, client, mailer, settings)
        if result.received:
            logger.info("Status sync done: %s", result.to_dict())
    except HrUnavailable as exc:
        logger.warning("Status sync skipped, HR not available: %s", exc)
    except Exception:
        db.rollback()
        logger.exception("Status sync failed")
    finally:
        db.close()

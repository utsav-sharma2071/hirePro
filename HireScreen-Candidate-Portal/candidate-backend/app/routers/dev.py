"""DEVELOPMENT ONLY: pretend to be HR and change an application's status, to demo the whole flow.

The router is only attached when APP_ENV=development (see factory.py), so in production these URLs do not exist (404).
It also needs the secret header X-Admin-Key (the same SYNC_ADMIN_KEY used for "sync now").
"""
import hmac
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Header
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import Settings
from ..deps import get_db, get_mailer, get_settings
from ..emailer import Mailer
from ..errors import ApiError
from ..models import Application
from ..status_updates import apply_hr_status

router = APIRouter(prefix="/dev", tags=["dev-only"])


class HrStatusBody(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    hrStatus: str


@router.post("/applications/{public_id}/hr-status")
def simulate_hr_status(
    public_id: str,
    body: HrStatusBody,
    background: BackgroundTasks,
    x_admin_key: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    mailer: Mailer = Depends(get_mailer),
):
    """Body: {"hrStatus": "Shortlisted"}. Use HR's own words: New, On Hold, Shortlisted, Interview Scheduled, Selected, Rejected."""
    if not settings.sync_admin_key or not x_admin_key or not hmac.compare_digest(
        x_admin_key.encode("utf-8"), settings.sync_admin_key.encode("utf-8")
    ):
        raise ApiError(403, "FORBIDDEN", "Wrong admin key.")

    application = db.scalar(select(Application).where(Application.public_id == public_id))
    if application is None:
        raise ApiError(404, "APPLICATION_NOT_FOUND", "No application with this id.")

    changed = apply_hr_status(db, application, body.hrStatus, mailer, settings, background)
    return {"id": application.public_id, "status": application.status, "changed": changed}

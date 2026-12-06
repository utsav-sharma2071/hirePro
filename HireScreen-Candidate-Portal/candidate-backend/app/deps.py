import hmac
from typing import Iterator, Optional

import jwt
from fastapi import Depends, Header, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import Settings
from .emailer import Mailer
from .errors import ApiError
from .models import Account
from .rate_limit import RateLimiter
from .security import decode_access_token


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_mailer(request: Request) -> Mailer:
    return request.app.state.mailer


def get_limiter(request: Request) -> RateLimiter:
    return request.app.state.limiter


def get_db(request: Request) -> Iterator[Session]:
    db = request.app.state.session_factory()
    try:
        yield db
    finally:
        db.close()


def client_ip(request: Request) -> str:
    # Behind a reverse proxy this is the proxy's address; see README (deployment) before going live.
    return request.client.host if request.client else "unknown"


def get_current_account(
    request: Request,
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> Account:
    settings: Settings = request.app.state.settings
    if not authorization or not authorization.lower().startswith("bearer "):
        raise ApiError(401, "UNAUTHORIZED", "Please sign in to continue.")
    token = authorization[7:].strip()
    try:
        payload = decode_access_token(settings.secret_key, token)
    except jwt.PyJWTError:
        raise ApiError(401, "UNAUTHORIZED", "Your session has expired. Please sign in again.")

    account = db.scalar(select(Account).where(Account.public_id == payload["sub"]))
    if account is None or not account.email_verified or account.token_version != payload.get("tv"):
        raise ApiError(401, "UNAUTHORIZED", "Your session has expired. Please sign in again.")
    return account


def require_admin_key(
    x_admin_key: Optional[str] = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> None:
    """For operator-only calls (SYNC_ADMIN_KEY in the X-Admin-Key header)."""
    if not settings.sync_admin_key:
        raise ApiError(403, "SYNC_DISABLED", "This call is switched off. Set SYNC_ADMIN_KEY to use it.")
    if not x_admin_key or not hmac.compare_digest(x_admin_key.encode("utf-8"), settings.sync_admin_key.encode("utf-8")):
        raise ApiError(403, "FORBIDDEN", "Wrong admin key.")

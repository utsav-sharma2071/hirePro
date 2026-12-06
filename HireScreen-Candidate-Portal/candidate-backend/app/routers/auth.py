"""Candidate Account Service: sign up, verify email, sign in, forgot / reset password."""
from datetime import timedelta
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Request
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..config import Settings
from ..deps import client_ip, get_current_account, get_db, get_limiter, get_mailer, get_settings
from ..emailer import Mailer, password_reset_email, send_safely, verification_email
from ..errors import ApiError
from ..models import Account, AuthToken
from ..rate_limit import RateLimiter
from ..security import (
    DUMMY_HASH,
    create_access_token,
    hash_password,
    hash_token,
    new_token,
    now_ms,
    utcnow,
    verify_password,
)
from ..validators import (
    normalise_email,
    normalise_mobile,
    normalise_name,
    validate_email,
    validate_password,
    validate_signup,
)

router = APIRouter(prefix="/auth", tags=["auth"])

PURPOSE_VERIFY = "verify_email"
PURPOSE_RESET = "reset_password"


# ---------- request bodies (plain strings; the rules live in validators.py) ----------

class SignupIn(BaseModel):
    fullName: str = ""
    email: str = ""
    mobile: str = ""
    password: str = ""


class LoginIn(BaseModel):
    email: str = ""
    password: str = ""


class EmailIn(BaseModel):
    email: str = ""


class TokenIn(BaseModel):
    token: str = ""


class ResetPasswordIn(BaseModel):
    token: str = ""
    password: str = ""


# ---------- helpers ----------

def _user_payload(account: Account) -> dict:
    return {"id": account.public_id, "name": account.full_name, "email": account.email}


def _issue_token(db: Session, account: Account, purpose: str, valid_for: timedelta) -> str:
    """Creates a fresh one-time token; older unused ones of the same kind stop working."""
    db.execute(delete(AuthToken).where(AuthToken.account_id == account.id, AuthToken.purpose == purpose))
    raw, token_hash = new_token()
    db.add(AuthToken(account_id=account.id, purpose=purpose, token_hash=token_hash, expires_at=utcnow() + valid_for))
    return raw


def _frontend_link(settings: Settings, path: str, token: str) -> str:
    return f"{settings.frontend_url.rstrip('/')}{path}?token={token}"


def _check_rate(limiter: RateLimiter, key: str, limit: int, window_seconds: int) -> None:
    if not limiter.allow(key, limit, window_seconds):
        raise ApiError(429, "RATE_LIMITED", "Too many requests. Please wait a few minutes and try again.")


def _queue_verification_email(background: BackgroundTasks, mailer: Mailer, settings: Settings, account: Account, raw: str) -> None:
    link = _frontend_link(settings, "/verify-email/confirm", raw)
    subject, text, body = verification_email(account.full_name, link, settings.verify_token_hours)
    background.add_task(send_safely, mailer, account.email, subject, text, body)


# ---------- endpoints ----------

@router.post("/signup", status_code=201)
def signup(
    body: SignupIn,
    request: Request,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    mailer: Mailer = Depends(get_mailer),
    limiter: RateLimiter = Depends(get_limiter),
):
    _check_rate(limiter, f"signup:{client_ip(request)}", settings.signup_limit_per_hour, 3600)

    errors = validate_signup(body.fullName, body.email, body.mobile, body.password)
    if errors:
        raise ApiError(400, "VALIDATION_ERROR", next(iter(errors.values())), errors)

    email = normalise_email(body.email)
    account = db.scalar(select(Account).where(Account.email == email))
    if account is not None and account.email_verified:
        raise ApiError(409, "EMAIL_EXISTS", "An account with this email already exists. Please sign in instead.")

    if account is None:
        account = Account(
            full_name=normalise_name(body.fullName),
            email=email,
            mobile=normalise_mobile(body.mobile),
            password_hash=hash_password(body.password),
        )
        db.add(account)
        db.flush()
        account.public_id = f"HS-CAN-{10000 + account.id}"
    else:
        # Still unverified (e.g. "Change email address" or a second attempt): replace the pending details.
        account.full_name = normalise_name(body.fullName)
        account.mobile = normalise_mobile(body.mobile)
        account.password_hash = hash_password(body.password)
        account.failed_attempts = 0
        account.locked_until = None

    raw = _issue_token(db, account, PURPOSE_VERIFY, timedelta(hours=settings.verify_token_hours))
    db.commit()
    _queue_verification_email(background, mailer, settings, account, raw)
    return {"email": account.email, "sentAt": now_ms()}


@router.post("/resend-verification")
def resend_verification(
    body: EmailIn,
    request: Request,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    mailer: Mailer = Depends(get_mailer),
    limiter: RateLimiter = Depends(get_limiter),
):
    email = normalise_email(body.email)
    if validate_email(email):
        raise ApiError(400, "VALIDATION_ERROR", "Enter a valid email address, for example name@example.com.")

    _check_rate(limiter, f"resend-ip:{client_ip(request)}", 20, 3600)
    # Same answer whether or not the account exists, so this cannot be used to find out who has an account.
    if not limiter.allow(f"resend:{email}", 1, settings.resend_cooldown_seconds):
        raise ApiError(429, "RATE_LIMITED", "Please wait a moment before requesting another email.")

    account = db.scalar(select(Account).where(Account.email == email))
    if account is not None and not account.email_verified:
        raw = _issue_token(db, account, PURPOSE_VERIFY, timedelta(hours=settings.verify_token_hours))
        db.commit()
        _queue_verification_email(background, mailer, settings, account, raw)
    return {"sentAt": now_ms()}


@router.post("/verify-email")
def verify_email(body: TokenIn, db: Session = Depends(get_db)):
    token = (body.token or "").strip()
    row = db.scalar(
        select(AuthToken).where(AuthToken.token_hash == hash_token(token), AuthToken.purpose == PURPOSE_VERIFY)
    ) if token else None
    if row is None:
        raise ApiError(400, "INVALID_TOKEN", "This verification link is invalid or has expired.")

    account = row.account
    if row.used_at is not None:
        if account.email_verified:  # opening the link twice is harmless
            return {"ok": True}
        raise ApiError(400, "INVALID_TOKEN", "This verification link is invalid or has expired.")
    if row.expires_at < utcnow():
        raise ApiError(400, "TOKEN_EXPIRED", "This verification link has expired. Sign in to get a new one.")

    row.used_at = utcnow()
    account.email_verified = True
    account.verified_at = utcnow()
    db.commit()
    return {"ok": True}


@router.post("/login")
def login(
    body: LoginIn,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    limiter: RateLimiter = Depends(get_limiter),
):
    _check_rate(limiter, f"login:{client_ip(request)}", settings.login_limit_per_10_min, 600)

    email = normalise_email(body.email)
    password = body.password or ""
    account = db.scalar(select(Account).where(Account.email == email)) if email else None

    if account is not None and account.locked_until is not None and account.locked_until > utcnow():
        minutes = max(1, int((account.locked_until - utcnow()).total_seconds() // 60) + 1)
        raise ApiError(429, "TOO_MANY_ATTEMPTS", f"Too many failed sign-in attempts. Please try again in {minutes} minutes.")

    password_ok = verify_password(password, account.password_hash if account else DUMMY_HASH)
    if account is None or not password_ok:
        if account is not None:
            account.failed_attempts += 1
            if account.failed_attempts >= settings.max_failed_logins:
                account.locked_until = utcnow() + timedelta(minutes=settings.lockout_minutes)
                account.failed_attempts = 0
            db.commit()
        raise ApiError(401, "INVALID_CREDENTIALS", "Incorrect email or password. Please try again.")

    if not account.email_verified:
        raise ApiError(403, "EMAIL_NOT_VERIFIED", "Please verify your email address to continue.")

    account.failed_attempts = 0
    account.locked_until = None
    account.last_login_at = utcnow()
    db.commit()

    token = create_access_token(settings.secret_key, account.public_id, account.token_version, settings.access_token_minutes)
    return {"token": token, "user": _user_payload(account)}


@router.post("/forgot-password")
def forgot_password(
    body: EmailIn,
    request: Request,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    mailer: Mailer = Depends(get_mailer),
    limiter: RateLimiter = Depends(get_limiter),
):
    email = normalise_email(body.email)
    if validate_email(email):
        raise ApiError(400, "VALIDATION_ERROR", "Enter a valid email address, for example name@example.com.")

    _check_rate(limiter, f"forgot-ip:{client_ip(request)}", 20, 3600)
    # Always the same response; a repeat request inside the cooldown is quietly ignored.
    if limiter.allow(f"forgot:{email}", 1, settings.forgot_cooldown_seconds):
        account = db.scalar(select(Account).where(Account.email == email))
        if account is not None and account.email_verified:
            raw = _issue_token(db, account, PURPOSE_RESET, timedelta(minutes=settings.reset_token_minutes))
            db.commit()
            link = _frontend_link(settings, "/reset-password", raw)
            subject, text, html_body = password_reset_email(account.full_name, link, settings.reset_token_minutes)
            background.add_task(send_safely, mailer, account.email, subject, text, html_body)
    return {"ok": True}


@router.post("/reset-password")
def reset_password(body: ResetPasswordIn, db: Session = Depends(get_db)):
    password_error = validate_password(body.password)
    if password_error:
        raise ApiError(400, "VALIDATION_ERROR", password_error, {"password": password_error})

    token = (body.token or "").strip()
    row = db.scalar(
        select(AuthToken).where(AuthToken.token_hash == hash_token(token), AuthToken.purpose == PURPOSE_RESET)
    ) if token else None
    if row is None or row.used_at is not None:
        raise ApiError(400, "INVALID_TOKEN", "This password reset link is invalid or has expired.")
    if row.expires_at < utcnow():
        raise ApiError(400, "TOKEN_EXPIRED", "This password reset link has expired. Please request a new one.")

    account = row.account
    account.password_hash = hash_password(body.password)
    account.token_version += 1  # signs the candidate out everywhere
    account.failed_attempts = 0
    account.locked_until = None
    account.email_verified = True  # they proved they own the mailbox
    row.used_at = utcnow()
    db.commit()
    return {"ok": True}


@router.get("/me")
def me(account: Account = Depends(get_current_account)):
    return _user_payload(account)

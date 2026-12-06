from datetime import datetime
import json
from typing import List, Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, LargeBinary, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from .security import utcnow


class Base(DeclarativeBase):
    pass


class Account(Base):
    """A candidate login. Candidates only ever see their own account; there is no profile page."""

    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    public_id: Mapped[Optional[str]] = mapped_column(String(20), unique=True, nullable=True)  # e.g. HS-CAN-10001
    full_name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    mobile: Mapped[str] = mapped_column(String(15))
    password_hash: Mapped[str] = mapped_column(String(255))
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    token_version: Mapped[int] = mapped_column(Integer, default=0)  # bumped on password reset to end old sessions
    failed_attempts: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class AuthToken(Base):
    """One-time links sent by email. Only a hash of the token is stored."""

    __tablename__ = "auth_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), index=True)
    purpose: Mapped[str] = mapped_column(String(20))  # "verify_email" or "reset_password"
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    used_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    account: Mapped[Account] = relationship()


class Job(Base):
    """A copy of an HR job. Read-only for candidates: only the job sync writes to this table."""

    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    hr_job_id: Mapped[str] = mapped_column(String(50), unique=True, index=True)  # e.g. REQ-201
    title: Mapped[str] = mapped_column(String(200))
    department: Mapped[str] = mapped_column(String(120), default="")
    location: Mapped[str] = mapped_column(String(200), default="")  # shown on the card
    location_short: Mapped[str] = mapped_column(String(120), default="")  # used by the location filter
    employment_type: Mapped[str] = mapped_column(String(30), default="Full-time")
    experience: Mapped[str] = mapped_column(String(60), default="")
    education: Mapped[str] = mapped_column(String(300), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    skills_json: Mapped[str] = mapped_column(Text, default="[]")  # list of tags, stored as JSON text
    is_open: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    posted_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    @property
    def skills(self) -> List[str]:
        try:
            value = json.loads(self.skills_json or "[]")
        except ValueError:
            return []
        return [str(v) for v in value] if isinstance(value, list) else []


class SyncState(Base):
    """One row (id = 1): how the last job sync with HR went."""

    __tablename__ = "sync_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_attempt_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    last_success_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    last_error: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    jobs_seen: Mapped[int] = mapped_column(Integer, default=0)


class StatusSyncState(Base):
    """One row (id = 1): how far we have read HR's status changes, and how the last pull went."""

    __tablename__ = "status_sync_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    cursor: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)  # newest HR change time we have processed
    last_attempt_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    last_success_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    last_error: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    changes_seen: Mapped[int] = mapped_column(Integer, default=0)


class Application(Base):
    """One candidate's application to one job. Candidates can reapply to the same job 3 months after rejection."""

    __tablename__ = "applications"
    __table_args__ = (Index("ix_applications_account_job", "account_id", "job_id", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    public_id: Mapped[Optional[str]] = mapped_column(String(20), unique=True, nullable=True)  # e.g. HS-APP-10001
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), index=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id"), index=True)
    # Copied at apply time so My Applications still shows them if the job is closed or renamed later.
    job_hr_id: Mapped[str] = mapped_column(String(50))
    job_title: Mapped[str] = mapped_column(String(200))
    job_department: Mapped[str] = mapped_column(String(120), default="")
    job_location: Mapped[str] = mapped_column(String(200), default="")

    status: Mapped[str] = mapped_column(String(30), default="Application received")
    status_updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    answers_json: Mapped[str] = mapped_column(Text, default="{}")  # questionnaire answers (private)
    resume_stored_name: Mapped[str] = mapped_column(String(80))  # random name on disk, e.g. 3f9a...c1.pdf
    resume_original_name: Mapped[str] = mapped_column(String(120))  # cleaned, for display to HR only
    resume_kind: Mapped[str] = mapped_column(String(10))  # "pdf" or "docx"
    resume_size: Mapped[int] = mapped_column(Integer, default=0)
    resume_data: Mapped[Optional[bytes]] = mapped_column(LargeBinary, nullable=True)  # persisted in DB for stateless hosts
    hr_candidate_id: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)  # HR's id, once HR has it

    account: Mapped[Account] = relationship()
    job: Mapped[Job] = relationship()


class HrOutbox(Base):
    """Applications waiting to be delivered to HR. A row is created together with the application,
    so if HR is down nothing is lost: delivery is retried until it works."""

    __tablename__ = "hr_outbox"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    application_id: Mapped[int] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"), unique=True)
    state: Mapped[str] = mapped_column(String(10), default="pending", index=True)  # "pending" or "sent"
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_error: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    application: Mapped[Application] = relationship()


class EmailOutbox(Base):
    """Persistent, idempotent queue for candidate notification emails at scale."""

    __tablename__ = "email_outbox"
    __table_args__ = (Index("ix_email_outbox_due", "state", "next_attempt_at", "priority"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    idempotency_key: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    application_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("applications.id", ondelete="SET NULL"), nullable=True, index=True
    )
    kind: Mapped[str] = mapped_column(String(32), default="status_changed", index=True)
    to_email: Mapped[str] = mapped_column(String(254))
    bcc_emails: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    subject: Mapped[str] = mapped_column(String(240))
    text_body: Mapped[str] = mapped_column(Text)
    html_body: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    priority: Mapped[int] = mapped_column(Integer, default=5)
    state: Mapped[str] = mapped_column(String(16), default="pending", index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, default=8)
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    locked_until: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    locked_by: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    last_error: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

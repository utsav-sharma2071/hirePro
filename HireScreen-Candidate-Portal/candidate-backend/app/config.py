"""Settings, read from environment variables (and a local .env file in development)."""
import logging
import os
import secrets
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Dict, Optional, Tuple

logger = logging.getLogger("candidate.config")

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
NEON_ENV_FILE = ENV_FILE.parent.parent / ".env.local"


class ConfigError(RuntimeError):
    pass


def _read_env_file(path: Path) -> Dict[str, str]:
    values: Dict[str, str] = {}
    if not path.exists():
        return values
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        values[key.strip()] = value
    return values


@dataclass(frozen=True)
class Settings:
    app_env: str = "development"
    secret_key: str = ""
    database_url: str = "sqlite:///./candidate.db"
    database_url_unpooled: str = ""
    frontend_url: str = "http://localhost:5173"
    extra_cors_origins: Tuple[str, ...] = ()

    access_token_minutes: int = 480
    verify_token_hours: int = 24
    reset_token_minutes: int = 60
    max_failed_logins: int = 5
    lockout_minutes: int = 15
    resend_cooldown_seconds: int = 30
    forgot_cooldown_seconds: int = 60

    # Per client IP
    signup_limit_per_hour: int = 10
    login_limit_per_10_min: int = 30

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "HireScreen Careers <no-reply@localhost>"
    smtp_security: str = "starttls"
    resend_api_key: str = ""
    brevo_api_key: str = ""

    # Job board (copy of HR jobs)
    job_location_keywords: Tuple[str, ...] = ()  # show only jobs whose main location contains one of these words; empty = all jobs
    jobs_sync_minutes: int = 5  # how often to pull jobs from HR; 0 = never (use "sync now")
    jobs_source_file: str = "sample_hr_jobs.json"  # stand-in for HR until the HR connection exists
    sync_admin_key: str = ""  # secret for the "sync now" call; empty = "sync now" is switched off

    # Applications
    upload_dir: str = "storage/resumes"  # private folder for resumes (never served to the web)
    hr_inbox_dir: str = "storage/hr_inbox"  # stand-in for HR: applications "sent to HR" land here for now
    outbox_retry_seconds: int = 30  # how often unsent applications are retried; 0 = never retry automatically
    apply_limit_per_hour: int = 20  # applications one candidate can submit per hour

    # Email queue (reliable async & bulk delivery with backoff + dead-letter queue)
    email_queue_poll_seconds: int = 5  # 0 = flush synchronously on enqueue (used in unit tests)
    email_queue_batch_size: int = 50
    email_queue_max_attempts: int = 8
    email_rate_per_second: float = 10.0

    # Connection to the real HR system. Leave hr_base_url empty to keep using the file-based stand-in.
    hr_base_url: str = ""  # e.g. http://localhost:8002 (simulator) or https://hr.example.com
    hr_shared_secret: str = ""  # same value in the HR system's .env; never sent over the wire
    hr_timeout_seconds: int = 15
    status_sync_seconds: int = 60  # how often HR's status changes are pulled; 0 = only with "sync statuses now"

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @property
    def cors_origins(self) -> list:
        origins = [self.frontend_url.rstrip("/")]
        origins.extend(o.rstrip("/") for o in self.extra_cors_origins if o)
        return origins


def _int(env: Dict[str, str], key: str, default: int) -> int:
    raw = env.get(key, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ConfigError(f"{key} must be a whole number, got {raw!r}") from exc


def _database_url(value: str) -> str:
    if value.startswith("postgres://"):
        return "postgresql+psycopg://" + value[len("postgres://"):]
    if value.startswith("postgresql://"):
        return "postgresql+psycopg://" + value[len("postgresql://"):]
    return value


def load_settings(overrides: Optional[dict] = None, env_file: Optional[Path] = ENV_FILE) -> Settings:
    env: Dict[str, str] = {}
    if env_file is not None:
        env.update(_read_env_file(env_file))
        if env_file == ENV_FILE:
            for key, value in _read_env_file(NEON_ENV_FILE).items():
                if key in ("DATABASE_URL", "DATABASE_URL_UNPOOLED") and value.strip():
                    env[key] = value.strip()
    env.update({k: v for k, v in os.environ.items()})  # real environment variables win

    extra = tuple(o.strip() for o in env.get("CORS_ORIGINS", "").split(",") if o.strip())
    settings = Settings(
        app_env=env.get("APP_ENV", "development").strip() or "development",
        secret_key=env.get("SECRET_KEY", "").strip(),
        database_url=_database_url(env.get("DATABASE_URL", "").strip() or "sqlite:///./candidate.db"),
        database_url_unpooled=_database_url(env.get("DATABASE_URL_UNPOOLED", "").strip()),
        frontend_url=env.get("FRONTEND_URL", "").strip() or "http://localhost:5173",
        extra_cors_origins=extra,
        smtp_host=env.get("SMTP_HOST", "").strip(),
        smtp_port=_int(env, "SMTP_PORT", 587),
        smtp_user=env.get("SMTP_USER", "").strip(),
        smtp_password=env.get("SMTP_PASSWORD", ""),
        smtp_from=env.get("SMTP_FROM", "").strip() or "HireScreen Careers <no-reply@localhost>",
        smtp_security=(env.get("SMTP_SECURITY", "starttls").strip().lower() or "starttls"),
        resend_api_key=env.get("RESEND_API_KEY", "").strip(),
        brevo_api_key=env.get("BREVO_API_KEY", "").strip(),
        jobs_sync_minutes=_int(env, "JOBS_SYNC_MINUTES", 5),
        jobs_source_file=env.get("JOBS_SOURCE_FILE", "").strip() or "sample_hr_jobs.json",
        sync_admin_key=env.get("SYNC_ADMIN_KEY", "").strip(),
        job_location_keywords=tuple(k.strip() for k in env.get("JOB_LOCATION_KEYWORDS", "").split(",") if k.strip()),
        upload_dir=env.get("UPLOAD_DIR", "").strip() or "storage/resumes",
        hr_inbox_dir=env.get("HR_INBOX_DIR", "").strip() or "storage/hr_inbox",
        outbox_retry_seconds=_int(env, "OUTBOX_RETRY_SECONDS", 30),
        hr_base_url=env.get("HR_BASE_URL", "").strip().rstrip("/"),
        hr_shared_secret=env.get("HR_SHARED_SECRET", "").strip(),
        hr_timeout_seconds=_int(env, "HR_TIMEOUT_SECONDS", 15),
        status_sync_seconds=_int(env, "STATUS_SYNC_SECONDS", 60),
        email_queue_poll_seconds=_int(env, "EMAIL_QUEUE_POLL_SECONDS", 5),
        email_queue_batch_size=max(1, _int(env, "EMAIL_QUEUE_BATCH_SIZE", 50)),
        email_queue_max_attempts=max(1, _int(env, "EMAIL_QUEUE_MAX_ATTEMPTS", 8)),
        email_rate_per_second=float(env.get("EMAIL_RATE_PER_SECOND", "10").strip() or "10"),
    )
    if overrides:
        settings = replace(settings, **overrides)

    if settings.smtp_security not in ("starttls", "ssl", "none"):
        raise ConfigError("SMTP_SECURITY must be starttls, ssl or none")

    if not settings.secret_key:
        if settings.is_production:
            raise ConfigError("SECRET_KEY is required when APP_ENV=production")
        logger.warning("SECRET_KEY is not set: using a temporary key. Logins will reset when the server restarts.")
        settings = replace(settings, secret_key=secrets.token_urlsafe(48))
    elif settings.is_production and len(settings.secret_key) < 32:
        raise ConfigError("SECRET_KEY must be at least 32 characters in production")

    if settings.is_production and not settings.smtp_host and not settings.resend_api_key and not settings.brevo_api_key:
        raise ConfigError("SMTP_HOST, RESEND_API_KEY, or BREVO_API_KEY is required when APP_ENV=production")

    if settings.hr_base_url:
        if not settings.hr_base_url.lower().startswith(("http://", "https://")):
            raise ConfigError("HR_BASE_URL must start with http:// or https://")
        if len(settings.hr_shared_secret) < 16:
            raise ConfigError("HR_SHARED_SECRET (at least 16 characters, the same as in the HR system) is required when HR_BASE_URL is set")
        if settings.is_production and not settings.hr_base_url.lower().startswith("https://"):
            raise ConfigError("HR_BASE_URL must use https:// when APP_ENV=production")

    return settings

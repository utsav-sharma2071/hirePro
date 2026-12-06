import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from .config import Settings, load_settings
from .database import make_engine, make_session_factory
from .email_queue import run_email_queue_safely
from .emailer import Mailer, build_mailer
from .errors import register_error_handlers
from .hr_client import FileHrClient, HrClient, SignedHrClient
from .job_sync import run_sync_safely
from .outbox import run_outbox_safely
from .rate_limit import RateLimiter
from .status_sync import run_status_sync_safely
from .routers import applications, auth, dev, hr_admin, jobs
from .uploads import resolve_dir

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


async def _poll_jobs(app: FastAPI) -> None:
    """Pull jobs from HR now, then again every JOBS_SYNC_MINUTES minutes."""
    minutes = app.state.settings.jobs_sync_minutes
    while True:
        await asyncio.to_thread(
            run_sync_safely, app.state.session_factory, app.state.hr_client, app.state.settings.job_location_keywords
        )
        await asyncio.sleep(minutes * 60)


async def _poll_outbox(app: FastAPI) -> None:
    """Retry applications that HR has not accepted yet."""
    settings = app.state.settings
    while True:
        await asyncio.to_thread(run_outbox_safely, app.state.session_factory, app.state.hr_client, resolve_dir(settings.upload_dir))
        await asyncio.sleep(settings.outbox_retry_seconds)


async def _poll_statuses(app: FastAPI) -> None:
    """Pull status changes made by HR, and tell the candidates."""
    settings = app.state.settings
    while True:
        await asyncio.to_thread(
            run_status_sync_safely, app.state.session_factory, app.state.hr_client, app.state.mailer, settings
        )
        if getattr(app.state, "email_wake", None) is not None:
            app.state.email_wake.set()
        await asyncio.sleep(settings.status_sync_seconds)


async def _poll_email_queue(app: FastAPI) -> None:
    """Drain queued candidate notification emails in pooled batches."""
    settings = app.state.settings
    wake: asyncio.Event = app.state.email_wake
    while True:
        stats = await asyncio.to_thread(
            run_email_queue_safely,
            app.state.session_factory,
            app.state.mailer,
            batch_size=settings.email_queue_batch_size,
            rate_per_second=settings.email_rate_per_second,
        )
        if stats.get("claimed", 0) >= settings.email_queue_batch_size:
            continue
        wake.clear()
        try:
            await asyncio.wait_for(wake.wait(), timeout=settings.email_queue_poll_seconds)
        except asyncio.TimeoutError:
            pass


def build_hr_client(settings: Settings) -> HrClient:
    """The real signed client when HR_BASE_URL is set, otherwise the file-based stand-in."""
    if settings.hr_base_url:
        return SignedHrClient(settings.hr_base_url, settings.hr_shared_secret, timeout=settings.hr_timeout_seconds)
    return FileHrClient(settings.jobs_source_file, settings.hr_inbox_dir)


def create_app(
    settings: Optional[Settings] = None,
    mailer: Optional[Mailer] = None,
    hr_client: Optional[HrClient] = None,
) -> FastAPI:
    settings = settings or load_settings()
    docs = not settings.is_production

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        tasks = []
        if settings.jobs_sync_minutes > 0:
            tasks.append(asyncio.create_task(_poll_jobs(app)))
        if settings.outbox_retry_seconds > 0:
            tasks.append(asyncio.create_task(_poll_outbox(app)))
        if settings.status_sync_seconds > 0:
            tasks.append(asyncio.create_task(_poll_statuses(app)))
        if settings.email_queue_poll_seconds > 0:
            tasks.append(asyncio.create_task(_poll_email_queue(app)))
        yield
        for task in tasks:
            task.cancel()

    app = FastAPI(
        lifespan=lifespan,
        title="HireScreen Candidate API",
        version="0.1.0",
        docs_url="/docs" if docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if docs else None,
    )

    engine = make_engine(settings.database_url)
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = make_session_factory(engine)
    app.state.mailer = mailer or build_mailer(settings)
    app.state.limiter = RateLimiter()
    app.state.hr_client = hr_client or build_hr_client(settings)
    app.state.email_wake = asyncio.Event()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,  # login uses an Authorization header, not cookies
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.url.path.startswith("/auth"):
            response.headers["Cache-Control"] = "no-store"
        return response

    register_error_handlers(app)
    app.include_router(auth.router)
    app.include_router(jobs.router)
    app.include_router(jobs.admin_router)
    app.include_router(applications.router)
    app.include_router(hr_admin.router)
    if settings.app_env.lower() == "development":
        app.include_router(dev.router)  # fake-HR endpoint for demos; does not exist in production

    @app.get("/health", tags=["system"])
    def health():
        return {"status": "ok"}

    return app

import re
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app.config import load_settings
from app.factory import create_app
from app.hr_client import HrUnavailable
from app.models import Base


class FakeMailer:
    def __init__(self):
        self.sent = []

    def send(self, to, subject, text, html_body=None, bcc=None):
        self.sent.append({"to": to, "bcc": bcc, "subject": subject, "text": text, "html": html_body or ""})

    def last_token(self):
        return re.search(r"token=([\w\-]+)", self.sent[-1]["text"]).group(1)


class FakeHr:
    """Stands in for HR in tests: set .jobs to what HR "sends"; set .fail to simulate an HR outage."""

    def __init__(self):
        self.jobs = []
        self.fail = False  # HR is down for job pulls
        self.fail_submit = False  # HR is down for received applications
        self.applications = []  # what HR "received": {"payload", "resume_path", "resume_bytes"}
        self.status_changes = []  # what HR "changed": {"applicationRef", "hrStatus", "changedAt"}
        self.fail_status = False  # HR is down for status pulls
        self.status_requests = []  # the `since` value of each pull

    def fetch_jobs(self):
        if self.fail:
            raise HrUnavailable("HR is down")
        return [dict(j) if isinstance(j, dict) else j for j in self.jobs]

    def submit_application(self, payload, resume_path):
        if self.fail_submit:
            raise HrUnavailable("HR is down")
        self.applications.append({"payload": payload, "resume_path": resume_path, "resume_bytes": resume_path.read_bytes()})
        return f"HR-{len(self.applications)}"


    def fetch_status_changes(self, since=""):
        self.status_requests.append(since)
        if self.fail_status:
            raise HrUnavailable("HR is down")
        return [dict(c) if isinstance(c, dict) else c for c in self.status_changes]


@pytest.fixture()
def mailer():
    return FakeMailer()


@pytest.fixture()
def hr():
    return FakeHr()


@pytest.fixture()
def client(mailer, hr, tmp_path):
    settings = load_settings({"database_url": "sqlite://", "signup_limit_per_hour": 1000, "login_limit_per_10_min": 1000,
                              "resend_cooldown_seconds": 0, "forgot_cooldown_seconds": 0,
                              "jobs_sync_minutes": 0, "sync_admin_key": "test-admin-key", "outbox_retry_seconds": 0,
                              "status_sync_seconds": 0, "email_queue_poll_seconds": 0,
                              "upload_dir": str(tmp_path / "resumes"), "hr_inbox_dir": str(tmp_path / "hr_inbox")},
                             env_file=tmp_path / "none.env")
    app = create_app(settings, mailer, hr)
    Base.metadata.create_all(app.state.engine)
    return TestClient(app)


SIGNUP = {"fullName": "Rahul Verma", "email": "rahul@example.com", "mobile": "98765 43210", "password": "Password1"}


@pytest.fixture()
def signup_payload():
    return dict(SIGNUP)


@pytest.fixture()
def auth_headers(client, mailer, signup_payload):
    """Headers of a signed-in, verified candidate."""
    client.post("/auth/signup", json=signup_payload)
    client.post("/auth/verify-email", json={"token": mailer.last_token()})
    token = client.post("/auth/login", json={"email": signup_payload["email"], "password": signup_payload["password"]}).json()["token"]
    return {"Authorization": f"Bearer {token}"}


ADMIN = {"X-Admin-Key": "test-admin-key"}


def hr_job(n=1, **over):
    """One job the way HR sends it, including internal fields candidates must never see."""
    job = {"id": f"REQ-{n}", "code": f"REQ-{n}", "title": f"Job {n}", "department": "Engineering",
           "location": "Seattle, WA (Hybrid)", "locationShort": "Seattle, WA", "experience": "3 - 5 Years",
           "skills": ["Python", "SQL"], "description": "Build things.", "education": "Any degree",
           "status": "Open", "acceptingCandidates": True, "createdDate": f"{(n % 27) + 1:02d} Nov 2026",
           "targetCTC": "$150k", "noticePeriod": "30 Days", "avgMatch": 88, "applications": 9, "shortlisted": 2,
           "priority": "Critical Priority", "openings": 3}
    job.update(over)
    return job

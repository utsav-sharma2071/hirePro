"""Tests for the scalable EmailOutbox queue, multi-round interview invites, rejection emails, and 3-month cooldown."""
from dataclasses import replace
from datetime import datetime, timedelta

from fastapi.testclient import TestClient

from app.email_queue import process_email_queue
from app.factory import create_app
from app.models import Application, Base, EmailOutbox
from .conftest import ADMIN, FakeHr, FakeMailer, hr_job
from .test_applications import apply, load_jobs


def _signup_candidate(client, mailer, idx):
    payload = {
        "fullName": f"Candidate {idx}",
        "email": f"cand{idx}@example.com",
        "mobile": f"98765432{idx:02d}",
        "password": "Password1",
    }
    client.post("/auth/signup", json=payload)
    client.post("/auth/verify-email", json={"token": mailer.last_token()})
    token = client.post("/auth/login", json={"email": payload["email"], "password": payload["password"]}).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_bulk_rejections_enqueue_and_drain_at_scale(mailer, tmp_path):
    hr = FakeHr()
    settings = replace(
        __import__("app.config", fromlist=["load_settings"]).load_settings(
            {
                "database_url": "sqlite://",
                "signup_limit_per_hour": 1000,
                "login_limit_per_10_min": 1000,
                "resend_cooldown_seconds": 0,
                "jobs_sync_minutes": 0,
                "sync_admin_key": "test-admin-key",
                "outbox_retry_seconds": 0,
                "status_sync_seconds": 0,
                "email_queue_poll_seconds": 10,
                "email_queue_batch_size": 25,
                "email_rate_per_second": 0,
                "upload_dir": str(tmp_path / "resumes"),
                "hr_inbox_dir": str(tmp_path / "hr_inbox"),
            },
            env_file=tmp_path / "none.env",
        )
    )
    app = create_app(settings, mailer, hr)
    Base.metadata.create_all(app.state.engine)
    client = TestClient(app)

    load_jobs(client, hr, [hr_job(1, title="Backend Engineer")])
    app_refs = []
    for i in range(12):
        headers = _signup_candidate(client, mailer, i)
        res = apply(client, headers, job="REQ-1")
        assert res.status_code == 201
        app_refs.append(res.json()["id"])

    mailer.sent.clear()
    hr.status_changes = [
        {"applicationRef": ref, "hrStatus": "Rejected", "changedAt": "2026-12-05T12:00:00Z"}
        for ref in app_refs
    ]
    sync_res = client.post("/admin/sync-statuses", headers=ADMIN)
    assert sync_res.status_code == 200
    assert sync_res.json()["applied"] == 12
    # Sync returns quickly without sending inline over SMTP when polling worker is active
    assert len(mailer.sent) == 0

    q_before = client.get("/admin/email-queue", headers=ADMIN).json()
    assert q_before["pending"] == 12 and q_before["sent"] == 0

    drain_res = client.post("/admin/email-queue/drain", headers=ADMIN)
    assert drain_res.status_code == 200
    assert drain_res.json() == {"claimed": 12, "sent": 12, "retried": 0, "dead": 0}
    assert len(mailer.sent) == 12
    assert all("Status: Not selected" in m["text"] and "3 months" in m["text"] for m in mailer.sent)


def test_email_queue_retries_with_backoff_and_recovers_dead_letter(client, hr, mailer, auth_headers):
    load_jobs(client, hr, [hr_job(1, title="Platform Engineer")])
    app_id = apply(client, auth_headers).json()["id"]
    mailer.sent.clear()

    client.app.state.settings = replace(
        client.app.state.settings,
        email_queue_poll_seconds=10,
        email_queue_max_attempts=2,
    )

    real_send = mailer.send
    mailer.send = lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("SMTP 421 rate limit"))

    hr.status_changes = [
        {"applicationRef": app_id, "hrStatus": "Rejected", "changedAt": "2026-12-05T12:00:00Z"}
    ]
    assert client.post("/admin/sync-statuses", headers=ADMIN).json()["applied"] == 1

    # First attempt fails -> back in pending with future next_attempt_at
    base_now = datetime.utcnow() + timedelta(seconds=1)
    r1 = process_email_queue(client.app.state.session_factory, mailer, now=base_now)
    assert r1 == {"claimed": 1, "sent": 0, "retried": 1, "dead": 0}

    # Immediate run before backoff expires claims 0 items
    assert process_email_queue(client.app.state.session_factory, mailer, now=base_now + timedelta(seconds=10))["claimed"] == 0

    # Second attempt exceeds max_attempts=2 -> moved to dead-letter queue
    r2 = process_email_queue(client.app.state.session_factory, mailer, now=base_now + timedelta(minutes=5))
    assert r2 == {"claimed": 1, "sent": 0, "retried": 0, "dead": 1}
    assert client.get("/admin/email-queue", headers=ADMIN).json()["dead"] == 1

    # Restore SMTP and replay dead letters
    mailer.send = real_send
    assert client.post("/admin/email-queue/retry-dead", headers=ADMIN).json() == {"requeued": 1}
    assert client.post("/admin/email-queue/drain", headers=ADMIN).json() == {"claimed": 1, "sent": 1, "retried": 0, "dead": 0}
    assert len(mailer.sent) == 1 and "Status: Not selected" in mailer.sent[0]["text"]


def test_multi_round_interview_schedule_sends_separate_idempotent_emails(client, hr, mailer, auth_headers):
    load_jobs(client, hr, [hr_job(1, title="Data Engineer")])
    app_id = apply(client, auth_headers).json()["id"]
    mailer.sent.clear()

    # Round 1
    hr.status_changes = [
        {
            "applicationRef": app_id,
            "hrStatus": "Interview Scheduled",
            "changedAt": "2026-12-05T10:00:00Z",
            "interviewDetails": {
                "interviewId": "INT-0001",
                "round": "Technical Round 1",
                "date": "2026-12-10",
                "time": "11:00 AM",
                "duration": "45 min",
                "platform": "Google Meet",
                "interviewerName": "Priya Nair",
                "interviewerEmail": "priya.nair@company.com",
                "bccEmails": "priya.nair@company.com, lead@company.com",
                "focusAreas": "Distributed SQL and indexing",
                "meetingLink": "https://meet.google.com/abc-defg-hij",
            },
        }
    ]
    assert client.post("/admin/sync-statuses", headers=ADMIN).json()["applied"] == 1
    assert len(mailer.sent) == 1
    assert mailer.sent[0]["bcc"] == "priya.nair@company.com, lead@company.com"
    assert "priya.nair@company.com" not in mailer.sent[0]["text"]
    assert "lead@company.com" not in mailer.sent[0]["text"]
    assert "Technical Round 1" in mailer.sent[0]["text"]
    assert "Panel: Priya Nair" in mailer.sent[0]["text"]
    assert "Agenda: Distributed SQL and indexing" in mailer.sent[0]["text"]
    assert "https://meet.google.com/abc-defg-hij" in mailer.sent[0]["text"]

    # Overlapping poll of Round 1 sends nothing extra
    assert client.post("/admin/sync-statuses", headers=ADMIN).json()["unchanged"] == 1
    assert len(mailer.sent) == 1

    # Round 2 keeps status="Interview Scheduled" but has new interviewId INT-0002 -> sends Round 2 invite
    hr.status_changes = [
        {
            "applicationRef": app_id,
            "hrStatus": "Interview Scheduled",
            "changedAt": "2026-12-06T10:00:00Z",
            "interviewDetails": {
                "interviewId": "INT-0002",
                "round": "Technical Round 2",
                "date": "2026-12-12",
                "time": "03:00 PM",
                "duration": "60 min",
                "platform": "Zoom",
                "interviewerName": "Arjun Mehta",
                "meetingLink": "https://zoom.us/j/98765432100",
            },
        }
    ]
    assert client.post("/admin/sync-statuses", headers=ADMIN).json()["applied"] == 1
    assert len(mailer.sent) == 2
    assert "Technical Round 2" in mailer.sent[1]["text"]
    assert "https://zoom.us/j/98765432100" in mailer.sent[1]["text"]


def test_three_month_reapplication_cooldown_after_rejection(client, hr, auth_headers):
    load_jobs(client, hr, [hr_job(1, title="Backend Engineer")])
    first_id = apply(client, auth_headers, job="REQ-1").json()["id"]

    # Reject the candidate
    hr.status_changes = [{"applicationRef": first_id, "hrStatus": "Rejected", "changedAt": "2026-12-05T10:00:00Z"}]
    assert client.post("/admin/sync-statuses", headers=ADMIN).json()["applied"] == 1

    # Inside 3-month window -> blocked with REAPPLICATION_COOLDOWN & reapplyAfter shown on job detail
    job_detail = client.get("/jobs/REQ-1", headers=auth_headers).json()
    assert job_detail["applied"] is True
    assert job_detail["reapplyAfter"]

    blocked = apply(client, auth_headers, job="REQ-1")
    assert blocked.status_code == 409
    assert blocked.json()["code"] == "REAPPLICATION_COOLDOWN"

    # Simulate 95 days having elapsed since rejection
    with client.app.state.session_factory() as db:
        row = db.query(Application).filter(Application.public_id == first_id).one()
        row.status_updated_at = row.status_updated_at - timedelta(days=95)
        db.commit()

    # After 3 months -> candidate can reapply cleanly to the same REQ-1
    job_after = client.get("/jobs/REQ-1", headers=auth_headers).json()
    assert job_after["applied"] is False
    assert "reapplyAfter" not in job_after

    second = apply(client, auth_headers, job="REQ-1")
    assert second.status_code == 201
    assert second.json()["id"] != first_id

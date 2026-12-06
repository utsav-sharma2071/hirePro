"""Part C: emails when you apply, emails when HR changes the status, and the development-only HR simulator."""
import re
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app.emailer import STATUS_MESSAGES, application_received_email, status_changed_email
from app.factory import create_app
from app.models import Application
from app.statuses import ALLOWED_STATUSES, RECEIVED
from app.status_updates import apply_hr_status
from .conftest import ADMIN, hr_job
from .test_applications import ANSWERS, PDF, apply, load_jobs

LINK = "http://localhost:5173/applications"

# Words that must never appear in an email to a candidate (scores, notes, HR people, pay, ranking...).
FORBIDDEN = ["score", "match", "feedback", "note", "recruiter", "interviewer", "ctc", "salary", "rank", "rating"]


def assert_clean(text):
    lowered = text.lower()
    for word in FORBIDDEN:
        assert word not in lowered, f"forbidden word {word!r} in email"
    assert not re.search(r"\bhr\b", lowered), "internal team name in email"


@pytest.fixture()
def applied(client, hr, auth_headers, mailer):
    """A signed-in candidate who has applied for REQ-1. Returns the application's public id."""
    load_jobs(client, hr, [hr_job(1, title="Backend Engineer")])
    response = apply(client, auth_headers)
    assert response.status_code == 201
    mailer.sent.clear()  # forget the sign-up / apply emails; each test checks what it needs
    return response.json()["id"]


def set_status(client, public_id, hr_status, headers=ADMIN):
    return client.post(f"/dev/applications/{public_id}/hr-status", headers=headers, json={"hrStatus": hr_status})


def my_status(client, auth_headers):
    return client.get("/applications", headers=auth_headers).json()["items"][0]["status"]


# ---------- "Application received" ----------

def test_email_is_sent_when_applying(client, hr, auth_headers, mailer):
    load_jobs(client, hr, [hr_job(1, title="Backend Engineer")])
    mailer.sent.clear()
    assert apply(client, auth_headers).status_code == 201
    assert len(mailer.sent) == 1
    mail = mailer.sent[0]
    assert mail["to"] == "rahul@example.com"
    assert "Backend Engineer" in mail["subject"]
    assert "Backend Engineer" in mail["text"] and "Rahul Verma" in mail["text"]
    assert LINK in mail["text"] and LINK in mail["html"]
    assert_clean(mail["text"] + mail["html"])


def test_no_email_when_apply_is_rejected(client, hr, auth_headers, mailer):
    load_jobs(client, hr, [hr_job(1)])
    mailer.sent.clear()
    assert apply(client, auth_headers, file=None).status_code == 400  # resume missing
    assert apply(client, auth_headers, job="REQ-404").status_code == 404
    assert mailer.sent == []


def test_duplicate_apply_sends_no_second_email(client, hr, auth_headers, mailer):
    load_jobs(client, hr, [hr_job(1)])
    mailer.sent.clear()
    assert apply(client, auth_headers).status_code == 201
    assert apply(client, auth_headers).status_code == 409
    assert len(mailer.sent) == 1


def test_apply_works_even_if_email_sending_fails(client, hr, auth_headers, mailer):
    load_jobs(client, hr, [hr_job(1)])

    def broken_send(*args, **kwargs):
        raise RuntimeError("SMTP server is down")

    mailer.send = broken_send
    response = apply(client, auth_headers)
    assert response.status_code == 201
    assert client.get("/applications", headers=auth_headers).json()["total"] == 1


# ---------- status changes end to end ----------

@pytest.mark.parametrize("hr_status, shown", [
    ("New", "Under review"),
    ("On Hold", "Under review"),
    ("Shortlisted", "Shortlisted"),
    ("Interview Scheduled", "Interview scheduled"),
    ("Selected", "Selected"),
    ("Rejected", "Not selected"),
    ("Not Selected", "Not selected"),
])
def test_hr_status_reaches_candidate_with_email(client, auth_headers, mailer, applied, hr_status, shown):
    response = set_status(client, applied, hr_status)
    assert response.status_code == 200
    assert response.json() == {"id": applied, "status": shown, "changed": True}
    assert my_status(client, auth_headers) == shown
    assert len(mailer.sent) == 1
    mail = mailer.sent[0]
    assert mail["to"] == "rahul@example.com"
    assert f"Status: {shown}" in mail["text"]
    assert "Backend Engineer" in mail["text"] and LINK in mail["text"]
    assert_clean(mail["text"] + mail["html"])


def test_status_updated_time_moves(client, auth_headers, applied):
    before = client.get("/applications", headers=auth_headers).json()["items"][0]["updatedAt"]
    set_status(client, applied, "Shortlisted")
    after = client.get("/applications", headers=auth_headers).json()["items"][0]["updatedAt"]
    assert after >= before


def test_same_status_twice_sends_one_email(client, auth_headers, mailer, applied):
    assert set_status(client, applied, "Shortlisted").json()["changed"] is True
    again = set_status(client, applied, "Shortlisted")
    assert again.status_code == 200 and again.json()["changed"] is False
    assert len(mailer.sent) == 1


def test_two_hr_statuses_with_same_candidate_status_send_one_email(client, mailer, applied):
    # "New" and "On Hold" both show as "Under review", so the candidate is told once.
    set_status(client, applied, "New")
    again = set_status(client, applied, "On Hold")
    assert again.json()["changed"] is False
    assert len(mailer.sent) == 1


@pytest.mark.parametrize("unknown", ["Banana", "", "Application received", "  "])
def test_unknown_status_changes_nothing_and_sends_nothing(client, auth_headers, mailer, applied, unknown):
    response = set_status(client, applied, unknown)
    assert response.status_code == 200
    assert response.json() == {"id": applied, "status": RECEIVED, "changed": False}
    assert my_status(client, auth_headers) == RECEIVED
    assert mailer.sent == []


def test_full_journey_sends_one_email_per_real_change(client, auth_headers, mailer, applied):
    for hr_status in ["New", "Shortlisted", "Interview Scheduled", "Selected"]:
        set_status(client, applied, hr_status)
    assert [m["text"].split("Status: ")[1].split("\n")[0] for m in mailer.sent] == [
        "Under review", "Shortlisted", "Interview scheduled", "Selected"
    ]
    assert my_status(client, auth_headers) == "Selected"


def test_status_change_works_even_if_email_sending_fails(client, auth_headers, mailer, applied):
    def broken_send(*args, **kwargs):
        raise RuntimeError("SMTP server is down")

    mailer.send = broken_send
    response = set_status(client, applied, "Shortlisted")
    assert response.status_code == 200
    assert my_status(client, auth_headers) == "Shortlisted"


def test_apply_hr_status_without_background_sends_directly(client, mailer, applied):
    """This is how the timers of Part D will call it: no request, so no BackgroundTasks."""
    db = client.app.state.session_factory()
    try:
        application = db.query(Application).filter(Application.public_id == applied).one()
        assert apply_hr_status(db, application, "Shortlisted", mailer, client.app.state.settings) is True
        assert apply_hr_status(db, application, "Shortlisted", mailer, client.app.state.settings) is False
        assert apply_hr_status(db, application, None, mailer, client.app.state.settings) is False
    finally:
        db.close()
    assert len(mailer.sent) == 1


def test_candidate_still_sees_only_the_allowed_keys(client, auth_headers, applied):
    set_status(client, applied, "Shortlisted")
    item = client.get("/applications", headers=auth_headers).json()["items"][0]
    assert set(item) == {"id", "jobId", "jobTitle", "department", "location", "status", "appliedAt", "updatedAt", "jobOpen"}


# ---------- email content ----------

def test_every_status_has_a_message_and_a_clean_email():
    for status in ALLOWED_STATUSES:
        if status == RECEIVED:
            continue
        assert status in STATUS_MESSAGES
        subject, text, body = status_changed_email("Asha", "Data Analyst", status, LINK)
        assert status in text and status in body
        assert_clean(subject + text + body)
    assert_clean(" ".join(application_received_email("Asha", "Data Analyst", LINK)))


def test_inserted_text_is_html_escaped():
    subject, text, body = application_received_email("<b>Asha</b>", "<script>x()</script> & Co", 'http://x/?a="1"&b=2')
    assert "<script>" not in body and "<b>Asha</b>" not in body
    assert "&lt;script&gt;" in body and "&amp; Co" in body
    subject, text, body = status_changed_email("<i>Asha</i>", "<img src=x onerror=y>", "Shortlisted", LINK)
    assert "<img" not in body and "<i>Asha</i>" not in body


# ---------- the development-only endpoint ----------

def test_dev_endpoint_needs_the_admin_key(client, applied):
    assert set_status(client, applied, "Shortlisted", headers={}).status_code == 403
    assert set_status(client, applied, "Shortlisted", headers={"X-Admin-Key": "wrong"}).status_code == 403
    assert set_status(client, applied, "Shortlisted", headers=ADMIN).status_code == 200


def test_dev_endpoint_is_off_when_no_admin_key_is_configured(client, mailer, hr, tmp_path):
    settings = replace(client.app.state.settings, sync_admin_key="", database_url="sqlite://")
    app = TestClient(create_app(settings, mailer, hr))
    assert app.post("/dev/applications/HS-APP-10001/hr-status", headers=ADMIN, json={"hrStatus": "New"}).status_code == 403


def test_dev_endpoint_unknown_application_and_bad_body(client, applied):
    assert set_status(client, "HS-APP-99999", "Shortlisted").status_code == 404
    bad = client.post(f"/dev/applications/{applied}/hr-status", headers=ADMIN, json={})
    assert bad.status_code in (400, 422) and bad.json()["code"] == "VALIDATION_ERROR"


def test_dev_endpoint_does_not_exist_in_production(client, mailer, hr):
    production = replace(client.app.state.settings, app_env="production", database_url="sqlite://")
    app = TestClient(create_app(production, mailer, hr))
    # Even with the right key: the URL simply does not exist.
    response = app.post("/dev/applications/HS-APP-10001/hr-status", headers=ADMIN, json={"hrStatus": "Shortlisted"})
    assert response.status_code == 404


def test_dev_endpoint_is_off_for_any_other_environment_name(client, mailer, hr):
    staging = replace(client.app.state.settings, app_env="staging", database_url="sqlite://")
    app = TestClient(create_app(staging, mailer, hr))
    response = app.post("/dev/applications/HS-APP-10001/hr-status", headers=ADMIN, json={"hrStatus": "Shortlisted"})
    assert response.status_code == 404

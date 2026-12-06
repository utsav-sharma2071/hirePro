"""Part D: pulling HR's status changes, applying them, and choosing the real HR client."""
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app.config import ConfigError, load_settings
from app.factory import build_hr_client, create_app
from app.hr_client import FileHrClient, SignedHrClient
from app.status_sync import parse_time, run_status_sync_safely, sync_statuses
from .conftest import ADMIN, SIGNUP, hr_job
from .test_applications import apply, load_jobs

SECRET = "x" * 24


def change(ref, status, at="2026-11-30T10:00:00Z"):
    return {"applicationRef": ref, "hrStatus": status, "changedAt": at}


def sync(client, headers=ADMIN):
    return client.post("/admin/sync-statuses", headers=headers)


def my_status(client, headers):
    return client.get("/applications", headers=headers).json()["items"][0]["status"]


@pytest.fixture()
def applied(client, hr, auth_headers, mailer):
    load_jobs(client, hr, [hr_job(1, title="Backend Engineer")])
    response = apply(client, auth_headers)
    assert response.status_code == 201
    mailer.sent.clear()
    return response.json()["id"]


def second_candidate(client, mailer):
    """Another signed-in candidate who also applies for REQ-1. Returns (headers, application id)."""
    data = dict(SIGNUP, fullName="Asha Rao", email="asha@example.com", mobile="91234 56789")
    client.post("/auth/signup", json=data)
    client.post("/auth/verify-email", json={"token": mailer.last_token()})
    token = client.post("/auth/login", json={"email": data["email"], "password": data["password"]}).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    response = apply(client, headers)
    assert response.status_code == 201
    mailer.sent.clear()
    return headers, response.json()["id"]


# ---------- applying HR's changes ----------

def test_hr_change_is_applied_and_emailed_once(client, hr, auth_headers, mailer, applied):
    hr.status_changes = [change(applied, "Shortlisted")]
    response = sync(client)
    assert response.status_code == 200
    assert response.json() == {"received": 1, "applied": 1, "unchanged": 0, "unknown": 0, "failed": 0}
    assert my_status(client, auth_headers) == "Shortlisted"
    assert len(mailer.sent) == 1 and "Status: Shortlisted" in mailer.sent[0]["text"]
    assert mailer.sent[0]["to"] == "rahul@example.com"


def test_second_pull_asks_from_where_it_stopped_and_sends_no_second_email(client, hr, mailer, applied):
    hr.status_changes = [change(applied, "Shortlisted", "2026-11-30T10:00:00Z")]
    sync(client)
    again = sync(client)
    assert again.json()["applied"] == 0 and again.json()["unchanged"] == 1
    assert hr.status_requests == ["", "2026-11-30T09:59:00Z"]  # first everything, then cursor minus 60 s overlap
    assert len(mailer.sent) == 1


def test_only_the_latest_change_of_an_application_counts(client, hr, auth_headers, mailer, applied):
    hr.status_changes = [change(applied, "Selected", "2026-11-30T10:05:00Z"), change(applied, "Shortlisted", "2026-11-30T10:00:00Z")]
    sync(client)  # newest first in the list on purpose
    assert my_status(client, auth_headers) == "Selected"
    assert len(mailer.sent) == 1 and "Status: Selected" in mailer.sent[0]["text"]


def test_overlap_never_replays_old_statuses(client, hr, auth_headers, mailer, applied):
    hr.status_changes = [change(applied, "Shortlisted", "2026-11-30T10:04:30Z"), change(applied, "Selected", "2026-11-30T10:05:00Z")]
    sync(client)
    sync(client)  # HR sends the same two again because of the overlap
    sync(client)
    assert my_status(client, auth_headers) == "Selected"
    assert len(mailer.sent) == 1


def test_each_candidate_gets_their_own_status_and_email(client, hr, mailer, auth_headers, applied):
    other_headers, other_id = second_candidate(client, mailer)
    hr.status_changes = [change(applied, "Shortlisted"), change(other_id, "Rejected", "2026-11-30T10:01:00Z")]
    assert sync(client).json()["applied"] == 2
    assert my_status(client, auth_headers) == "Shortlisted"
    assert my_status(client, other_headers) == "Not selected"
    assert {m["to"] for m in mailer.sent} == {"rahul@example.com", "asha@example.com"}


def test_unknown_references_statuses_and_junk_are_skipped(client, hr, auth_headers, mailer, applied):
    hr.status_changes = [
        change("HS-APP-99999", "Shortlisted"), change(applied, "Banana"), change("x" * 40, "Selected"),
        "junk", 5, None, {"hrStatus": "Selected"}, {"applicationRef": "", "hrStatus": "Selected"},
    ]
    result = sync(client).json()
    assert result["received"] == 8 and result["applied"] == 0 and result["unknown"] == 8 and result["failed"] == 0
    assert my_status(client, auth_headers) == "Application received"
    assert mailer.sent == []


def test_unreadable_time_still_applies_but_does_not_move_the_cursor(client, hr, auth_headers, applied):
    hr.status_changes = [change(applied, "Shortlisted", "yesterday-ish")]
    assert sync(client).json()["applied"] == 1
    sync(client)
    assert hr.status_requests == ["", ""]


def test_cursor_never_moves_backwards(client, hr, applied):
    hr.status_changes = [change(applied, "Shortlisted", "2026-11-30T12:00:00Z")]
    sync(client)
    hr.status_changes = [change(applied, "Shortlisted", "2026-11-30T08:00:00Z")]
    sync(client)
    sync(client)
    assert hr.status_requests[-1] == "2026-11-30T11:59:00Z"


# ---------- HR problems ----------

def test_hr_down_changes_nothing_and_the_next_pull_starts_from_the_same_point(client, hr, auth_headers, mailer, applied):
    hr.status_changes = [change(applied, "Shortlisted")]
    hr.fail_status = True
    response = sync(client)
    assert response.status_code == 502 and response.json()["code"] == "HR_UNAVAILABLE"
    assert my_status(client, auth_headers) == "Application received"
    hr.fail_status = False
    assert sync(client).json()["applied"] == 1
    assert hr.status_requests == ["", ""]
    assert len(mailer.sent) == 1


def test_email_failure_does_not_stop_the_status_change(client, hr, auth_headers, mailer, applied):
    def broken_send(*args, **kwargs):
        raise RuntimeError("SMTP server is down")

    mailer.send = broken_send
    hr.status_changes = [change(applied, "Selected")]
    assert sync(client).status_code == 200
    assert my_status(client, auth_headers) == "Selected"


def test_timer_version_never_raises_and_applies_changes(client, hr, auth_headers, mailer, applied):
    app = client.app
    hr.fail_status = True
    run_status_sync_safely(app.state.session_factory, hr, mailer, app.state.settings)  # must not raise
    hr.fail_status = False
    hr.status_changes = [change(applied, "Interview Scheduled")]
    run_status_sync_safely(app.state.session_factory, hr, mailer, app.state.settings)
    assert my_status(client, auth_headers) == "Interview scheduled"
    assert len(mailer.sent) == 1


def test_sync_statuses_function_raises_when_hr_is_down(client, hr, mailer):
    hr.fail_status = True
    db = client.app.state.session_factory()
    try:
        with pytest.raises(Exception) as caught:
            sync_statuses(db, hr, mailer, client.app.state.settings)
        assert "HR is down" in str(caught.value)
    finally:
        db.close()


def test_sync_now_needs_the_admin_key(client, applied):
    assert sync(client, headers={}).status_code == 403
    assert sync(client, headers={"X-Admin-Key": "wrong"}).status_code == 403
    assert sync(client).status_code == 200


def test_sync_now_is_off_without_an_admin_key(client, mailer, hr):
    app = TestClient(create_app(replace(client.app.state.settings, sync_admin_key="", database_url="sqlite://"), mailer, hr))
    assert app.post("/admin/sync-statuses", headers=ADMIN).status_code == 403


def test_candidate_view_still_has_only_the_allowed_keys_after_a_sync(client, hr, auth_headers, applied):
    hr.status_changes = [change(applied, "Shortlisted")]
    sync(client)
    item = client.get("/applications", headers=auth_headers).json()["items"][0]
    assert set(item) == {"id", "jobId", "jobTitle", "department", "location", "status", "appliedAt", "updatedAt", "jobOpen"}


def test_parse_time_understands_common_forms():
    assert parse_time("2026-11-30T10:00:00Z") == parse_time("2026-11-30T15:30:00+05:30")
    assert parse_time("2026-11-30T10:00:00.123456Z") is not None
    assert parse_time("2026-11-30") is not None
    for bad in ("", None, 5, "soon", "30 Nov 2026"):
        assert parse_time(bad) is None


# ---------- choosing the real HR client ----------

def settings_with(tmp_path, **over):
    return load_settings(over, env_file=tmp_path / "none.env")


def test_without_hr_address_the_file_stand_in_is_used(tmp_path):
    assert isinstance(build_hr_client(settings_with(tmp_path, hr_base_url="")), FileHrClient)


def test_with_hr_address_the_signed_client_is_used(tmp_path, mailer):
    settings = settings_with(tmp_path, hr_base_url="http://localhost:8002", hr_shared_secret=SECRET, database_url="sqlite://")
    assert isinstance(build_hr_client(settings), SignedHrClient)
    assert isinstance(create_app(settings, mailer).state.hr_client, SignedHrClient)


def test_hr_address_needs_a_proper_secret(tmp_path):
    for secret in ("", "short"):
        with pytest.raises(ConfigError):
            settings_with(tmp_path, hr_base_url="http://localhost:8002", hr_shared_secret=secret)


def test_hr_address_must_be_a_web_address(tmp_path):
    with pytest.raises(ConfigError):
        settings_with(tmp_path, hr_base_url="localhost:8002", hr_shared_secret=SECRET)


def test_production_needs_https_to_hr(tmp_path):
    base = dict(app_env="production", secret_key="k" * 40, smtp_host="smtp.example.com", hr_shared_secret=SECRET)
    with pytest.raises(ConfigError):
        settings_with(tmp_path, hr_base_url="http://hr.example.com", **base)
    assert settings_with(tmp_path, hr_base_url="https://hr.example.com", **base).hr_base_url == "https://hr.example.com"


def test_interview_scheduled_sync_includes_meeting_link_in_email_only(client, hr, mailer, auth_headers, applied):
    hr.status_changes = [
        {
            "applicationRef": applied,
            "hrStatus": "Interview Scheduled",
            "changedAt": "2026-12-05T10:00:00Z",
            "interviewDetails": {
                "round": "Technical Round 1",
                "date": "2026-12-10",
                "time": "11:00 AM",
                "duration": "45 min",
                "platform": "Google Meet",
                "meetingLink": "https://meet.google.com/abc-defg-hij",
            },
        }
    ]
    sync(client)
    sent = mailer.sent[-1]
    assert "https://meet.google.com/abc-defg-hij" in sent["text"]
    assert "Technical Round 1" in sent["text"]
    item = client.get("/applications", headers=auth_headers).json()["items"][0]
    assert item["status"] == "Interview scheduled"
    assert "interviewDetails" not in item

"""Syncing jobs from HR: add, update, close, reopen, bad data, and HR being down."""
from sqlalchemy import select

from app.models import Job, SyncState
from .conftest import ADMIN, hr_job


def sync(client):
    return client.post("/jobs/sync", headers=ADMIN)


def open_ids(client, headers):
    return {j["id"] for j in client.get("/jobs?pageSize=50", headers=headers).json()["items"]}


def test_sync_adds_jobs(client, hr, auth_headers):
    hr.jobs = [hr_job(1), hr_job(2)]
    res = sync(client)
    assert res.status_code == 200
    assert res.json() == {"created": 2, "updated": 0, "closed": 0, "reopened": 0, "skipped": 0, "open_total": 2}
    assert open_ids(client, auth_headers) == {"REQ-1", "REQ-2"}


def test_syncing_twice_changes_nothing(client, hr):
    hr.jobs = [hr_job(1)]
    sync(client)
    again = sync(client).json()
    assert again["created"] == 0 and again["updated"] == 0


def test_internal_hr_fields_are_never_stored_or_shown(client, hr, auth_headers):
    hr.jobs = [hr_job(1)]
    sync(client)
    listed = client.get("/jobs", headers=auth_headers).json()["items"][0]
    detail = client.get("/jobs/REQ-1", headers=auth_headers).json()
    forbidden = {"targetCTC", "noticePeriod", "avgMatch", "applications", "shortlisted", "priority", "openings", "status"}
    assert not forbidden & set(listed) and not forbidden & set(detail)
    assert "150k" not in str(listed) + str(detail)
    with client.app.state.session_factory() as db:  # not even in our database
        columns = {c.name for c in Job.__table__.columns}
    assert not {"target_ctc", "notice_period", "avg_match"} & columns


def test_changes_in_hr_update_our_copy(client, hr, auth_headers):
    hr.jobs = [hr_job(1)]
    sync(client)
    hr.jobs = [hr_job(1, title="Renamed Job", skills=["Go"])]
    assert sync(client).json()["updated"] == 1
    job = client.get("/jobs/REQ-1", headers=auth_headers).json()
    assert job["title"] == "Renamed Job" and job["skills"] == ["Go"]


def test_job_closed_in_hr_disappears_from_open_jobs(client, hr, auth_headers):
    hr.jobs = [hr_job(1), hr_job(2)]
    sync(client)
    hr.jobs = [hr_job(1), hr_job(2, status="Closed")]
    assert sync(client).json()["closed"] == 1
    assert open_ids(client, auth_headers) == {"REQ-1"}
    res = client.get("/jobs/REQ-2", headers=auth_headers)
    assert res.status_code == 404 and res.json()["code"] == "JOB_CLOSED"


def test_job_paused_in_hr_is_hidden(client, hr, auth_headers):
    hr.jobs = [hr_job(1, acceptingCandidates=False)]
    sync(client)
    assert open_ids(client, auth_headers) == set()


def test_job_removed_from_hr_is_closed_but_kept(client, hr, auth_headers):
    hr.jobs = [hr_job(1), hr_job(2)]
    sync(client)
    hr.jobs = [hr_job(1)]
    assert sync(client).json()["closed"] == 1
    assert open_ids(client, auth_headers) == {"REQ-1"}
    with client.app.state.session_factory() as db:
        kept = db.scalar(select(Job).where(Job.hr_job_id == "REQ-2"))
        assert kept is not None and kept.title == "Job 2" and kept.is_open is False and kept.closed_at is not None


def test_reopened_job_comes_back(client, hr, auth_headers):
    hr.jobs = [hr_job(1, status="Closed")]
    sync(client)
    assert open_ids(client, auth_headers) == set()
    hr.jobs = [hr_job(1)]
    assert sync(client).json()["reopened"] == 1
    assert open_ids(client, auth_headers) == {"REQ-1"}


def test_bad_rows_are_skipped(client, hr, auth_headers):
    hr.jobs = [hr_job(1), {"id": "REQ-9"}, {"title": "No id"}, "junk", hr_job(1, title="Duplicate id")]
    res = sync(client).json()
    assert res["created"] == 1 and res["skipped"] == 4
    assert client.get("/jobs/REQ-1", headers=auth_headers).json()["title"] == "Job 1"


def test_unknown_job_type_falls_back_to_full_time(client, hr, auth_headers):
    hr.jobs = [hr_job(1), hr_job(2, employmentType="contract"), hr_job(3, employmentType="whatever")]
    sync(client)
    types = {j["id"]: j["type"] for j in client.get("/jobs", headers=auth_headers).json()["items"]}
    assert types == {"REQ-1": "Full-time", "REQ-2": "Contract", "REQ-3": "Full-time"}


def test_hr_outage_keeps_existing_jobs_and_records_the_error(client, hr, auth_headers):
    hr.jobs = [hr_job(1)]
    sync(client)
    hr.fail = True
    res = sync(client)
    assert res.status_code == 502 and res.json()["code"] == "HR_UNAVAILABLE"
    assert open_ids(client, auth_headers) == {"REQ-1"}
    with client.app.state.session_factory() as db:
        state = db.get(SyncState, 1)
        assert "HR is down" in state.last_error and state.last_success_at is not None


def test_empty_list_from_hr_does_not_wipe_the_board(client, hr, auth_headers):
    hr.jobs = [hr_job(1)]
    sync(client)
    hr.jobs = []
    assert sync(client).status_code == 502
    assert open_ids(client, auth_headers) == {"REQ-1"}


def test_sync_now_needs_the_admin_key(client, hr, auth_headers):
    hr.jobs = [hr_job(1)]
    assert client.post("/jobs/sync").status_code == 403
    assert client.post("/jobs/sync", headers={"X-Admin-Key": "wrong"}).status_code == 403
    assert client.post("/jobs/sync", headers=auth_headers).status_code == 403  # a candidate cannot trigger it


def test_sync_now_is_off_when_no_key_is_configured(mailer, hr, tmp_path):
    from fastapi.testclient import TestClient
    from app.config import load_settings
    from app.factory import create_app
    settings = load_settings({"database_url": "sqlite://", "jobs_sync_minutes": 0}, env_file=tmp_path / "none.env")
    res = TestClient(create_app(settings, mailer, hr)).post("/jobs/sync", headers={"X-Admin-Key": "anything"})
    assert res.status_code == 403 and res.json()["code"] == "SYNC_DISABLED"


# ---------- only jobs in wanted locations ----------

def _only_india(client):
    from dataclasses import replace
    client.app.state.settings = replace(client.app.state.settings, job_location_keywords=("India", "Bangalore"))


def test_jobs_outside_the_wanted_locations_are_never_shown(client, hr, auth_headers):
    _only_india(client)
    hr.jobs = [
        hr_job(1, location="Gurugram, India (On-site)", locationShort="Gurugram, India"),
        hr_job(2),  # Seattle, WA
        hr_job(3, location="Bangalore (Hybrid)", locationShort="bangalore"),  # letter case does not matter
    ]
    res = sync(client).json()
    assert res["created"] == 2 and res["skipped"] == 1 and res["open_total"] == 2
    assert open_ids(client, auth_headers) == {"REQ-1", "REQ-3"}
    shown = client.get("/jobs/filters", headers=auth_headers).json()["locations"]
    assert sorted(x["value"] for x in shown) == ["Gurugram, India", "bangalore"]
    assert client.get("/jobs/REQ-2", headers=auth_headers).status_code == 404


def test_a_job_that_moves_outside_the_wanted_locations_is_closed(client, hr, auth_headers):
    _only_india(client)
    hr.jobs = [hr_job(1, location="Gurugram, India", locationShort="Gurugram, India")]
    sync(client)
    assert open_ids(client, auth_headers) == {"REQ-1"}
    hr.jobs = [hr_job(1)]  # HR changed it to Seattle
    res = sync(client).json()
    assert res["closed"] == 1 and open_ids(client, auth_headers) == set()


def test_no_keywords_means_every_location(client, hr, auth_headers):
    hr.jobs = [hr_job(1), hr_job(2, locationShort="Pune, India")]
    assert sync(client).json()["created"] == 2


def test_dual_location_matches_full_location_field(client, hr, auth_headers):
    _only_india(client)
    hr.jobs = [hr_job(1, location="Philadelphia, PA / Bangalore (Hybrid)", locationShort="Philadelphia, PA")]
    assert sync(client).json()["created"] == 1
    assert open_ids(client, auth_headers) == {"REQ-1"}

"""Applying to a job, the HR queue, and "My Applications"."""
import io
import json
import re
import zipfile
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import select

from app.models import Application, HrOutbox
from app.outbox import process_outbox
from app.security import utcnow
from .conftest import ADMIN, hr_job

PDF = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n"
ANSWERS = {"totalExperience": "5 years", "noticePeriod": "30 days", "currentCtc": "12 LPA",
           "expectedCtc": "18 LPA", "reasonForChange": "Growth", "competingOffers": "None"}


def make_zip(names):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name in names:
            archive.writestr(name, "<xml/>")
    return buffer.getvalue()


DOCX = make_zip(["word/document.xml", "[Content_Types].xml"])


def load_jobs(client, hr, jobs):
    hr.jobs = jobs
    assert client.post("/jobs/sync", headers=ADMIN).status_code == 200


def apply(client, headers, job="REQ-1", answers=ANSWERS, file=("my cv.pdf", PDF)):
    files = {"resume": file} if file else None
    return client.post(f"/jobs/{job}/apply", headers=headers, data=answers, files=files)


def upload_dir(client):
    return Path(client.app.state.settings.upload_dir)


def stored_files(client):
    folder = upload_dir(client)
    return sorted(p.name for p in folder.iterdir()) if folder.exists() else []


def second_candidate(client, mailer):
    payload = {"fullName": "Priya Nair", "email": "priya@example.com", "mobile": "98765 43211", "password": "Password1"}
    client.post("/auth/signup", json=payload)
    client.post("/auth/verify-email", json={"token": mailer.last_token()})
    token = client.post("/auth/login", json={"email": payload["email"], "password": payload["password"]}).json()["token"]
    return {"Authorization": f"Bearer {token}"}


# ---------- applying ----------

def test_apply_requires_login(client, hr):
    load_jobs(client, hr, [hr_job(1)])
    assert client.post("/jobs/REQ-1/apply", data=ANSWERS).status_code == 401
    assert client.get("/applications").status_code == 401


def test_apply_success_and_it_shows_in_my_applications(client, hr, auth_headers):
    load_jobs(client, hr, [hr_job(1, title="Data Scientist")])
    res = apply(client, auth_headers)
    assert res.status_code == 201
    body = res.json()
    assert body["id"].startswith("HS-APP-") and body["status"] == "Application received"
    assert body["jobId"] == "REQ-1" and body["jobTitle"] == "Data Scientist" and body["jobOpen"] is True

    listing = client.get("/applications", headers=auth_headers).json()
    assert listing["total"] == 1
    assert (listing["items"][0]["id"], listing["items"][0]["status"]) == (body["id"], "Application received")


def test_candidate_sees_status_only_nothing_private(client, hr, auth_headers):
    load_jobs(client, hr, [hr_job(1)])
    apply(client, auth_headers)
    item = client.get("/applications", headers=auth_headers).json()["items"][0]
    assert set(item) == {"id", "jobId", "jobTitle", "department", "location", "status", "appliedAt", "updatedAt", "jobOpen"}
    text = json.dumps(item)
    for private in ("5 years", "18 LPA", "my cv", "SIM-", "HR-", "matchScore", "resume"):
        assert private not in text


def test_hr_receives_the_application_with_source_and_resume(client, hr, auth_headers, signup_payload):
    load_jobs(client, hr, [hr_job(1)])
    app_id = apply(client, auth_headers).json()["id"]
    assert len(hr.applications) == 1
    received = hr.applications[0]
    payload = received["payload"]
    assert payload["applicationRef"] == app_id and payload["source"] == "Candidate Applied" and payload["jobId"] == "REQ-1"
    assert payload["candidate"]["email"] == signup_payload["email"] and payload["candidate"]["fullName"] == "Rahul Verma"
    assert payload["answers"] == ANSWERS
    assert received["resume_bytes"] == PDF


def test_resume_is_stored_under_a_random_name_in_the_private_folder(client, hr, auth_headers, tmp_path):
    load_jobs(client, hr, [hr_job(1)])
    apply(client, auth_headers, file=("../../evil<script>.pdf", PDF))
    names = stored_files(client)
    assert len(names) == 1 and re.fullmatch(r"[0-9a-f]{32}\.pdf", names[0])
    assert (upload_dir(client) / names[0]).read_bytes() == PDF
    assert not list(tmp_path.rglob("evil*"))  # nothing was written under the candidate's filename, anywhere
    shown = hr.applications[0]["payload"]["resume"]["fileName"]
    assert "/" not in shown and "<" not in shown and shown.endswith(".pdf")  # label for HR is cleaned


def test_unknown_form_fields_are_ignored_and_not_stored(client, hr, auth_headers):
    load_jobs(client, hr, [hr_job(1)])
    assert apply(client, auth_headers, answers={**ANSWERS, "matchScore": "99", "status": "Selected"}).status_code == 201
    with client.app.state.session_factory() as db:
        stored = json.loads(db.scalar(select(Application)).answers_json)
    assert set(stored) == set(ANSWERS)


def test_duplicate_application_is_blocked(client, hr, auth_headers):
    load_jobs(client, hr, [hr_job(1)])
    assert apply(client, auth_headers).status_code == 201
    again = apply(client, auth_headers)
    assert again.status_code == 409 and again.json()["code"] == "ALREADY_APPLIED"
    assert len(stored_files(client)) == 1 and len(hr.applications) == 1
    assert client.get("/applications", headers=auth_headers).json()["total"] == 1


def test_candidates_only_see_their_own_applications(client, hr, mailer, auth_headers):
    load_jobs(client, hr, [hr_job(1), hr_job(2)])
    other = second_candidate(client, mailer)
    assert apply(client, auth_headers, job="REQ-1").status_code == 201
    assert client.get("/applications", headers=other).json() == {"items": [], "total": 0}
    assert apply(client, other, job="REQ-1").status_code == 201  # the same job is fine for a different person
    assert apply(client, other, job="REQ-2").status_code == 201
    mine = client.get("/applications", headers=auth_headers).json()
    theirs = client.get("/applications", headers=other).json()
    assert mine["total"] == 1 and theirs["total"] == 2
    assert not {i["id"] for i in mine["items"]} & {i["id"] for i in theirs["items"]}


def test_cannot_apply_to_closed_or_unknown_jobs(client, hr, auth_headers):
    load_jobs(client, hr, [hr_job(1, status="Closed")])
    closed = apply(client, auth_headers)
    assert closed.status_code == 404 and closed.json()["code"] == "JOB_CLOSED"
    unknown = apply(client, auth_headers, job="REQ-404")
    assert unknown.status_code == 404 and unknown.json()["code"] == "JOB_NOT_FOUND"
    assert stored_files(client) == [] and hr.applications == []


def test_closed_job_keeps_its_title_in_my_applications(client, hr, auth_headers):
    load_jobs(client, hr, [hr_job(1, title="Original Title")])
    apply(client, auth_headers)
    hr.jobs = [hr_job(1, title="Renamed", status="Closed")]
    client.post("/jobs/sync", headers=ADMIN)
    item = client.get("/applications", headers=auth_headers).json()["items"][0]
    assert item["jobOpen"] is False and item["jobTitle"] == "Original Title"
    assert apply(client, auth_headers).json()["code"] == "JOB_CLOSED"


def test_jobs_show_whether_i_already_applied(client, hr, auth_headers):
    load_jobs(client, hr, [hr_job(1), hr_job(2)])
    apply(client, auth_headers, job="REQ-1")
    flags = {j["id"]: j["applied"] for j in client.get("/jobs", headers=auth_headers).json()["items"]}
    assert flags == {"REQ-1": True, "REQ-2": False}
    assert client.get("/jobs/REQ-1", headers=auth_headers).json()["applied"] is True
    assert client.get("/jobs/REQ-2", headers=auth_headers).json()["applied"] is False


def test_too_many_applications_in_an_hour_are_rate_limited(client, hr, auth_headers):
    load_jobs(client, hr, [hr_job(1), hr_job(2), hr_job(3)])
    client.app.state.settings = replace(client.app.state.settings, apply_limit_per_hour=2)
    assert apply(client, auth_headers, job="REQ-1").status_code == 201
    assert apply(client, auth_headers, job="REQ-2").status_code == 201
    third = apply(client, auth_headers, job="REQ-3")
    assert third.status_code == 429 and third.json()["code"] == "RATE_LIMITED"


# ---------- validation ----------

def test_required_answers_are_checked(client, hr, auth_headers):
    load_jobs(client, hr, [hr_job(1)])
    res = apply(client, auth_headers, answers={"currentCtc": "10 LPA"})
    body = res.json()
    assert res.status_code == 400 and body["code"] == "VALIDATION_ERROR"
    assert set(body["fields"]) == {"totalExperience", "noticePeriod", "expectedCtc"}
    assert stored_files(client) == []


def test_answers_that_are_too_long_are_rejected(client, hr, auth_headers):
    load_jobs(client, hr, [hr_job(1)])
    res = apply(client, auth_headers, answers={**ANSWERS, "reasonForChange": "x" * 501})
    assert res.status_code == 400 and set(res.json()["fields"]) == {"reasonForChange"}


def test_resume_is_required(client, hr, auth_headers):
    load_jobs(client, hr, [hr_job(1)])
    res = apply(client, auth_headers, file=None)
    assert res.status_code == 400 and "resume" in res.json()["fields"]


@pytest.mark.parametrize("file", [
    ("cv.txt", b"hello"),
    ("cv.exe", b"MZ\x90\x00"),
    ("cv.doc", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"),
    ("cv.pdf", b"this is not a pdf"),
    ("cv.pdf", b""),
    ("cv.pdf", DOCX),
    ("cv.docx", PDF),
    ("cv.docx", b"this is not a zip"),
    ("cv.docx", make_zip(["hello.txt"])),
    ("cv.docx", make_zip(["word/document.xml", "word/vbaProject.bin"])),
    ("cv", PDF),
])
def test_wrong_or_fake_resume_files_are_rejected(client, hr, auth_headers, file):
    load_jobs(client, hr, [hr_job(1)])
    res = apply(client, auth_headers, file=file)
    assert res.status_code == 400 and res.json()["code"] == "VALIDATION_ERROR" and "resume" in res.json()["fields"]
    assert stored_files(client) == [] and hr.applications == []
    assert client.get("/applications", headers=auth_headers).json()["total"] == 0


def test_a_real_docx_is_accepted(client, hr, auth_headers):
    load_jobs(client, hr, [hr_job(1)])
    assert apply(client, auth_headers, file=("My Resume.docx", DOCX)).status_code == 201
    names = stored_files(client)
    assert len(names) == 1 and names[0].endswith(".docx")


def test_five_mb_is_fine_but_more_is_not(client, hr, auth_headers):
    load_jobs(client, hr, [hr_job(1), hr_job(2), hr_job(3)])
    five_mb = b"%PDF-" + b"0" * (5 * 1024 * 1024 - 5)
    assert apply(client, auth_headers, job="REQ-1", file=("big.pdf", five_mb)).status_code == 201
    just_over = apply(client, auth_headers, job="REQ-2", file=("big.pdf", five_mb + b"0"))
    assert just_over.status_code == 413 and just_over.json()["code"] == "RESUME_TOO_LARGE"
    way_over = apply(client, auth_headers, job="REQ-3", file=("huge.pdf", b"%PDF-" + b"0" * (6 * 1024 * 1024)))
    assert way_over.status_code == 413 and way_over.json()["code"] == "RESUME_TOO_LARGE"
    assert len(stored_files(client)) == 1  # only the 5 MB one was kept


# ---------- the HR queue ----------

def test_hr_outage_does_not_lose_the_application(client, hr, auth_headers):
    load_jobs(client, hr, [hr_job(1)])
    hr.fail_submit = True
    res = apply(client, auth_headers)
    assert res.status_code == 201  # the candidate is never told about HR problems
    assert hr.applications == []
    assert client.get("/applications", headers=auth_headers).json()["total"] == 1

    session_factory = client.app.state.session_factory
    with session_factory() as db:
        item = db.scalar(select(HrOutbox))
        assert item.state == "pending" and item.attempts == 1 and "HR is down" in item.last_error

    hr.fail_submit = False  # HR is back
    assert process_outbox(session_factory, hr, upload_dir(client)) == 0  # too soon: waiting out the back-off
    later = utcnow() + timedelta(hours=2)
    assert process_outbox(session_factory, hr, upload_dir(client), now=later) == 1
    assert len(hr.applications) == 1 and hr.applications[0]["resume_bytes"] == PDF
    assert process_outbox(session_factory, hr, upload_dir(client), now=later) == 0  # never delivered twice

    with session_factory() as db:
        assert db.scalar(select(HrOutbox)).state == "sent"
        application = db.scalar(select(Application))
        assert application.hr_candidate_id == "HR-1"
        assert application.status == "Application received"  # status only changes when HR sends one


def test_outbox_waits_longer_after_each_failure():
    from app.outbox import _backoff
    assert [_backoff(n).total_seconds() for n in (1, 2, 3)] == [30, 60, 120]
    assert _backoff(50).total_seconds() == 3600

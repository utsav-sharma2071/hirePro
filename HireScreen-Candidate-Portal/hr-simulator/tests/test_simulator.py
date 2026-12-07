"""The simulator must behave like the real HR integration API (signatures, idempotency, safe fields)."""
import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hs_signing import sign_request
from simulator import create_app

SECRET = "simulator-test-secret-0123456789"
ADMIN_KEY = "local-hr-admin-key"
SEED = Path(__file__).resolve().parent.parent / "data" / "sample_jobs.json"


@pytest.fixture()
def state_path(tmp_path):
    return tmp_path / "state.json"


@pytest.fixture()
def client(state_path, monkeypatch):
    monkeypatch.setenv("CANDIDATE_BACKEND_URL", "")
    monkeypatch.setenv("SYNC_ADMIN_KEY", "")
    return TestClient(create_app(SECRET, state_path, SEED, ADMIN_KEY))


def signed(client, method, path, body=b"", content_type=None, secret=SECRET, headers=None):
    """Sends a properly signed request; `path` includes the query string."""
    h = sign_request(secret, method, path, body, now=time.time())
    if content_type:
        h["Content-Type"] = content_type
    h.update(headers or {})
    return client.request(method, path, content=body or None, headers=h)


def multipart(payload, resume=b"%PDF-1.4 fake", filename="cv.pdf"):
    boundary = "testboundary123"
    body = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="payload"\r\nContent-Type: application/json\r\n\r\n'
        f"{json.dumps(payload)}\r\n"
        f'--{boundary}\r\nContent-Disposition: form-data; name="resume"; filename="{filename}"\r\n'
        f"Content-Type: application/pdf\r\n\r\n"
    ).encode() + resume + f"\r\n--{boundary}--\r\n".encode()
    return body, f"multipart/form-data; boundary={boundary}"


def payload(ref="HS-APP-10001", job="REQ-201"):
    return {"applicationRef": ref, "source": "Candidate Applied", "jobId": job, "appliedAt": "2026-11-30T09:00:00Z",
            "candidate": {"candidateRef": "HS-CAN-10001", "fullName": "Rahul Verma", "email": "r@example.com", "mobile": "9876543210"},
            "answers": {"totalExperience": "5 years"}, "resume": {"fileName": "cv.pdf", "type": "pdf"}}


def apply(client, **kw):
    body, content_type = multipart(payload(**kw))
    return signed(client, "POST", "/integration/applications", body, content_type)


def admin_headers():
    return {"X-HR-Admin-Key": ADMIN_KEY}


# ---------- signatures ----------

def test_unsigned_and_wrongly_signed_requests_are_refused(client):
    assert client.get("/integration/jobs").status_code == 401
    assert signed(client, "GET", "/integration/jobs", secret="not-the-secret-not-the-secret").status_code == 401
    assert signed(client, "GET", "/integration/jobs").status_code == 200


def test_a_copied_request_cannot_be_replayed(client):
    headers = sign_request(SECRET, "GET", "/integration/jobs", b"", now=time.time())
    assert client.get("/integration/jobs", headers=headers).status_code == 200
    assert client.get("/integration/jobs", headers=headers).status_code == 401


def test_old_requests_are_refused(client):
    headers = sign_request(SECRET, "GET", "/integration/jobs", b"", now=time.time() - 3600)
    assert client.get("/integration/jobs", headers=headers).status_code == 401


def test_a_signed_body_cannot_be_swapped(client):
    body, content_type = multipart(payload())
    headers = sign_request(SECRET, "POST", "/integration/applications", body, now=time.time())
    other_body, _ = multipart(payload(ref="HS-APP-66666"))
    headers["Content-Type"] = content_type
    assert client.post("/integration/applications", content=other_body, headers=headers).status_code == 401


def test_it_refuses_to_start_without_a_proper_secret(state_path):
    with pytest.raises(SystemExit):
        create_app("short", state_path, SEED)


# ---------- jobs ----------

def test_jobs_have_only_candidate_safe_fields(client):
    jobs = signed(client, "GET", "/integration/jobs").json()
    assert len(jobs) > 0
    allowed = {"id", "title", "department", "location", "locationShort", "experience", "skills", "description", "education",
               "status", "acceptingCandidates", "createdDate", "employmentType"}
    for job in jobs:
        assert set(job) <= allowed
        for secret_field in ("targetCTC", "noticePeriod", "avgMatch", "applications", "shortlisted", "priority"):
            assert secret_field not in job


def test_closing_and_adding_jobs_by_hand_shows_in_the_feed(client):
    assert client.post("/sim/jobs/REQ-201/status", json={"status": "Closed"}, headers=admin_headers()).status_code == 200
    job = next(j for j in signed(client, "GET", "/integration/jobs").json() if j["id"] == "REQ-201")
    assert job["status"] == "Closed" and job["acceptingCandidates"] is False
    added = client.post("/sim/jobs", json={"title": "QA Engineer", "department": "Quality"}, headers=admin_headers()).json()["id"]
    assert any(j["id"] == added and j["status"] == "Open" for j in signed(client, "GET", "/integration/jobs").json())
    assert client.post("/sim/jobs", json={"title": "  "}, headers=admin_headers()).status_code == 400
    assert client.post("/sim/jobs/REQ-201/status", json={"status": "Banana"}, headers=admin_headers()).status_code == 400
    assert client.post("/sim/jobs/NOPE/status", json={"status": "Open"}, headers=admin_headers()).status_code == 404


# ---------- applications ----------

def test_application_is_stored_and_gets_a_candidate_id(client, state_path):
    response = apply(client)
    assert response.status_code == 200
    assert response.json()["hrCandidateId"].startswith("SIM-")
    state = json.loads(state_path.read_text(encoding="utf-8"))
    stored = state["applications"]["HS-APP-10001"]
    assert stored["hrStatus"] == "New" and stored["candidate"]["email"] == "r@example.com"
    assert (state_path.parent / "resumes" / stored["resumeFile"]).read_bytes() == b"%PDF-1.4 fake"
    assert stored["resumeFile"] != "cv.pdf"  # random name, never the candidate's own file name


def test_same_application_twice_is_not_duplicated(client):
    first, again = apply(client).json(), apply(client).json()
    assert first == again
    assert len(client.get("/sim/state", headers=admin_headers()).json()["applications"]) == 1
    assert apply(client, ref="HS-APP-10002").json() != first


def test_unknown_job_and_bad_requests_are_refused(client):
    assert apply(client, job="REQ-404").status_code == 404
    assert apply(client, ref="bad ref!").status_code == 400
    assert signed(client, "POST", "/integration/applications", b"not multipart", "text/plain").status_code == 400
    body, content_type = multipart({"applicationRef": "HS-APP-1", "jobId": "REQ-201", "candidate": {}})
    assert signed(client, "POST", "/integration/applications", body, content_type).status_code == 400


# ---------- status changes ----------

def test_status_feed_starts_with_new_and_follows_hr_changes(client):
    apply(client)
    feed = signed(client, "GET", "/integration/status-changes").json()
    assert [(c["applicationRef"], c["hrStatus"]) for c in feed] == [("HS-APP-10001", "New")]
    assert client.post("/sim/applications/HS-APP-10001/status", json={"hrStatus": "Shortlisted"}, headers=admin_headers()).status_code == 200
    feed = signed(client, "GET", "/integration/status-changes").json()
    assert feed[0]["hrStatus"] == "Shortlisted" and feed[0]["changedAt"].endswith("Z")


def test_since_filters_the_feed_and_is_part_of_the_signature(client):
    apply(client)
    apply(client, ref="HS-APP-10002")
    client.app.state.store.data["applications"]["HS-APP-10001"]["statusChangedAt"] = "2020-01-01T00:00:00Z"
    feed = signed(client, "GET", "/integration/status-changes?since=2025-01-01T00%3A00%3A00Z").json()
    assert [c["applicationRef"] for c in feed] == ["HS-APP-10002"]
    assert signed(client, "GET", "/integration/status-changes?since=garbage").status_code == 400
    # a request signed for one `since` cannot be sent with another
    headers = sign_request(SECRET, "GET", "/integration/status-changes?since=2025-01-01", b"", now=time.time())
    assert client.get("/integration/status-changes?since=1999-01-01", headers=headers).status_code == 401


def test_control_endpoints_validate_input(client):
    apply(client)
    assert client.post("/sim/applications/HS-APP-10001/status", json={"hrStatus": "Banana"}, headers=admin_headers()).status_code == 400
    assert client.post("/sim/applications/HS-APP-99999/status", json={"hrStatus": "Selected"}, headers=admin_headers()).status_code == 404
    page = client.get("/")
    assert page.status_code == 200 and "HR simulator" in page.text


def test_hr_admin_requires_key_and_returns_application_details_and_resume(client):
    apply(client)
    assert client.get("/hr-admin/applications").status_code == 401
    assert client.get("/hr-admin/applications", headers={"X-HR-Admin-Key": "wrong"}).status_code == 401

    queue = client.get("/hr-admin/applications", headers=admin_headers())
    assert queue.status_code == 200 and len(queue.json()["items"]) == 1
    item = queue.json()["items"][0]
    assert item["applicationRef"] == "HS-APP-10001"
    assert "answers" not in item and "resumeFile" not in item

    detail = client.get("/hr-admin/applications/HS-APP-10001", headers=admin_headers())
    assert detail.status_code == 200
    assert detail.json()["candidate"]["email"] == "r@example.com"
    assert detail.json()["answers"] == {"totalExperience": "5 years"}

    resume = client.get("/hr-admin/applications/HS-APP-10001/resume", headers=admin_headers())
    assert resume.status_code == 200
    assert resume.content == b"%PDF-1.4 fake"
    assert "attachment" in resume.headers["content-disposition"]


def test_admin_routes_fail_closed_when_key_is_not_configured(state_path):
    unconfigured = TestClient(create_app(SECRET, state_path, SEED, admin_key=""))
    assert unconfigured.get("/hr-admin/applications").status_code == 503
    assert unconfigured.get("/sim/state").status_code == 503


def test_hr_admin_status_change_updates_signed_candidate_feed(client):
    apply(client)
    # Candidate starts as New (never auto-shortlisted even if <85%)
    detail_initial = client.get("/hr-admin/applications/HS-APP-10001", headers=admin_headers()).json()
    assert detail_initial["hrStatus"] == "New"
    assert detail_initial["matchDetails"]["meetsBenchmark"] is False

    # HR can manually shortlist if HR wants, whereas Interviewer role cannot
    int_login = client.post("/hr-admin/auth/login", json={"email": "interviewer@hirescreen.local", "password": "HireScreen@123"})
    int_headers = {"Authorization": f"Bearer {int_login.json()['token']}"}
    assert client.post("/hr-admin/applications/HS-APP-10001/status", json={"hrStatus": "Shortlisted"}, headers=int_headers).status_code == 403

    changed = client.post(
        "/hr-admin/applications/HS-APP-10001/status",
        json={"hrStatus": "Shortlisted"},
        headers=admin_headers(),
    )
    assert changed.status_code == 200
    feed = signed(client, "GET", "/integration/status-changes").json()
    assert feed[0]["hrStatus"] == "Shortlisted"


def test_data_survives_a_restart(client, state_path):
    apply(client)
    client.post("/sim/applications/HS-APP-10001/status", json={"hrStatus": "Selected"}, headers=admin_headers())
    restarted = TestClient(create_app(SECRET, state_path, SEED))
    feed = signed(restarted, "GET", "/integration/status-changes").json()
    assert feed[0]["hrStatus"] == "Selected"
    assert apply(restarted).json()["hrCandidateId"] == apply(client).json()["hrCandidateId"]


def test_hr_admin_inline_resume_notes_and_history(client):
    apply(client)
    inline_resume = client.get("/hr-admin/applications/HS-APP-10001/resume?inline=true", headers=admin_headers())
    assert inline_resume.status_code == 200
    assert "inline" in inline_resume.headers["content-disposition"]

    note_res = client.post(
        "/hr-admin/applications/HS-APP-10001/notes",
        json={"author": "Priya", "text": "Strong cloud background."},
        headers=admin_headers(),
    )
    assert note_res.status_code == 200
    assert len(note_res.json()["notes"]) == 1

    res_note = client.post(
        "/hr-admin/applications/HS-APP-10001/status",
        json={"hrStatus": "On Hold", "note": "Need portfolio review"},
        headers=admin_headers(),
    )
    assert res_note.status_code == 200
    detail = client.get("/hr-admin/applications/HS-APP-10001", headers=admin_headers()).json()
    assert detail["notes"][0]["text"] == "Strong cloud background."
    assert detail["statusHistory"][0]["hrStatus"] == "On Hold"
    assert detail["statusHistory"][0]["note"] == "Need portfolio review"

    # Internal notes must never leak into the signed candidate-facing feed
    feed = signed(client, "GET", "/integration/status-changes").json()
    assert set(feed[0]) == {"applicationRef", "hrStatus", "changedAt"}


def test_hr_admin_jobs_crud_and_integration_health(client):
    apply(client, job="REQ-201")
    jobs_res = client.get("/hr-admin/jobs", headers=admin_headers())
    assert jobs_res.status_code == 200
    req201 = next(j for j in jobs_res.json()["items"] if j["id"] == "REQ-201")
    assert req201["applicantCount"] == 1
    assert req201["newCount"] == 1

    created = client.post(
        "/hr-admin/jobs",
        json={
            "title": "Platform Security Engineer",
            "department": "Security",
            "location": "Bengaluru, India (Hybrid)",
            "locationShort": "Bengaluru, India",
            "employmentType": "Full-time",
            "experience": "4 - 7 Years",
            "skills": ["AWS", "IAM", "Terraform"],
            "description": "Lead cloud security reviews.",
            "status": "Open",
        },
        headers=admin_headers(),
    )
    assert created.status_code == 200
    new_id = created.json()["job"]["id"]

    updated = client.put(
        f"/hr-admin/jobs/{new_id}",
        json={"title": "Senior Platform Security Engineer", "status": "On Hold"},
        headers=admin_headers(),
    )
    assert updated.status_code == 200
    assert updated.json()["job"]["title"] == "Senior Platform Security Engineer"
    assert updated.json()["job"]["acceptingCandidates"] is False

    feed_job = next(j for j in signed(client, "GET", "/integration/jobs").json() if j["id"] == new_id)
    assert feed_job["title"] == "Senior Platform Security Engineer"
    assert "applicantCount" not in feed_job

    health = client.get("/hr-admin/integration-health", headers=admin_headers())
    assert health.status_code == 200
    assert health.json()["hrApiReachable"] is True
    assert health.json()["summary"]["applicationsTotal"] == 1

    sync = client.post("/hr-admin/sync-candidate-portal", headers=admin_headers())
    assert sync.status_code == 200
    assert sync.json()["configured"] is False


def test_automatic_match_scoring_bulk_status_interviews_and_activity(client):
    # Apply to REQ-201 (AWS, Kubernetes, Terraform, Docker, Python, 7-10 Years) with matching resume text
    body, content_type = multipart(
        {
            "applicationRef": "HS-APP-10010",
            "source": "Candidate Applied",
            "jobId": "REQ-201",
            "appliedAt": "2026-12-01T09:00:00Z",
            "candidate": {"candidateRef": "HS-CAN-10", "fullName": "Asha Nair", "email": "asha@example.com", "mobile": "9876543210"},
            "answers": {"totalExperience": "8", "noticePeriod": "30 days", "currentLocation": "Seattle, WA"},
            "resume": {"fileName": "asha.pdf", "type": "pdf"},
        },
        resume=b"%PDF-1.4 (AWS Kubernetes EKS Terraform Docker Python Prometheus Bash)",
    )
    assert signed(client, "POST", "/integration/applications", body, content_type).status_code == 200

    queue = client.get("/hr-admin/applications", headers=admin_headers()).json()["items"]
    assert queue[0]["matchScore"] >= 85
    assert "AWS" in queue[0]["matchDetails"]["matchedSkills"]

    # Bulk shortlist
    bulk = client.post(
        "/hr-admin/applications/bulk-status",
        json={"applicationRefs": ["HS-APP-10010"], "hrStatus": "Shortlisted", "note": "High match score"},
        headers=admin_headers(),
    )
    assert bulk.status_code == 200 and bulk.json()["count"] == 1

    # Schedule interview -> auto-transitions HR status to "Interview Scheduled"
    iv = client.post(
        "/hr-admin/interviews",
        json={
            "applicationRef": "HS-APP-10010",
            "round": "Technical Round 1",
            "platform": "Google Meet",
            "date": "2026-12-10",
            "time": "11:00 AM",
            "duration": "45 min",
            "interviewerName": "Rishabh Sharma",
            "interviewerEmail": "rishabh@example.com",
            "autoUpdateStatus": True,
        },
        headers=admin_headers(),
    )
    assert iv.status_code == 200
    iv_id = iv.json()["interview"]["id"]

    feed = signed(client, "GET", "/integration/status-changes").json()
    assert feed[0]["hrStatus"] == "Interview Scheduled"

    # Submit scorecard + final decision -> Selected
    sc = client.put(
        f"/hr-admin/interviews/{iv_id}",
        json={"scorecard": {"rating": 5, "recommendation": "Strong Hire", "feedback": "Deep EKS skills"}, "decisionStatus": "Selected"},
        headers=admin_headers(),
    )
    assert sc.status_code == 200 and sc.json()["interview"]["status"] == "Completed"
    detail = client.get("/hr-admin/applications/HS-APP-10010", headers=admin_headers()).json()
    assert detail["hrStatus"] == "Selected"
    assert len(detail["interviews"]) == 1

    # Activity feed recorded events; /integration/jobs never leaks HR-only fields
    activity = client.get("/hr-admin/activity", headers=admin_headers()).json()["items"]
    assert len(activity) >= 3
    jobs_feed = signed(client, "GET", "/integration/jobs").json()
    assert all("targetCTC" not in j and "avgMatch" not in j and "openings" not in j for j in jobs_feed)


def test_golden_record_merge_queue_timeline_jd_parse_not_taken_and_rbac(client):
    # 1. Resume with employment dates -> detects career gap + inactive status + relevant/total exp + 85% benchmark
    body1, ct1 = multipart(
        {
            "applicationRef": "HS-APP-20001",
            "source": "Candidate Applied",
            "jobId": "REQ-201",
            "appliedAt": "2026-12-01T09:00:00Z",
            "candidate": {"candidateRef": "HS-CAN-201", "fullName": "Kiran Rao", "email": "kiran@example.com", "mobile": "9811122233"},
            "answers": {"totalExperience": "8", "noticePeriod": "15 days", "currentLocation": "Seattle, WA"},
            "resume": {"fileName": "kiran_v1.pdf", "type": "pdf"},
        },
        resume=b"%PDF-1.4 (AWS Kubernetes EKS Terraform Docker Python Prometheus Bash Jan 2018 - Mar 2021 Nov 2021 - Dec 2024)",
    )
    assert signed(client, "POST", "/integration/applications", body1, ct1).status_code == 200

    d1 = client.get("/hr-admin/applications/HS-APP-20001", headers=admin_headers()).json()
    assert d1["matchDetails"]["meetsBenchmark"] is True
    assert d1["matchDetails"]["totalGapMonths"] > 0
    assert d1["matchDetails"]["activationStatus"] == "Inactive"
    gid = d1["goldenCandidateId"]
    assert gid.startswith("HR-CAN-")

    # 2. Same email reapplies to REQ-204 -> reuses Golden Record & appends resumeHistory
    body2, ct2 = multipart(
        {
            "applicationRef": "HS-APP-20002",
            "source": "Candidate Applied",
            "jobId": "REQ-204",
            "appliedAt": "2026-12-02T09:00:00Z",
            "candidate": {"candidateRef": "HS-CAN-201", "fullName": "Kiran Rao", "email": "kiran@example.com", "mobile": "9811122233"},
            "answers": {"totalExperience": "8", "noticePeriod": "15 days"},
            "resume": {"fileName": "kiran_v2.pdf", "type": "pdf"},
        },
        resume=b"%PDF-1.4 (Python Java Spring MVC REST APIs SQL)",
    )
    assert signed(client, "POST", "/integration/applications", body2, ct2).status_code == 200
    d2 = client.get("/hr-admin/applications/HS-APP-20002", headers=admin_headers()).json()
    assert d2["goldenCandidateId"] == gid
    assert len(d2["goldenRecord"]["resumeHistory"]) == 2

    # 3. Uncertain match (same phone, different name/email) -> Merge Queue
    body3, ct3 = multipart(
        {
            "applicationRef": "HS-APP-20003",
            "source": "Candidate Applied",
            "jobId": "REQ-204",
            "appliedAt": "2026-12-03T09:00:00Z",
            "candidate": {"candidateRef": "HS-CAN-202", "fullName": "K. R. Sharma", "email": "kiran.alt@example.com", "mobile": "9811122233"},
            "answers": {"totalExperience": "8", "noticePeriod": "15 days"},
            "resume": {"fileName": "kiran_v3.pdf", "type": "pdf"},
        },
        resume=b"%PDF-1.4 (Python Java)",
    )
    assert signed(client, "POST", "/integration/applications", body3, ct3).status_code == 200
    mq = client.get("/hr-admin/merge-queue", headers=admin_headers()).json()["items"]
    assert any(m["status"] == "pending" for m in mq)
    merge_id = next(m["id"] for m in mq if m["status"] == "pending")
    resolved = client.post(f"/hr-admin/merge-queue/{merge_id}/resolve", json={"action": "merge"}, headers=admin_headers())
    assert resolved.status_code == 200 and resolved.json()["item"]["status"] == "merged"

    # 4. HR corrections to parsed profile
    corr = client.put(
        "/hr-admin/applications/HS-APP-20001/profile",
        json={"relevantExperienceYears": 6.5, "activationStatus": "Active", "pan": "ABCDE1234F"},
        headers=admin_headers(),
    )
    assert corr.status_code == 200 and corr.json()["matchDetails"]["activationStatus"] == "Active"
    d1_after = client.get("/hr-admin/applications/HS-APP-20001", headers=admin_headers()).json()
    assert d1_after["goldenRecord"]["maskedPan"] == "ABC****34F"

    # 5. Parse JD document
    jd_parsed = client.post(
        "/hr-admin/jobs/parse-jd",
        content=b"Looking for 4 - 7 Years experience with Python, FastAPI, PostgreSQL, and Docker.",
        headers=admin_headers(),
    )
    assert jd_parsed.status_code == 200
    assert "Python" in jd_parsed.json()["skills"]

    # 6. Only Shortlisted candidates can be scheduled; <85% starts as New (not auto-shortlisted)
    d3 = client.get("/hr-admin/applications/HS-APP-20003", headers=admin_headers()).json()
    assert d3["hrStatus"] == "New" and d3["matchDetails"]["meetsBenchmark"] is False

    blocked_unshortlisted = client.post(
        "/hr-admin/interviews",
        json={
            "applicationRef": "HS-APP-20001",
            "round": "Screening Call",
            "platform": "Google Meet",
            "date": "2026-12-12",
            "time": "10:00 AM",
            "interviewerName": "Ananya Rao",
        },
        headers=admin_headers(),
    )
    assert blocked_unshortlisted.status_code == 400 and blocked_unshortlisted.json()["code"] == "NOT_SHORTLISTED"

    assert client.post(
        "/hr-admin/applications/HS-APP-20001/status",
        json={"hrStatus": "Shortlisted"},
        headers=admin_headers(),
    ).status_code == 200

    iv = client.post(
        "/hr-admin/interviews",
        json={
            "applicationRef": "HS-APP-20001",
            "round": "Screening Call",
            "platform": "Google Meet",
            "date": "2026-12-12",
            "time": "10:00 AM",
            "interviewerName": "Ananya Rao",
            "autoUpdateStatus": True,
        },
        headers=admin_headers(),
    ).json()["interview"]

    feed = signed(client, "GET", "/integration/status-changes").json()
    sched_entry = next(c for c in feed if c["applicationRef"] == "HS-APP-20001")
    assert sched_entry["interviewDetails"]["meetingLink"].startswith("https://")

    nt = client.put(
        f"/hr-admin/interviews/{iv['id']}",
        json={"status": "Not Taken", "notTakenReason": "Candidate No-Show"},
        headers=admin_headers(),
    )
    assert nt.status_code == 200 and nt.json()["interview"]["notTakenReason"] == "Candidate No-Show"

    # 7. Role-based auth (Interviewer vs HR)
    int_login = client.post("/hr-admin/auth/login", json={"email": "interviewer@hirescreen.local", "password": "HireScreen@123"})
    assert int_login.status_code == 200
    int_headers = {"Authorization": f"Bearer {int_login.json()['token']}"}
    assert client.get("/hr-admin/applications", headers=int_headers).status_code == 200
    assert client.post("/hr-admin/jobs", json={"title": "Blocked"}, headers=int_headers).status_code == 403

    hr_login = client.post("/hr-admin/auth/login", json={"email": "hr@hirescreen.local", "password": "HireScreen@123"})
    assert hr_login.status_code == 200

    # 8. Rejected candidate cannot be scheduled + additional BCC + explicit Google Meet link + latest-first sorting
    iv_round2 = client.post(
        "/hr-admin/interviews",
        json={
            "applicationRef": "HS-APP-20001",
            "round": "Technical Round 2",
            "platform": "Google Meet",
            "date": "2026-12-10",
            "time": "02:00 PM",
            "interviewerName": "Vikram Sethi",
            "interviewerEmail": "vikram.sethi@company.com",
            "bccEmails": "panel2@company.com, lead@company.com",
            "meetingLink": "meet.google.com/xyz-abcd-efg",
            "focusAreas": "System Design",
            "autoUpdateStatus": True,
        },
        headers=admin_headers(),
    )
    assert iv_round2.status_code == 200
    assert iv_round2.json()["interview"]["meetingLink"] == "https://meet.google.com/xyz-abcd-efg"
    assert iv_round2.json()["interview"]["meetingAutoGenerated"] is False
    assert iv_round2.json()["interview"]["bccEmails"] == "vikram.sethi@company.com, panel2@company.com, lead@company.com"

    # Latest created interview appears first at the top even if its scheduled date is earlier
    iv_list = client.get("/hr-admin/interviews", headers=admin_headers()).json()["items"]
    assert iv_list[0]["id"] == iv_round2.json()["interview"]["id"]

    feed2 = signed(client, "GET", "/integration/status-changes").json()
    r2_entry = next(c for c in feed2 if c["applicationRef"] == "HS-APP-20001")
    assert r2_entry["interviewDetails"]["interviewId"] == iv_round2.json()["interview"]["id"]
    assert r2_entry["interviewDetails"]["interviewerName"] == "Vikram Sethi"
    assert r2_entry["interviewDetails"]["bccEmails"] == "vikram.sethi@company.com, panel2@company.com, lead@company.com"
    assert r2_entry["interviewDetails"]["focusAreas"] == "System Design"

    # Reject candidate -> scheduling must be blocked with 400 CANDIDATE_REJECTED
    rej = client.post(
        "/hr-admin/applications/HS-APP-20001/status",
        json={"hrStatus": "Rejected"},
        headers=admin_headers(),
    )
    assert rej.status_code == 200
    blocked_iv = client.post(
        "/hr-admin/interviews",
        json={
            "applicationRef": "HS-APP-20001",
            "round": "Final Round",
            "platform": "Google Meet",
            "date": "2026-12-15",
            "time": "11:00 AM",
            "interviewerName": "Ananya Rao",
        },
        headers=admin_headers(),
    )
    assert blocked_iv.status_code == 400
    assert blocked_iv.json()["code"] == "CANDIDATE_REJECTED"
    hr_headers = {"Authorization": f"Bearer {hr_login.json()['token']}"}
    assert client.post("/hr-admin/jobs", json={"title": "Allowed Role"}, headers=hr_headers).status_code == 200


def test_compute_match_score_groq_ai_and_fallback(monkeypatch, tmp_path):
    import urllib.error
    import scoring

    resume_file = tmp_path / "resume.txt"
    resume_file.write_text("Senior Python FastAPI PostgreSQL engineer Jan 2021 - Present", encoding="utf-8")
    app_data = {
        "candidate": {"fullName": "Asha Mehta"},
        "answers": {"totalExperience": "4 years", "currentLocation": "Bengaluru", "noticePeriod": "30 days"},
        "resumeName": "resume.txt",
    }
    job_data = {
        "title": "Backend Engineer",
        "skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
        "experience": "3-5 years",
        "location": "Bengaluru, India",
        "noticePeriod": "30 days",
    }

    monkeypatch.setattr(
        scoring,
        "_call_groq_json",
        lambda payload, api_key, model: {
            "matchScore": 88,
            "matchedSkills": ["Python", "FastAPI", "PostgreSQL"],
            "missingSkills": ["Docker"],
            "totalExperienceYears": 4.2,
            "relevantExperienceYears": 3.8,
            "experienceFit": "Strong fit",
            "locationFit": "Aligned",
            "noticeFit": "Within window",
            "aiSummary": "Strong backend engineer matching core Python/FastAPI stack.",
            "strengths": ["4+ years Python & FastAPI"],
            "concerns": ["Docker not explicitly mentioned"],
            "interviewQuestions": ["How have you deployed FastAPI services?"],
        },
    )
    ai_res = scoring.compute_match_score(app_data, job_data, resume_file, groq_api_key="test-key", groq_model="llama-3.3-70b-versatile")
    assert ai_res["matchScore"] == 88
    assert ai_res["matchDetails"]["meetsBenchmark"] is True
    assert ai_res["matchDetails"]["analysisProvider"] == "groq"
    assert ai_res["matchDetails"]["aiSummary"].startswith("Strong backend engineer")
    assert ai_res["matchDetails"]["interviewQuestions"] == ["How have you deployed FastAPI services?"]

    def _fail(*args, **kwargs):
        raise urllib.error.URLError("timeout")

    monkeypatch.setattr(scoring, "_call_groq_json", _fail)
    fb_res = scoring.compute_match_score(app_data, job_data, resume_file, groq_api_key="test-key")
    assert fb_res["matchDetails"]["analysisProvider"] == "rule-based"
    assert "Python" in fb_res["matchDetails"]["matchedSkills"]


def test_hr_bulk_upload_resumes(tmp_path):
    from pathlib import Path
    app = create_app(
        secret=SECRET,
        state_path=tmp_path / "state.json",
        jobs_seed=Path(__file__).resolve().parent.parent / "data" / "sample_jobs.json",
        admin_key=ADMIN_KEY,
    )
    client = TestClient(app)
    jobs = client.get("/hr-admin/jobs", headers=admin_headers()).json()["items"]
    job_id = jobs[0]["id"]

    # Build a minimal valid PDF and an invalid .txt file
    pdf_bytes = b"%PDF-1.4\n(Asha Mehta Python FastAPI PostgreSQL a@example.com +91 9876543210)\n%%EOF"
    res = client.post(
        "/hr-admin/applications/upload-resumes",
        data={"jobId": job_id},
        files=[
            ("resumes", ("asha_mehta_resume.pdf", pdf_bytes, "application/pdf")),
            ("resumes", ("bad_notes.txt", b"not a pdf", "text/plain")),
        ],
        headers=admin_headers(),
    )
    assert res.status_code == 200
    body = res.json()
    assert body["uploadedCount"] == 1
    assert body["failedCount"] == 1
    ok_item = next(r for r in body["results"] if r["ok"])
    assert ok_item["applicationRef"].startswith("HS-HR-")
    assert "Python" in ok_item["extractedSkills"]
    bad_item = next(r for r in body["results"] if not r["ok"])
    assert "PDF or DOCX" in bad_item["error"]


def test_career_gap_ignores_education_and_uses_python_math():
    from datetime import datetime, timezone
    import scoring

    resume_txt = (
        "WORK EXPERIENCE\n"
        "Software Intern, Acme Labs | Jan 2026 - Present\n"
        "EDUCATION\n"
        "B.Tech Computer Science | 2023 - 2027\n"
        "Class XII | 2021 - 2023\n"
    )
    tl = scoring.analyze_resume_timeline(resume_txt, now_dt=datetime(2026, 12, 1, tzinfo=timezone.utc))
    assert tl["careerGaps"] == []
    assert tl["careerGapsSummary"] == "None detected"
    assert tl["activationStatus"] == "Active"

    assert scoring.compute_career_gap("Present")["months"] == 0
    assert scoring.compute_career_gap("N/A")["months"] is None
    g = scoring.compute_career_gap("2026-06", today=datetime(2026, 12, 1, tzinfo=timezone.utc))
    assert g["months"] == 6
    assert g["display"] == "6 Months"
    assert g["isActive"] is False

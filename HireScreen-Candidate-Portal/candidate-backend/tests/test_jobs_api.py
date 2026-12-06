"""The candidate-facing job endpoints: list, search, filters, pagination, detail."""
from .conftest import ADMIN, hr_job


def load(client, hr, jobs):
    hr.jobs = jobs
    assert client.post("/jobs/sync", headers=ADMIN).status_code == 200


def test_jobs_require_login(client):
    for path in ("/jobs", "/jobs/filters", "/jobs/REQ-1"):
        res = client.get(path)
        assert res.status_code == 401 and res.json()["code"] == "UNAUTHORIZED"


def test_list_shows_only_open_jobs_with_a_short_summary(client, hr, auth_headers):
    load(client, hr, [hr_job(1, description="word " * 100), hr_job(2, status="Closed")])
    body = client.get("/jobs", headers=auth_headers).json()
    assert body["total"] == 1 and [j["id"] for j in body["items"]] == ["REQ-1"]
    item = body["items"][0]
    assert len(item["summary"]) <= 161 and item["summary"].endswith("…") and "description" not in item


def test_detail_has_full_description(client, hr, auth_headers):
    load(client, hr, [hr_job(1, description="Full text " * 50)])
    job = client.get("/jobs/REQ-1", headers=auth_headers).json()
    assert job["description"].startswith("Full text") and len(job["description"]) > 400
    assert job["education"] == "Any degree" and job["postedAt"] == "2026-11-02"


def test_unknown_job_is_404(client, auth_headers):
    res = client.get("/jobs/REQ-404", headers=auth_headers)
    assert res.status_code == 404 and res.json()["code"] == "JOB_NOT_FOUND"


def test_pagination(client, hr, auth_headers):
    load(client, hr, [hr_job(n) for n in range(1, 26)])
    p1 = client.get("/jobs?pageSize=10", headers=auth_headers).json()
    p3 = client.get("/jobs?pageSize=10&page=3", headers=auth_headers).json()
    p4 = client.get("/jobs?pageSize=10&page=4", headers=auth_headers).json()
    assert p1["total"] == 25 and p1["totalPages"] == 3 and len(p1["items"]) == 10
    assert len(p3["items"]) == 5 and p4["items"] == []
    ids = [j["id"] for j in p1["items"]] + [j["id"] for j in client.get("/jobs?pageSize=10&page=2", headers=auth_headers).json()["items"]] + [j["id"] for j in p3["items"]]
    assert len(set(ids)) == 25  # no job repeated or missed between pages


def test_bad_paging_values_are_rejected(client, auth_headers):
    for query in ("pageSize=0", "pageSize=500", "page=0", "page=abc"):
        res = client.get(f"/jobs?{query}", headers=auth_headers)
        assert res.status_code == 422 and res.json()["code"] == "VALIDATION_ERROR", query


def test_search_matches_every_word_in_any_field_ignoring_case(client, hr, auth_headers):
    load(client, hr, [
        hr_job(1, title="Data Scientist", skills=["Python"]),
        hr_job(2, title="Backend Engineer", skills=["Python"], department="Platform"),
        hr_job(3, title="Designer", skills=["Figma"], description="Works with data teams"),
    ])
    ids = lambda q: sorted(j["id"] for j in client.get("/jobs", params={"q": q}, headers=auth_headers).json()["items"])
    assert ids("DATA") == ["REQ-1", "REQ-3"]
    assert ids("python backend") == ["REQ-2"]
    assert ids("python data") == ["REQ-1"]
    assert ids("platform") == ["REQ-2"]
    assert ids("nothing matches this") == []


def test_search_treats_percent_and_underscore_as_plain_text(client, hr, auth_headers):
    load(client, hr, [hr_job(1), hr_job(2, title="100% Remote Role")])
    ids = lambda q: [j["id"] for j in client.get("/jobs", params={"q": q}, headers=auth_headers).json()["items"]]
    assert ids("%") == ["REQ-2"] and ids("_") == []


def test_filters_department_location_type_and_tag(client, hr, auth_headers):
    load(client, hr, [
        hr_job(1, department="Engineering", locationShort="Seattle, WA", skills=["Python"]),
        hr_job(2, department="Design", locationShort="Bangalore, India", skills=["Figma"], employmentType="Contract"),
        hr_job(3, department="Engineering", locationShort="Bangalore, India", skills=["Python", "Go"], employmentType="Internship"),
    ])
    ids = lambda **p: sorted(j["id"] for j in client.get("/jobs", params=p, headers=auth_headers).json()["items"])
    assert ids(department="engineering") == ["REQ-1", "REQ-3"]
    assert ids(location="Bangalore, India") == ["REQ-2", "REQ-3"]
    assert ids(type="Contract") == ["REQ-2"]
    assert ids(tag="python") == ["REQ-1", "REQ-3"]
    assert ids(tag="Go") == ["REQ-3"]
    assert ids(department="Engineering", location="Bangalore, India") == ["REQ-3"]  # filters combine


def test_filter_options_and_popular_tags_come_from_open_jobs_only(client, hr, auth_headers):
    load(client, hr, [
        hr_job(1, department="Engineering", skills=["Python", "SQL"]),
        hr_job(2, department="Engineering", skills=["Python"], locationShort="Dallas, TX"),
        hr_job(3, department="Design", skills=["Figma"], employmentType="Contract"),
        hr_job(4, department="Legal", skills=["Python", "Law"], status="Closed"),
    ])
    body = client.get("/jobs/filters", headers=auth_headers).json()
    assert body["totalOpen"] == 3
    assert body["departments"] == [{"value": "Engineering", "count": 2}, {"value": "Design", "count": 1}]
    assert {"value": "Seattle, WA", "count": 2} in body["locations"] and {"value": "Dallas, TX", "count": 1} in body["locations"]
    assert body["types"] == [{"value": "Full-time", "count": 2}, {"value": "Contract", "count": 1}]
    assert body["popularTags"][0] == {"tag": "Python", "count": 2}
    assert all(t["tag"] != "Law" for t in body["popularTags"])  # tag of a closed job is not offered


def test_popular_tags_are_capped(client, hr, auth_headers):
    load(client, hr, [hr_job(1, skills=[f"Skill{i}" for i in range(20)])])
    assert len(client.get("/jobs/filters", headers=auth_headers).json()["popularTags"]) == 8

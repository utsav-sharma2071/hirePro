"""Small pure-Python pieces of the application flow: statuses, questionnaire, upload helpers, stand-in HR inbox."""
import json

import pytest

from app import statuses
from app.hr_client import FileHrClient, HrUnavailable
from app.questionnaire import QUESTIONS, clean_answers
from app.uploads import resume_path, safe_display_name


@pytest.mark.parametrize("hr_status, shown", [
    ("New", "Under review"), ("On Hold", "Under review"), ("Shortlisted", "Shortlisted"),
    ("Interview Scheduled", "Interview scheduled"), ("Selected", "Selected"),
    ("Rejected", "Not selected"), ("Not Selected", "Not selected"), ("  shortlisted ", "Shortlisted"),
])
def test_hr_statuses_map_to_what_candidates_see(hr_status, shown):
    assert statuses.map_hr_status(hr_status) == shown
    assert shown in statuses.ALLOWED_STATUSES


@pytest.mark.parametrize("unknown", ["Application received", "Offer revoked", "", None, "Internal: weak fit"])
def test_unknown_hr_statuses_change_nothing(unknown):
    assert statuses.map_hr_status(unknown) is None


def test_there_are_exactly_six_candidate_statuses():
    assert statuses.ALLOWED_STATUSES == (
        "Application received", "Under review", "Shortlisted", "Interview scheduled", "Selected", "Not selected")


def test_answers_are_cleaned():
    answers, errors = clean_answers({
        "totalExperience": "  5   years ", "noticePeriod": "30\x00 days", "expectedCtc": "18 LPA",
        "currentCtc": "", "reasonForChange": b"not text", "extra": "ignored"})
    assert errors == {}
    assert answers == {"totalExperience": "5 years", "noticePeriod": "30 days", "expectedCtc": "18 LPA"}


def test_every_required_question_is_checked():
    _, errors = clean_answers({})
    assert set(errors) == {q.key for q in QUESTIONS if q.required}
    assert all(msg.endswith("is required.") for msg in errors.values())


@pytest.mark.parametrize("raw, shown", [
    ("my cv.pdf", "my cv.pdf"), ("../../etc/passwd.pdf", "passwd.pdf"), ("C:\\Users\\me\\resume.docx", "resume.docx"),
    ("evil<script>.pdf", "evilscript.pdf"), ("", "resume"), (None, "resume"), ("...", "resume"),
])
def test_display_names_are_harmless(raw, shown):
    assert safe_display_name(raw) == shown


def test_resume_path_refuses_anything_but_a_plain_name(tmp_path):
    assert resume_path(tmp_path, "abc.pdf") == tmp_path / "abc.pdf"
    for bad in ("../abc.pdf", "sub/abc.pdf", ""):
        with pytest.raises(ValueError):
            resume_path(tmp_path, bad)


def test_stand_in_hr_inbox_writes_the_application_and_resume(tmp_path):
    resume = tmp_path / "stored.pdf"
    resume.write_bytes(b"%PDF-1.4 data")
    client = FileHrClient("unused.json", str(tmp_path / "inbox"))
    payload = {"applicationRef": "HS-APP-10001", "source": "Candidate Applied"}
    assert client.submit_application(payload, resume) == "SIM-HS-APP-10001"
    client.submit_application(payload, resume)  # a retry of the same application must not create a second one
    files = sorted(p.name for p in (tmp_path / "inbox").iterdir())
    assert files == ["HS-APP-10001.json", "HS-APP-10001.pdf"]
    assert json.loads((tmp_path / "inbox" / "HS-APP-10001.json").read_text())["source"] == "Candidate Applied"


def test_stand_in_hr_inbox_refuses_an_application_without_a_reference(tmp_path):
    resume = tmp_path / "r.pdf"
    resume.write_bytes(b"x")
    with pytest.raises(HrUnavailable):
        FileHrClient("unused.json", str(tmp_path / "inbox")).submit_application({}, resume)

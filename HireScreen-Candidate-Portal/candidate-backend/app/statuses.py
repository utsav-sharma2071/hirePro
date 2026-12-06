"""The only statuses a candidate can ever see, and how HR's own statuses map onto them."""
from typing import Optional

RECEIVED = "Application received"
UNDER_REVIEW = "Under review"
SHORTLISTED = "Shortlisted"
INTERVIEW_SCHEDULED = "Interview scheduled"
SELECTED = "Selected"
NOT_SELECTED = "Not selected"

ALLOWED_STATUSES = (RECEIVED, UNDER_REVIEW, SHORTLISTED, INTERVIEW_SCHEDULED, SELECTED, NOT_SELECTED)

# HR status (lower case) -> what the candidate sees.
# "Application received" is never sent by HR: it is what a candidate sees until HR picks the application up.
_HR_TO_CANDIDATE = {
    "new": UNDER_REVIEW,
    "on hold": UNDER_REVIEW,
    "shortlisted": SHORTLISTED,
    "interview scheduled": INTERVIEW_SCHEDULED,
    "selected": SELECTED,
    "rejected": NOT_SELECTED,
    "not selected": NOT_SELECTED,
}


def map_hr_status(hr_status: object) -> Optional[str]:
    """Candidate-facing status for an HR status, or None if HR sent something we do not know (then: change nothing)."""
    return _HR_TO_CANDIDATE.get(str(hr_status or "").strip().lower())

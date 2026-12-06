"""The questions a candidate answers when applying. To add, remove or change a question, edit QUESTIONS only:
answers are stored as JSON, so no database change is needed.

The first five line up with fields HR already keeps for every candidate (experience, notice period, CTC, reason
for change, competing offers). currentLocation is asked by the portal's apply form and is kept for HR to read."""
from dataclasses import dataclass
from typing import Any, Dict, Mapping, Tuple


@dataclass(frozen=True)
class Question:
    key: str  # the form field name the React app sends
    label: str
    required: bool
    max_len: int


QUESTIONS: Tuple[Question, ...] = (
    Question("totalExperience", "Total experience", True, 40),
    Question("noticePeriod", "Notice period", True, 40),
    Question("currentCtc", "Current CTC", False, 40),
    Question("expectedCtc", "Expected CTC", True, 40),
    Question("reasonForChange", "Reason for change", False, 500),
    Question("competingOffers", "Other offers in hand", False, 200),
    Question("currentLocation", "Current location", False, 80),
)


def _clean(value: Any) -> str:
    if not isinstance(value, str):  # e.g. a file sent where text was expected
        return ""
    text = "".join(ch if ch.isprintable() or ch in "\n\t" else " " for ch in value)
    return " ".join(text.split())


def clean_answers(raw: Mapping[str, Any]) -> Tuple[Dict[str, str], Dict[str, str]]:
    """Returns (answers, errors). Unknown fields are ignored and never stored."""
    answers: Dict[str, str] = {}
    errors: Dict[str, str] = {}
    for q in QUESTIONS:
        value = _clean(raw.get(q.key))
        if not value:
            if q.required:
                errors[q.key] = f"{q.label} is required."
            continue
        if len(value) > q.max_len:
            errors[q.key] = f"{q.label} must be {q.max_len} characters or fewer."
            continue
        answers[q.key] = value
    return answers, errors

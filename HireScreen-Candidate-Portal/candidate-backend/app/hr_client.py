"""The one place that talks to HR.

Right now the "HR" is a JSON file (sample_hr_jobs.json) so the portal works end to end without the HR system.
Later, a signed client that calls the HR integration API replaces FileHrClient. Nothing else has to change,
because everything else only uses `fetch_jobs()`.
"""
import json
import re
import shutil
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Protocol, Tuple

from .hr_signing import sign_request

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class HrUnavailable(Exception):
    """HR could not be reached or sent something we cannot use. The job board keeps what it already has."""


class HrClient(Protocol):
    def fetch_jobs(self) -> List[Dict[str, Any]]: ...

    def submit_application(self, payload: Dict[str, Any], resume_path: Path) -> str:
        """Delivers one application plus the resume file. Returns HR's id for the candidate.
        Raise HrUnavailable if HR did not accept it (the outbox will retry later).
        `payload["applicationRef"]` is unique per application: HR must treat a repeat of the same ref as
        the same application, so a retry can never create a duplicate."""
        ...

    def fetch_status_changes(self, since: str = "") -> List[Dict[str, Any]]:
        """Status changes HR made since `since` (an ISO time, or "" for everything), as
        [{"applicationRef", "hrStatus", "changedAt"}]. May repeat changes already seen: applying one twice is harmless."""
        ...


class FileHrClient:
    """Reads jobs from a JSON file each time, so editing the file and pressing "sync now" shows the change."""

    def __init__(self, path: str, inbox_dir: str = "storage/hr_inbox"):
        p = Path(path)
        self._path = p if p.is_absolute() else PROJECT_ROOT / p
        i = Path(inbox_dir)
        self._inbox = i if i.is_absolute() else PROJECT_ROOT / i

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            raise HrUnavailable(f"Jobs file not found: {self._path}") from exc
        except ValueError as exc:
            raise HrUnavailable(f"Jobs file is not valid JSON: {self._path}") from exc
        if not isinstance(data, list):
            raise HrUnavailable("Jobs file must contain a list of jobs")
        return data

    def submit_application(self, payload: Dict[str, Any], resume_path: Path) -> str:
        """Stand-in for HR: "delivers" the application by writing it to the HR inbox folder."""
        ref = re.sub(r"[^A-Za-z0-9\-]", "", str(payload.get("applicationRef", "")))
        if not ref:
            raise HrUnavailable("Application has no reference")
        try:
            self._inbox.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(resume_path, self._inbox / f"{ref}{resume_path.suffix}")
            (self._inbox / f"{ref}.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        except OSError as exc:
            raise HrUnavailable(f"Could not write to the HR inbox: {exc}") from exc
        return f"SIM-{ref}"

    def fetch_status_changes(self, since: str = "") -> List[Dict[str, Any]]:
        return []  # the stand-in has no HR people to change statuses; use the dev endpoint or the simulator


# ---------- the real thing: signed calls to the HR integration API ----------

MAX_RESPONSE_BYTES = 5 * 1024 * 1024
_RESUME_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}

# transport(method, url, headers, body, timeout) -> (status_code, response_bytes). Replaceable in tests.
Transport = Callable[[str, str, Dict[str, str], bytes, float], Tuple[int, bytes]]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A signed request must go exactly where we sent it; never follow a redirect somewhere else."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _urllib_transport(method: str, url: str, headers: Dict[str, str], body: bytes, timeout: float) -> Tuple[int, bytes]:
    request = urllib.request.Request(url, data=body if body else None, headers=headers, method=method)
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(request, timeout=timeout) as response:
            return response.status, response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as exc:  # HR answered, but with an error code
        try:
            return exc.code, exc.read(2000)
        finally:
            exc.close()


def _clean_filename(name: str) -> str:
    cleaned = re.sub(r'[^A-Za-z0-9._ \-]', "_", name or "resume").strip(" .") or "resume"
    return cleaned[:120]


def build_multipart(fields: Dict[str, str], file_field: str, filename: str, content_type: str, data: bytes) -> Tuple[bytes, str]:
    """Builds a multipart/form-data body. Returns (body_bytes, content_type_header)."""
    boundary = "hsboundary" + uuid.uuid4().hex
    parts: List[bytes] = []
    for name, value in fields.items():
        parts.append(
            (f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n'
             f"Content-Type: application/json; charset=utf-8\r\n\r\n").encode("utf-8") + value.encode("utf-8") + b"\r\n"
        )
    parts.append(
        (f'--{boundary}\r\nContent-Disposition: form-data; name="{file_field}"; filename="{_clean_filename(filename)}"\r\n'
         f"Content-Type: {content_type}\r\n\r\n").encode("utf-8") + data + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode("ascii"))
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


class SignedHrClient:
    """Talks to the HR integration API (/integration/...). Every request is signed with the shared secret.

    Every failure (cannot connect, timeout, HR error, nonsense answer) becomes HrUnavailable, so callers only have
    to handle one kind of problem and the rest of the portal keeps working while HR is down.
    """

    def __init__(self, base_url: str, secret: str, timeout: float = 15.0, transport: Optional[Transport] = None):
        if not base_url or not secret:
            raise ValueError("HR_BASE_URL and HR_SHARED_SECRET are both required")
        self._base = base_url.rstrip("/")
        self._secret = secret
        self._timeout = timeout
        self._transport = transport or _urllib_transport

    def _call(self, method: str, path: str, query: Optional[Dict[str, str]] = None, body: bytes = b"",
              content_type: Optional[str] = None) -> Any:
        path_with_query = path + ("?" + urllib.parse.urlencode(query) if query else "")
        headers = {"Accept": "application/json", "User-Agent": "HireScreen-Candidate-Portal"}
        headers.update(sign_request(self._secret, method, path_with_query, body, now=time.time()))
        if content_type:
            headers["Content-Type"] = content_type
        try:
            status, raw = self._transport(method, self._base + path_with_query, headers, body, self._timeout)
        except Exception as exc:  # connection refused, DNS, timeout, TLS ...
            raise HrUnavailable(f"Could not reach HR ({type(exc).__name__})") from exc
        if status >= 300:  # errors, and also redirects: we never follow those
            raise HrUnavailable(f"HR answered {status} to {method} {path}")
        if len(raw) > MAX_RESPONSE_BYTES:
            raise HrUnavailable("HR answer is too large")
        try:
            return json.loads(raw.decode("utf-8")) if raw else None
        except ValueError as exc:
            raise HrUnavailable("HR answer is not valid JSON") from exc

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        data = self._call("GET", "/integration/jobs")
        if not isinstance(data, list):
            raise HrUnavailable("HR sent jobs in an unexpected shape")
        return data

    def submit_application(self, payload: Dict[str, Any], resume_path: Path) -> str:
        if not payload.get("applicationRef"):
            raise HrUnavailable("Application has no reference")
        try:
            data = Path(resume_path).read_bytes()
        except OSError as exc:
            raise HrUnavailable(f"Could not read the resume file: {exc}") from exc
        file_name = (payload.get("resume") or {}).get("fileName") or Path(resume_path).name
        content_type = _RESUME_TYPES.get(Path(resume_path).suffix.lower(), "application/octet-stream")
        body, header = build_multipart(
            {"payload": json.dumps(payload, ensure_ascii=False)}, "resume", file_name, content_type, data
        )
        answer = self._call("POST", "/integration/applications", body=body, content_type=header)
        hr_id = answer.get("hrCandidateId") if isinstance(answer, dict) else None
        if not hr_id:
            raise HrUnavailable("HR accepted the application but sent no candidate id")
        return str(hr_id)

    def fetch_status_changes(self, since: str = "") -> List[Dict[str, Any]]:
        data = self._call("GET", "/integration/status-changes", query={"since": since} if since else None)
        if not isinstance(data, list):
            raise HrUnavailable("HR sent status changes in an unexpected shape")
        return data

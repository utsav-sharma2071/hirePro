"""Resume checks and safe storage.

Safety rules:
- Only PDF and DOCX, up to 5 MB. The extension AND the file's real content must agree (a renamed .exe is refused).
- Files are saved under a random name (never the candidate's filename) in a private folder that the web server
  never serves. The candidate's original name is only kept, cleaned, as a label for HR.
"""
import io
import os
import re
import uuid
import zipfile
from pathlib import Path
from typing import Optional, Tuple

from fastapi import UploadFile

from .errors import ApiError
from .hr_client import PROJECT_ROOT

MAX_RESUME_BYTES = 5 * 1024 * 1024
MAX_UNZIPPED_BYTES = 100 * 1024 * 1024  # guards against "zip bombs" disguised as a DOCX
ALLOWED_EXTENSIONS = {".pdf": "pdf", ".docx": "docx"}
TOO_LARGE_MESSAGE = "Your resume must be 5 MB or smaller."


def resolve_dir(setting: str) -> Path:
    path = Path(setting)
    return path if path.is_absolute() else PROJECT_ROOT / path


async def read_limited(upload: UploadFile) -> bytes:
    """Reads the upload but stops as soon as it is over the limit."""
    data = bytearray()
    while True:
        chunk = await upload.read(64 * 1024)
        if not chunk:
            break
        data.extend(chunk)
        if len(data) > MAX_RESUME_BYTES:
            raise ApiError(413, "RESUME_TOO_LARGE", TOO_LARGE_MESSAGE, {"resume": TOO_LARGE_MESSAGE})
    return bytes(data)


def safe_display_name(filename: Optional[str]) -> str:
    """A harmless label for HR: no folders, no odd characters, never empty."""
    name = (filename or "").replace("\\", "/").split("/")[-1]
    name = re.sub(r"[^\w .()\-]", "", name, flags=re.UNICODE).strip(" .")
    return name[:100] or "resume"


def check_resume(filename: Optional[str], data: bytes) -> Tuple[Optional[str], str]:
    """Returns (kind, error). kind is "pdf" or "docx" when the file is acceptable, else None."""
    ext = os.path.splitext((filename or "").lower())[1]
    kind = ALLOWED_EXTENSIONS.get(ext)
    if kind is None:
        return None, "Please upload your resume as a PDF or DOCX file."
    if not data:
        return None, "The file you chose is empty. Please choose your resume again."
    if len(data) > MAX_RESUME_BYTES:
        return None, TOO_LARGE_MESSAGE

    if kind == "pdf":
        if not data.startswith(b"%PDF-"):
            return None, "This file does not look like a valid PDF. Please upload a PDF or DOCX file."
        return kind, ""

    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = archive.namelist()
            if "word/document.xml" not in names or "word/vbaProject.bin" in names:
                raise zipfile.BadZipFile("not a plain Word document")
            if sum(info.file_size for info in archive.infolist()) > MAX_UNZIPPED_BYTES:
                raise zipfile.BadZipFile("too big when opened")
    except (zipfile.BadZipFile, ValueError, OSError):
        return None, "This file does not look like a valid DOCX. Please upload a PDF or DOCX file."
    return kind, ""


def save_resume(upload_dir: Path, data: bytes, kind: str) -> str:
    """Saves under a random name and returns that name. The write is atomic: no half-written files."""
    upload_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}.{kind}"
    final_path = upload_dir / stored_name
    temp_path = upload_dir / f".{stored_name}.part"
    temp_path.write_bytes(data)
    os.replace(temp_path, final_path)
    return stored_name


def resume_path(upload_dir: Path, stored_name: str) -> Path:
    """Where a stored resume lives. Refuses anything that is not a plain file name."""
    if stored_name != Path(stored_name).name or not stored_name:
        raise ValueError("unsafe resume name")
    return upload_dir / stored_name


def delete_resume(upload_dir: Path, stored_name: str) -> None:
    try:
        resume_path(upload_dir, stored_name).unlink()
    except (OSError, ValueError):
        pass

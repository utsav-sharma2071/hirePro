"""Pure-stdlib resume & JD text extraction, timeline/gap/activation analysis, and deterministic + Groq AI match scoring."""
import io
import json
import logging
import os
import re
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("hr.scoring")

BENCHMARK_SCORE = 85
GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_GROQ_MODEL = "llama-3.3-70b-versatile"

_MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6,
    "jul": 7, "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}

KNOWN_SKILLS = (
    "AWS", "Azure", "GCP", "Kubernetes", "EKS", "Docker", "Terraform", "Jenkins", "GitLab", "CI/CD",
    "Python", "Java", "JavaScript", "TypeScript", "React", "Node.js", "FastAPI", "Django", "Spring Boot",
    "Spring MVC", "Hibernate", "REST APIs", "GraphQL", "SQL", "PostgreSQL", "MySQL", "Oracle SQL", "PL/SQL",
    "MongoDB", "Redis", "RabbitMQ", "Kafka", "ElasticSearch", "Prometheus", "Grafana", "Linux", "Bash",
    "Machine Learning", "Deep Learning", "scikit-learn", "NLP", "PyTorch", "TensorFlow", "Data Visualization",
    "Power BI", "Tableau", "SSIS", "ETL", "Data Integration", "Performance Tuning", "Manual Testing",
    "Functional Testing", "Regression Testing", "Selenium", "Playwright", "Cypress", "Test Plan Creation",
    "Bug Tracking", "SDLC", "Quality Assurance", "Tailwind CSS", "HTML", "CSS", "Figma", "Design Systems",
    "User Research", "Prototyping", "Excel", "ATS", "Sourcing", "Interviewing", "Stakeholder Management",
    "Network Security", "SIEM", "Firewalls", "IAM", "Microservices", "Git",
)

_PAN_RE = re.compile(r"\b([A-Z]{5}[0-9]{4}[A-Z])\b")


def _extract_docx_text(data: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            parts: List[str] = []
            for name in archive.namelist():
                if name.startswith("word/") and name.endswith(".xml"):
                    root = ET.fromstring(archive.read(name))
                    parts.extend(node.text for node in root.iter() if node.text)
            return " ".join(parts)
    except Exception:
        return ""


def _decode_pdf_literals(chunk: bytes) -> str:
    text_parts: List[str] = []
    for match in re.finditer(rb"\(([^()\\]*(?:\\.[^()\\]*)*)\)", chunk):
        raw = (
            match.group(1)
            .replace(rb"\n", b" ")
            .replace(rb"\r", b" ")
            .replace(rb"\t", b" ")
            .replace(rb"\(", b"(")
            .replace(rb"\)", b")")
            .replace(rb"\\", b"\\")
        )
        decoded = raw.decode("latin-1", errors="ignore")
        if any(ch.isalpha() or ch.isdigit() for ch in decoded):
            text_parts.append(decoded)
    return " ".join(text_parts)


def _extract_pdf_text(data: bytes) -> str:
    try:
        import pypdf
        reader = pypdf.PdfReader(io.BytesIO(data))
        pages = [(page.extract_text() or "").strip() for page in reader.pages]
        joined = "\n".join(p for p in pages if p)
        if joined.strip():
            return joined
    except Exception:
        pass

    chunks: List[str] = []
    for stream_match in re.finditer(rb"stream[\r\n]+(.*?)[\r\n]*endstream", data, flags=re.DOTALL):
        stream_bytes = stream_match.group(1)
        decompressed = None
        for wbits in (zlib.MAX_WBITS, -zlib.MAX_WBITS):
            try:
                decompressed = zlib.decompress(stream_bytes, wbits)
                break
            except Exception:
                continue
        target = decompressed if decompressed is not None else stream_bytes
        lit = _decode_pdf_literals(target)
        if lit:
            chunks.append(lit)
        elif decompressed is not None:
            chunks.append(re.sub(rb"[^\x20-\x7e]+", b" ", decompressed).decode("ascii", errors="ignore"))

    raw_plain = re.sub(rb"[^\x20-\x7e]+", b" ", data).decode("ascii", errors="ignore")
    chunks.append(raw_plain)
    return " ".join(chunks)


def extract_text_from_bytes(data: bytes, filename: str = "") -> str:
    lower = (filename or "").lower()
    if lower.endswith(".docx"):
        return _extract_docx_text(data)
    if lower.endswith(".txt") or lower.endswith(".md"):
        return data.decode("utf-8", errors="ignore")
    return _extract_pdf_text(data)


def extract_resume_text(resume_path: Optional[Path]) -> str:
    if not resume_path or not resume_path.is_file():
        return ""
    try:
        data = resume_path.read_bytes()
    except OSError:
        return ""
    return extract_text_from_bytes(data, resume_path.name)


def _normalize_text(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9+#./-]+", " ", (text or "").lower())
    return f" {cleaned} "


def _skill_variants(skill: str) -> List[str]:
    raw = (skill or "").strip().lower()
    if not raw:
        return []
    variants = {raw}
    no_parens = re.sub(r"\([^)]*\)", " ", raw).strip()
    if no_parens:
        variants.add(no_parens)
    for inside in re.findall(r"\(([^)]+)\)", raw):
        for piece in re.split(r"[,/]", inside):
            if piece.strip():
                variants.add(piece.strip())
    for piece in re.split(r"[/,]", no_parens):
        if len(piece.strip()) >= 2:
            variants.add(piece.strip())
    return sorted(variants, key=len, reverse=True)


def _skill_in_corpus(skill: str, corpus: str) -> bool:
    for variant in _skill_variants(skill):
        pattern = r"(?<![a-z0-9])" + re.escape(variant) + r"(?![a-z0-9])"
        if re.search(pattern, corpus):
            return True
    return False


def _parse_years(value: Any) -> Optional[float]:
    match = re.search(r"(\d+(?:\.\d+)?)", str(value or ""))
    if not match:
        return None
    try:
        return float(match.group(1))
    except ValueError:
        return None


def _parse_range(value: Any) -> Tuple[Optional[float], Optional[float]]:
    nums = [float(n) for n in re.findall(r"(\d+(?:\.\d+)?)", str(value or ""))]
    if not nums:
        return None, None
    if len(nums) == 1:
        return nums[0], nums[0] + 4.0
    return min(nums[0], nums[1]), max(nums[0], nums[1])


def _parse_days(value: Any) -> Optional[int]:
    text = str(value or "").strip().lower()
    if not text:
        return None
    if "immediate" in text:
        return 0
    match = re.search(r"(\d+)", text)
    if not match:
        return None
    days = int(match.group(1))
    if "month" in text:
        days *= 30
    return days


def _ym_to_idx(year: int, month: int) -> int:
    return year * 12 + (month - 1)


def _idx_to_label(idx: int) -> str:
    year, month = divmod(idx, 12)
    names = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
    return f"{names[month]} {year}"


def _format_months(months: int) -> str:
    if months <= 0:
        return "0 mos"
    yrs, rem = divmod(months, 12)
    parts = []
    if yrs:
        parts.append(f"{yrs} yr" + ("s" if yrs != 1 else ""))
    if rem:
        parts.append(f"{rem} mo" + ("s" if rem != 1 else ""))
    return " ".join(parts)


def _parse_date_token(token: str, current_idx: int) -> Tuple[Optional[int], bool]:
    t = token.strip().lower()
    if t in ("present", "current", "now", "till date", "ongoing"):
        return current_idx, True
    m_month_year = re.match(r"^([a-z]+)\s+(\d{4})$", t)
    if m_month_year and m_month_year.group(1) in _MONTHS:
        return _ym_to_idx(int(m_month_year.group(2)), _MONTHS[m_month_year.group(1)]), False
    m_num = re.match(r"^(\d{1,2})/(\d{4})$", t)
    if m_num:
        month = max(1, min(12, int(m_num.group(1))))
        return _ym_to_idx(int(m_num.group(2)), month), False
    m_year = re.match(r"^(\d{4})$", t)
    if m_year:
        return _ym_to_idx(int(m_year.group(1)), 1), False
    return None, False


def _extract_work_experience_text(text: str) -> Tuple[str, bool]:
    """Isolates work/internship section lines so education or project dates don't inflate gaps."""
    exp_lines: List[str] = []
    in_exp = False
    found_header = False
    for raw_line in (text or "").splitlines():
        upper = raw_line.strip().upper()
        if re.search(r"^(WORK\s+EXPERIENCE|PROFESSIONAL\s+EXPERIENCE|EXPERIENCE|INTERNSHIPS?|EMPLOYMENT|CAREER\s+HISTORY)\b", upper):
            in_exp = True
            found_header = True
            continue
        if in_exp and re.search(r"^(EDUCATION|ACADEMIC|PROJECTS?|KEY\s+SKILLS|TECHNICAL\s+SKILLS|SKILLS|CERTIFICATIONS?|ACHIEVEMENTS?|PERSONAL\s+DETAILS|LANGUAGES)\b", upper):
            in_exp = False
            continue
        if in_exp:
            exp_lines.append(raw_line)
    return "\n".join(exp_lines), found_header


def compute_career_gap(last_working_date: str, today: Optional[datetime] = None) -> Dict[str, Any]:
    """Gap between last working day and today (calculated in Python, not by the LLM)."""
    today = today or datetime.now(timezone.utc)
    val = str(last_working_date or "").strip()

    if not val or val.lower() in ("n/a", "na", "none", "fresher"):
        return {"months": None, "display": "N/A (Fresher / No experience)", "inactiveSince": None, "isActive": True}
    if val.lower() in ("present", "current", "now", "till date", "ongoing", "currently working"):
        return {"months": 0, "display": "No Gap (Currently Employed)", "inactiveSince": None, "isActive": True}

    dt = None
    for fmt in ("%Y-%m", "%b %Y", "%B %Y", "%m/%Y"):
        try:
            dt = datetime.strptime(val, fmt)
            break
        except ValueError:
            continue
    if dt is None and re.fullmatch(r"(19|20)\d{2}", val):
        dt = datetime(int(val), 12, 1)
    if not dt:
        return {"months": None, "display": "Unknown", "inactiveSince": None, "isActive": True}

    months = max(0, (today.year - dt.year) * 12 + (today.month - dt.month))
    inactive_since = _idx_to_label(_ym_to_idx(dt.year, dt.month))
    if months == 0:
        display = "No Gap"
    elif months < 12:
        display = f"{months} Month{'s' if months > 1 else ''}"
    else:
        y, m = divmod(months, 12)
        display = f"{y} Yr{'s' if y > 1 else ''}" + (f" {m} Mo{'s' if m > 1 else ''}" if m else "")
    return {"months": months, "display": display, "inactiveSince": inactive_since, "isActive": months < 3}


def _timeline_from_intervals(intervals: List[Tuple[int, int, bool]], current_idx: int) -> Dict[str, Any]:
    if not intervals:
        return {
            "parsedExperienceYears": None,
            "careerGaps": [],
            "careerGapsSummary": "None detected",
            "totalGapMonths": 0,
            "activationStatus": "Active",
            "inactiveSince": None,
        }

    intervals.sort(key=lambda item: (item[0], item[1]))
    merged: List[List[Any]] = []
    for s_idx, e_idx, is_present in intervals:
        if not merged or s_idx > merged[-1][1] + 1:
            merged.append([s_idx, e_idx, is_present])
        else:
            merged[-1][1] = max(merged[-1][1], e_idx)
            merged[-1][2] = merged[-1][2] or is_present

    worked_months = sum(max(1, e - s + 1) for s, e, _ in merged)
    parsed_years = round(worked_months / 12.0, 1)

    gaps: List[Dict[str, Any]] = []
    for i in range(1, len(merged)):
        prev_end = merged[i - 1][1]
        curr_start = merged[i][0]
        gap_months = curr_start - prev_end - 1
        if gap_months >= 2:
            gaps.append({
                "from": _idx_to_label(prev_end),
                "to": _idx_to_label(curr_start),
                "months": gap_months,
                "label": _format_months(gap_months),
            })

    latest_end = merged[-1][1]
    latest_present = bool(merged[-1][2])
    months_since_last = max(0, current_idx - latest_end)
    if not latest_present and months_since_last >= 3:
        activation_status = "Inactive"
        inactive_since = _idx_to_label(latest_end)
        gaps.append({
            "from": inactive_since,
            "to": "Present",
            "months": months_since_last,
            "label": _format_months(months_since_last),
        })
    else:
        activation_status = "Active"
        inactive_since = None

    total_gap_months = sum(g["months"] for g in gaps)
    gap_summary = f"{_format_months(total_gap_months)} ({len(gaps)} gap{'s' if len(gaps) != 1 else ''})" if gaps else "None detected"

    return {
        "parsedExperienceYears": parsed_years,
        "careerGaps": gaps,
        "careerGapsSummary": gap_summary,
        "totalGapMonths": total_gap_months,
        "activationStatus": activation_status,
        "inactiveSince": inactive_since,
    }


def analyze_resume_timeline(text: str, now_dt: Optional[datetime] = None) -> Dict[str, Any]:
    """Extracts work date ranges (isolated from education), career gaps, and activation status."""
    now_dt = now_dt or datetime.now(timezone.utc)
    current_idx = _ym_to_idx(now_dt.year, now_dt.month)

    work_text, found_header = _extract_work_experience_text(text or "")
    target_text = work_text if found_header else (text or "")
    if not found_header and re.search(r"\b(student|fresher|pursuing|persuing)\b", text or "", re.IGNORECASE):
        # Student/fresher resume without a Work Experience section: don't treat college degree dates as gaps
        return _timeline_from_intervals([], current_idx)

    date_tok = r"(?:(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+(?:19|20)\d{2}|\d{1,2}/(?:19|20)\d{2}|(?:19|20)\d{2})"
    end_tok = rf"(?:{date_tok}|present|current|now|till date|ongoing)"
    range_re = re.compile(rf"({date_tok})\s*(?:-|–|—|to)\s*({end_tok})", flags=re.IGNORECASE)

    intervals: List[Tuple[int, int, bool]] = []
    for match in range_re.finditer(target_text):
        s_idx, _ = _parse_date_token(match.group(1), current_idx)
        e_idx, is_present = _parse_date_token(match.group(2), current_idx)
        if s_idx is not None and e_idx is not None and s_idx <= e_idx <= current_idx:
            # Avoid absurd 50+ year spans (e.g. phone numbers or IDs)
            if e_idx - s_idx <= 480 and s_idx >= _ym_to_idx(1980, 1):
                intervals.append((s_idx, e_idx, is_present))

    return _timeline_from_intervals(intervals, current_idx)


def extract_pan_from_text(text: str) -> str:
    match = _PAN_RE.search((text or "").upper())
    return match.group(1) if match else ""


def parse_jd_document(data: bytes, filename: str = "") -> Dict[str, Any]:
    """Extracts clean description, skills, and experience range from an uploaded JD file."""
    raw_text = extract_text_from_bytes(data, filename)
    clean_text = re.sub(r"\s+", " ", raw_text).strip()
    corpus = _normalize_text(clean_text)
    skills = [skill for skill in KNOWN_SKILLS if _skill_in_corpus(skill, corpus)][:20]

    exp_match = re.search(r"(\d+\s*(?:-|–|to)\s*\d+\s*years?|\d+\+\s*years?)", clean_text, flags=re.IGNORECASE)
    experience = exp_match.group(1).title() if exp_match else ""

    return {
        "description": clean_text[:4000],
        "skills": skills,
        "experience": experience,
        "extractedChars": len(clean_text),
    }


def _clean_str_list(items: Any, limit: int = 12) -> List[str]:
    if not isinstance(items, list):
        return []
    out: List[str] = []
    seen = set()
    for item in items:
        text = str(item or "").strip()
        if text and text.lower() not in seen:
            seen.add(text.lower())
            out.append(text[:160])
        if len(out) >= limit:
            break
    return out


def _coerce_float(value: Any, fallback: Optional[float]) -> Optional[float]:
    if value is None or value == "":
        return fallback
    try:
        num = round(float(value), 1)
        return num if 0.0 <= num <= 60.0 else fallback
    except (TypeError, ValueError):
        return fallback


def _call_groq_raw(system_prompt: str, prompt_payload: Dict[str, Any], api_key: str, model: str, timeout: int = 15) -> Dict[str, Any]:
    body = json.dumps({
        "model": model,
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": json.dumps(prompt_payload, ensure_ascii=False)},
        ],
    }).encode("utf-8")
    req = urllib.request.Request(
        GROQ_CHAT_URL,
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "HireScreen-HR/1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    content = raw["choices"][0]["message"]["content"]
    return json.loads(content)


def _call_groq_json(prompt_payload: Dict[str, Any], api_key: str, model: str, timeout: int = 15) -> Dict[str, Any]:
    system_prompt = (
        "You are an expert technical recruiter evaluating a candidate's resume and application "
        "answers against a Job Description (JD). Respond ONLY with valid JSON matching this schema: "
        '{"matchScore": int (0-100), "extractedSkills": [str] (up to 25 technical/domain skills found in resume), '
        '"matchedSkills": [str], "missingSkills": [str], '
        '"totalExperienceYears": number|null, "relevantExperienceYears": number|null, '
        '"experienceFit": "Strong fit"|"Exceeds target"|"Close fit"|"Below range"|"Not specified", '
        '"locationFit": "Aligned"|"Relocation / Domestic"|"Different location"|"Unspecified", '
        '"noticeFit": "Within window"|"Slightly longer"|"Long notice"|"Unspecified", '
        '"lastWorkingDate": "YYYY-MM"|"Present"|"N/A" (end date of most recent job/internship ONLY, excluding education), '
        '"workPeriods": [{"start": "YYYY-MM", "end": "YYYY-MM"|"Present"}] (work/internship tenures ONLY, excluding education), '
        '"aiSummary": str (2-3 concise sentences for HR), '
        '"strengths": [str] (2-4 concrete highlights), '
        '"concerns": [str] (1-4 gaps or risks to verify), '
        '"interviewQuestions": [str] (2-3 tailored screening questions)}. '
        "Match semantic equivalents (e.g., Postgres/PostgreSQL, K8s/Kubernetes, JS/JavaScript). "
        "Do not invent skills or experience not present in the resume or answers."
    )
    return _call_groq_raw(system_prompt, prompt_payload, api_key, model, timeout=timeout)


_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"(?:\+?91[\s-]?)?[6-9]\d{9}\b|\+\d{1,3}[\s-]?\d{6,14}\b")


def extract_candidate_profile_from_resume(
    resume_bytes: bytes,
    filename: str = "",
    groq_api_key: str = "",
    groq_model: str = "",
) -> Dict[str, Any]:
    """Extracts candidate identity, experience, and skills from a resume via Groq AI with regex fallback."""
    resume_text = extract_text_from_bytes(resume_bytes, filename)
    clean_text = re.sub(r"\s+", " ", resume_text).strip()
    corpus = _normalize_text(clean_text)
    fallback_skills = [skill for skill in KNOWN_SKILLS if _skill_in_corpus(skill, corpus)][:25]

    email_m = _EMAIL_RE.search(clean_text)
    phone_m = _PHONE_RE.search(clean_text)
    timeline = analyze_resume_timeline(resume_text)
    stem = re.sub(r"[_\-.]+", " ", Path(filename or "Candidate").stem).strip()
    fallback_name = re.sub(r"\b(resume|cv|updated|final)\b", "", stem, flags=re.IGNORECASE).strip(" -_") or "Uploaded Candidate"

    profile: Dict[str, Any] = {
        "fullName": fallback_name[:120],
        "email": email_m.group(0).lower() if email_m else "",
        "mobile": re.sub(r"\s+", "", phone_m.group(0)) if phone_m else "",
        "currentLocation": "",
        "totalExperience": f"{timeline['parsedExperienceYears']} years" if timeline.get("parsedExperienceYears") is not None else "",
        "skills": fallback_skills,
        "detectedPan": extract_pan_from_text(resume_text),
        "extractionProvider": "rule-based",
    }

    api_key = (groq_api_key or os.environ.get("GROQ_API_KEY", "")).strip()
    model = (groq_model or os.environ.get("GROQ_MODEL", "")).strip() or DEFAULT_GROQ_MODEL
    if not api_key or not clean_text:
        return profile

    system_prompt = (
        "Extract structured candidate details from this resume text. Respond ONLY with valid JSON: "
        '{"fullName": str, "email": str, "mobile": str, "currentLocation": str, '
        '"totalExperience": str (e.g. "3.5 years" or ""), '
        '"skills": [str] (up to 25 concrete technical, tool, and domain skills from the resume)}. '
        "Leave unknown fields as empty string. Do not invent information."
    )
    try:
        ai = _call_groq_raw(system_prompt, {"filename": filename, "resumeText": resume_text[:9000]}, api_key, model)
        if str(ai.get("fullName") or "").strip():
            profile["fullName"] = str(ai["fullName"]).strip()[:120]
        if str(ai.get("email") or "").strip() and "@" in str(ai["email"]):
            profile["email"] = str(ai["email"]).strip().lower()[:180]
        if str(ai.get("mobile") or "").strip():
            profile["mobile"] = str(ai["mobile"]).strip()[:30]
        if str(ai.get("currentLocation") or "").strip():
            profile["currentLocation"] = str(ai["currentLocation"]).strip()[:120]
        if str(ai.get("totalExperience") or "").strip():
            profile["totalExperience"] = str(ai["totalExperience"]).strip()[:40]
        ai_skills = _clean_str_list(ai.get("skills"), limit=25)
        if ai_skills:
            profile["skills"] = ai_skills
        profile["extractionProvider"] = "groq"
    except Exception as exc:
        logger.warning("Groq profile extraction failed (%s), using regex fallback", exc)
    return profile


def _compute_rule_based_match_score(
    application: Dict[str, Any],
    job: Dict[str, Any],
    resume_text: str,
    timeline: Dict[str, Any],
    detected_pan: str,
) -> Dict[str, Any]:
    answers = application.get("answers") if isinstance(application.get("answers"), dict) else {}
    candidate = application.get("candidate") if isinstance(application.get("candidate"), dict) else {}
    overrides = application.get("intelligenceOverrides") if isinstance(application.get("intelligenceOverrides"), dict) else {}

    corpus_parts = [
        resume_text,
        " ".join(str(v) for v in answers.values() if v),
        str(application.get("resumeName", "")),
        str(candidate.get("fullName", "")),
    ]
    corpus = _normalize_text(" ".join(corpus_parts))

    # 1. Skills match (60 points)
    skills = [str(s).strip() for s in (job.get("skills") or []) if str(s).strip()]
    matched_skills: List[str] = []
    missing_skills: List[str] = []
    for skill in skills:
        if _skill_in_corpus(skill, corpus):
            matched_skills.append(skill)
        else:
            missing_skills.append(skill)

    if skills:
        skills_pct = round(100 * len(matched_skills) / len(skills))
        skills_pts = round(60 * len(matched_skills) / len(skills))
    else:
        skills_pct = 100
        skills_pts = 55

    # 2. Experience split & fit (25 points)
    answer_years = _parse_years(answers.get("totalExperience"))
    total_exp = _parse_years(overrides.get("totalExperienceYears"))
    if total_exp is None:
        total_exp = answer_years if answer_years is not None else timeline["parsedExperienceYears"]

    relevant_exp = _parse_years(overrides.get("relevantExperienceYears"))
    if relevant_exp is None and total_exp is not None:
        # Estimate relevant tenure proportional to matched skills ratio (bounded cleanly)
        ratio = max(0.35, skills_pct / 100.0) if skills else 0.85
        relevant_exp = round(min(total_exp, total_exp * ratio), 1)

    min_y, max_y = _parse_range(job.get("experience"))
    if total_exp is None or min_y is None:
        exp_pts = 15
        exp_fit = "Not specified"
    elif min_y <= total_exp <= (max_y or min_y):
        exp_pts = 25
        exp_fit = "Strong fit"
    elif total_exp > (max_y or min_y):
        exp_pts = 22
        exp_fit = "Exceeds target"
    elif min_y - total_exp <= 1.5:
        exp_pts = 17
        exp_fit = "Close fit"
    else:
        exp_pts = 8
        exp_fit = "Below range"

    # 3. Location & Notice fit (15 points)
    job_loc = f"{job.get('location', '')} {job.get('locationShort', '')}".lower()
    cand_loc = str(answers.get("currentLocation", "")).strip().lower()
    loc_tokens = [tok for tok in re.split(r"[\s,/()-]+", job_loc) if len(tok) >= 3 and tok not in ("india", "hybrid", "site")]
    if "remote" in job_loc or (cand_loc and any(tok in cand_loc for tok in loc_tokens)):
        loc_pts = 8
        loc_fit = "Aligned"
    elif cand_loc and "india" in job_loc:
        loc_pts = 6
        loc_fit = "Relocation / Domestic"
    elif not cand_loc:
        loc_pts = 5
        loc_fit = "Unspecified"
    else:
        loc_pts = 3
        loc_fit = "Different location"

    cand_days = _parse_days(answers.get("noticePeriod"))
    max_notice_days = _parse_days(job.get("noticePeriod")) or 30
    if cand_days is None:
        notice_pts = 4
        notice_fit = "Unspecified"
    elif cand_days <= max_notice_days:
        notice_pts = 7
        notice_fit = "Within window"
    elif cand_days <= max_notice_days + 15:
        notice_pts = 4
        notice_fit = "Slightly longer"
    else:
        notice_pts = 2
        notice_fit = "Long notice"

    total_score = min(100, max(0, skills_pts + exp_pts + loc_pts + notice_pts))
    career_gaps_summary = str(overrides.get("careerGapsSummary") or "").strip() or timeline["careerGapsSummary"]
    activation_status = str(overrides.get("activationStatus") or "").strip() or timeline["activationStatus"]
    inactive_since = overrides.get("inactiveSince") if "inactiveSince" in overrides else timeline["inactiveSince"]

    extracted_skills = [skill for skill in KNOWN_SKILLS if _skill_in_corpus(skill, corpus)][:25]

    return {
        "matchScore": total_score,
        "detectedPan": detected_pan,
        "matchDetails": {
            "skillsPct": skills_pct,
            "meetsBenchmark": total_score >= BENCHMARK_SCORE,
            "benchmark": BENCHMARK_SCORE,
            "extractedSkills": extracted_skills,
            "matchedSkills": matched_skills,
            "missingSkills": missing_skills,
            "experienceFit": exp_fit,
            "locationFit": loc_fit,
            "noticeFit": notice_fit,
            "totalExperienceYears": total_exp,
            "relevantExperienceYears": relevant_exp,
            "careerGaps": timeline["careerGaps"],
            "careerGapsSummary": career_gaps_summary,
            "totalGapMonths": timeline["totalGapMonths"],
            "activationStatus": activation_status,
            "inactiveSince": inactive_since,
            "resumeTextDetected": len(resume_text.strip()) > 0,
            "analysisProvider": "rule-based",
            "analysisModel": None,
            "aiSummary": "",
            "strengths": [],
            "concerns": [],
            "interviewQuestions": [],
        },
    }


def compute_match_score(
    application: Dict[str, Any],
    job: Dict[str, Any],
    resume_path: Optional[Path],
    groq_api_key: str = "",
    groq_model: str = "",
    resume_bytes: Optional[bytes] = None,
    resume_filename: str = "",
) -> Dict[str, Any]:
    """Computes matchScore & matchDetails using Groq AI when configured, falling back to deterministic scoring."""
    if resume_bytes is not None:
        resume_text = extract_text_from_bytes(resume_bytes, resume_filename or str(application.get("resumeName", "")))
    else:
        resume_text = extract_resume_text(resume_path)
    timeline = analyze_resume_timeline(resume_text)
    detected_pan = extract_pan_from_text(resume_text)
    baseline = _compute_rule_based_match_score(application, job, resume_text, timeline, detected_pan)

    api_key = (groq_api_key or os.environ.get("GROQ_API_KEY", "")).strip()
    model = (groq_model or os.environ.get("GROQ_MODEL", "")).strip() or DEFAULT_GROQ_MODEL
    answers = application.get("answers") if isinstance(application.get("answers"), dict) else {}
    if not api_key or (not resume_text.strip() and not answers):
        return baseline

    prompt_payload = {
        "job": {
            "title": job.get("title", ""),
            "department": job.get("department", ""),
            "location": job.get("location", ""),
            "experience": job.get("experience", ""),
            "noticePeriod": job.get("noticePeriod", ""),
            "skills": job.get("skills") or [],
            "description": str(job.get("description", ""))[:4000],
        },
        "candidate": {
            "fullName": (application.get("candidate") or {}).get("fullName", ""),
            "answers": answers,
            "detectedTimeline": {
                "parsedExperienceYears": timeline.get("parsedExperienceYears"),
                "careerGapsSummary": timeline.get("careerGapsSummary"),
                "activationStatus": timeline.get("activationStatus"),
            },
            "resumeText": resume_text[:9000],
        },
    }

    try:
        ai = _call_groq_json(prompt_payload, api_key, model)
        raw_score = ai.get("matchScore")
        score = int(round(float(raw_score))) if raw_score is not None else baseline["matchScore"]
        score = min(100, max(0, score))

        md = dict(baseline["matchDetails"])
        extracted = _clean_str_list(ai.get("extractedSkills"), limit=25)
        if extracted:
            md["extractedSkills"] = extracted
        matched = _clean_str_list(ai.get("matchedSkills"), limit=20)
        missing = _clean_str_list(ai.get("missingSkills"), limit=20)
        if matched or missing:
            md["matchedSkills"] = matched
            md["missingSkills"] = missing
            total_s = len(matched) + len(missing)
            if total_s > 0:
                md["skillsPct"] = round(100 * len(matched) / total_s)

        overrides = application.get("intelligenceOverrides") if isinstance(application.get("intelligenceOverrides"), dict) else {}
        if overrides.get("totalExperienceYears") is None:
            md["totalExperienceYears"] = _coerce_float(ai.get("totalExperienceYears"), md["totalExperienceYears"])
        if overrides.get("relevantExperienceYears") is None:
            md["relevantExperienceYears"] = _coerce_float(ai.get("relevantExperienceYears"), md["relevantExperienceYears"])

        for key in ("experienceFit", "locationFit", "noticeFit"):
            val = str(ai.get(key) or "").strip()
            if val:
                md[key] = val[:40]

        # Recalculate career gaps & activation status in Python from AI-extracted work periods / lastWorkingDate
        now_dt = datetime.now(timezone.utc)
        current_idx = _ym_to_idx(now_dt.year, now_dt.month)
        ai_periods = ai.get("workPeriods")
        if isinstance(ai_periods, list) and ai_periods:
            ai_intervals: List[Tuple[int, int, bool]] = []
            for wp in ai_periods:
                if not isinstance(wp, dict):
                    continue
                s_idx, _ = _parse_date_token(str(wp.get("start") or ""), current_idx)
                e_idx, is_pres = _parse_date_token(str(wp.get("end") or ""), current_idx)
                if s_idx is not None and e_idx is not None and s_idx <= e_idx <= current_idx and (e_idx - s_idx <= 480):
                    ai_intervals.append((s_idx, e_idx, is_pres))
            if ai_intervals:
                ai_tl = _timeline_from_intervals(ai_intervals, current_idx)
                md["careerGaps"] = ai_tl["careerGaps"]
                md["totalGapMonths"] = ai_tl["totalGapMonths"]
                if not str(overrides.get("careerGapsSummary") or "").strip():
                    md["careerGapsSummary"] = ai_tl["careerGapsSummary"]
                if not str(overrides.get("activationStatus") or "").strip():
                    md["activationStatus"] = ai_tl["activationStatus"]
                if "inactiveSince" not in overrides:
                    md["inactiveSince"] = ai_tl["inactiveSince"]
        elif ai.get("lastWorkingDate") is not None:
            gap_info = compute_career_gap(str(ai.get("lastWorkingDate") or ""), today=now_dt)
            if gap_info["months"] is None or gap_info["months"] == 0:
                md["careerGaps"] = []
                md["totalGapMonths"] = 0
                if not str(overrides.get("careerGapsSummary") or "").strip():
                    md["careerGapsSummary"] = gap_info["display"] if gap_info["months"] is None else "None detected"
                if not str(overrides.get("activationStatus") or "").strip():
                    md["activationStatus"] = "Active"
                if "inactiveSince" not in overrides:
                    md["inactiveSince"] = None
            elif gap_info["months"] >= 3:
                g_label = _format_months(gap_info["months"])
                md["careerGaps"] = [{"from": gap_info["inactiveSince"], "to": "Present", "months": gap_info["months"], "label": g_label}]
                md["totalGapMonths"] = gap_info["months"]
                if not str(overrides.get("careerGapsSummary") or "").strip():
                    md["careerGapsSummary"] = f"{g_label} (1 gap)"
                if not str(overrides.get("activationStatus") or "").strip():
                    md["activationStatus"] = "Inactive"
                if "inactiveSince" not in overrides:
                    md["inactiveSince"] = gap_info["inactiveSince"]

        md["meetsBenchmark"] = score >= BENCHMARK_SCORE
        md["analysisProvider"] = "groq"
        md["analysisModel"] = model
        md["aiSummary"] = str(ai.get("aiSummary") or "").strip()[:800]
        md["strengths"] = _clean_str_list(ai.get("strengths"), limit=5)
        md["concerns"] = _clean_str_list(ai.get("concerns"), limit=5)
        md["interviewQuestions"] = _clean_str_list(ai.get("interviewQuestions"), limit=4)
        return {"matchScore": score, "detectedPan": detected_pan, "matchDetails": md}
    except urllib.error.HTTPError as exc:
        err_body = ""
        try:
            err_body = exc.read().decode("utf-8", errors="ignore")[:200]
        except Exception:
            pass
        detail = f"HTTP {exc.code}: {err_body or exc.reason}"[:240]
        logger.warning("Groq AI scoring failed (%s), using rule-based fallback", detail)
        baseline["matchDetails"]["analysisError"] = detail
        return baseline
    except (urllib.error.URLError, TimeoutError, KeyError, IndexError, TypeError, ValueError, json.JSONDecodeError) as exc:
        detail = str(exc)[:240] or type(exc).__name__
        logger.warning("Groq AI scoring failed (%s), using rule-based fallback", detail)
        baseline["matchDetails"]["analysisError"] = detail
        return baseline

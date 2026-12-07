"""Sending email over SMTP. Without SMTP settings (development) the email is printed in the server terminal."""
import html
import json
import logging
import smtplib
import time
import urllib.error
import urllib.request
from email.message import EmailMessage
from email.utils import parseaddr
from typing import Callable, List, Optional, Protocol, Sequence, Tuple

from .config import Settings

logger = logging.getLogger("candidate.email")


class Mailer(Protocol):
    def send(
        self, to: str, subject: str, text: str, html_body: Optional[str] = None, bcc: Optional[str] = None
    ) -> None: ...


class ConsoleMailer:
    """Development stand-in: shows the whole email, including the link, in the terminal."""

    def send(
        self, to: str, subject: str, text: str, html_body: Optional[str] = None, bcc: Optional[str] = None
    ) -> None:
        line = "=" * 70
        bcc_line = f"Bcc: {bcc}\n" if bcc else ""
        print(
            f"\n{line}\n[email not sent: SMTP is not configured]\nTo: {to}\n{bcc_line}Subject: {subject}\n\n{text}\n{line}\n",
            flush=True,
        )


class SmtpMailer:
    def __init__(self, settings: Settings):
        self._s = settings

    def _build_message(
        self, to: str, subject: str, text: str, html_body: Optional[str] = None, bcc: Optional[str] = None
    ) -> EmailMessage:
        msg = EmailMessage()
        msg["From"] = self._s.smtp_from
        msg["To"] = to
        if bcc:
            clean_bcc = ", ".join(addr.strip() for addr in bcc.split(",") if addr.strip())
            if clean_bcc:
                msg["Bcc"] = clean_bcc
        msg["Subject"] = subject
        msg.set_content(text)
        if html_body:
            msg.add_alternative(html_body, subtype="html")
        return msg

    def _open_connection(self) -> smtplib.SMTP:
        if self._s.smtp_security == "ssl":
            server: smtplib.SMTP = smtplib.SMTP_SSL(self._s.smtp_host, self._s.smtp_port, timeout=20)
        else:
            server = smtplib.SMTP(self._s.smtp_host, self._s.smtp_port, timeout=20)
        if self._s.smtp_security == "starttls":
            server.starttls()
        if self._s.smtp_user:
            server.login(self._s.smtp_user, self._s.smtp_password)
        return server

    def send(
        self, to: str, subject: str, text: str, html_body: Optional[str] = None, bcc: Optional[str] = None
    ) -> None:
        msg = self._build_message(to, subject, text, html_body, bcc=bcc)
        server = self._open_connection()
        try:
            server.send_message(msg)
        finally:
            try:
                server.quit()
            except Exception:
                pass

    def send_batch(
        self,
        items: Sequence[Tuple[int, str, str, str, Optional[str], Optional[str]]],
        rate_per_second: float = 10.0,
    ) -> List[Tuple[int, Optional[str]]]:
        """Sends a batch of (item_id, to, subject, text, html_body, bcc) reusing one SMTP connection."""
        if not items:
            return []
        delay = (1.0 / rate_per_second) if rate_per_second > 0 and len(items) > 1 else 0.0
        results: List[Tuple[int, Optional[str]]] = []
        server: Optional[smtplib.SMTP] = None
        try:
            for idx, entry in enumerate(items):
                if idx > 0 and delay > 0:
                    time.sleep(delay)
                item_id, to, subject, text, html_body = entry[:5]
                bcc = entry[5] if len(entry) > 5 else None
                try:
                    if server is None:
                        server = self._open_connection()
                    msg = self._build_message(to, subject, text, html_body, bcc=bcc)
                    try:
                        server.send_message(msg)
                    except smtplib.SMTPServerDisconnected:
                        server = self._open_connection()
                        server.send_message(msg)
                    results.append((item_id, None))
                except Exception as exc:
                    results.append((item_id, str(exc)[:500] or type(exc).__name__))
        finally:
            if server is not None:
                try:
                    server.quit()
                except Exception:
                    pass
        return results


class ResendMailer:
    """HTTPS-based email delivery via Resend API (works on hosts like Render that block SMTP ports)."""

    def __init__(self, settings: Settings):
        self._api_key = settings.resend_api_key
        self._from = settings.smtp_from

    def send(
        self, to: str, subject: str, text: str, html_body: Optional[str] = None, bcc: Optional[str] = None
    ) -> None:
        payload: dict = {
            "from": self._from,
            "to": [to],
            "subject": subject,
            "text": text,
        }
        if html_body:
            payload["html"] = html_body
        if bcc:
            clean_bcc = [addr.strip() for addr in bcc.split(",") if addr.strip()]
            if clean_bcc:
                payload["bcc"] = clean_bcc
        req = urllib.request.Request(
            "https://api.resend.com/emails",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
                "User-Agent": "HireScreen-Candidate/1.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                if resp.status >= 400:
                    raise RuntimeError(f"Resend API returned {resp.status}")
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="ignore")[:300]
            raise RuntimeError(f"Resend API {exc.code}: {err_body or exc.reason}") from exc


class BrevoMailer:
    """HTTPS-based email delivery via Brevo API (works on Render free tier and sends to any recipient)."""

    def __init__(self, settings: Settings):
        self._api_key = settings.brevo_api_key
        name, addr = parseaddr(settings.smtp_from)
        self._sender = {"email": addr or "no-reply@localhost", **({"name": name} if name else {})}

    def send(
        self, to: str, subject: str, text: str, html_body: Optional[str] = None, bcc: Optional[str] = None
    ) -> None:
        payload: dict = {
            "sender": self._sender,
            "to": [{"email": to}],
            "subject": subject,
            "textContent": text,
        }
        if html_body:
            payload["htmlContent"] = html_body
        if bcc:
            clean_bcc = [{"email": addr.strip()} for addr in bcc.split(",") if addr.strip()]
            if clean_bcc:
                payload["bcc"] = clean_bcc
        req = urllib.request.Request(
            "https://api.brevo.com/v3/smtp/email",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "api-key": self._api_key,
                "Content-Type": "application/json",
                "User-Agent": "HireScreen-Candidate/1.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                if resp.status >= 400:
                    raise RuntimeError(f"Brevo API returned {resp.status}")
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="ignore")[:300]
            raise RuntimeError(f"Brevo API {exc.code}: {err_body or exc.reason}") from exc


def build_mailer(settings: Settings) -> Mailer:
    if settings.brevo_api_key:
        return BrevoMailer(settings)
    if settings.resend_api_key:
        return ResendMailer(settings)
    return SmtpMailer(settings) if settings.smtp_host else ConsoleMailer()


def send_safely(
    mailer: Mailer, to: str, subject: str, text: str, html_body: Optional[str] = None, bcc: Optional[str] = None
) -> None:
    """Runs in the background: a mail failure is logged, never shown to the candidate."""
    try:
        if bcc:
            mailer.send(to, subject, text, html_body, bcc=bcc)
        else:
            mailer.send(to, subject, text, html_body)
    except Exception:
        logger.exception("Could not send email to %s", to)


# ---------- message templates ----------

def _wrap_html(inner: str) -> str:
    return (
        '<div style="font-family:Inter,Arial,sans-serif;font-size:14px;color:#111c2d;line-height:1.5;max-width:520px">'
        f"{inner}"
        '<p style="color:#505f76;font-size:12px;margin-top:24px">HireScreen Careers</p></div>'
    )


def verification_email(name: str, link: str, valid_hours: int) -> Tuple[str, str, str]:
    subject = "Verify your email for HireScreen Careers"
    text = (
        f"Hi {name},\n\n"
        "Please verify your email address to activate your HireScreen Careers account:\n\n"
        f"{link}\n\n"
        f"This link is valid for {valid_hours} hours. If you did not create this account, you can ignore this email.\n\n"
        "HireScreen Careers"
    )
    body = _wrap_html(
        f"<p>Hi {html.escape(name)},</p>"
        "<p>Please verify your email address to activate your HireScreen Careers account.</p>"
        f'<p><a href="{html.escape(link)}" style="background:#1d4ed8;color:#fff;padding:10px 18px;'
        'border-radius:4px;text-decoration:none;display:inline-block">Verify email</a></p>'
        f'<p style="color:#505f76;font-size:12px">Or copy this link into your browser:<br>{html.escape(link)}</p>'
        f"<p>This link is valid for {valid_hours} hours. If you did not create this account, you can ignore this email.</p>"
    )
    return subject, text, body


def password_reset_email(name: str, link: str, valid_minutes: int) -> Tuple[str, str, str]:
    subject = "Reset your HireScreen Careers password"
    text = (
        f"Hi {name},\n\n"
        "We received a request to reset your HireScreen Careers password. Use this link to choose a new one:\n\n"
        f"{link}\n\n"
        f"This link is valid for {valid_minutes} minutes. If you did not ask for this, you can ignore this email "
        "and your password will stay the same.\n\n"
        "HireScreen Careers"
    )
    body = _wrap_html(
        f"<p>Hi {html.escape(name)},</p>"
        "<p>We received a request to reset your HireScreen Careers password.</p>"
        f'<p><a href="{html.escape(link)}" style="background:#1d4ed8;color:#fff;padding:10px 18px;'
        'border-radius:4px;text-decoration:none;display:inline-block">Choose a new password</a></p>'
        f'<p style="color:#505f76;font-size:12px">Or copy this link into your browser:<br>{html.escape(link)}</p>'
        f"<p>This link is valid for {valid_minutes} minutes. If you did not ask for this, ignore this email "
        "and your password will stay the same.</p>"
    )
    return subject, text, body


# ---------- application emails (Part C) ----------
# Candidates only ever read: a greeting, the job title and the NEW status. Nothing from HR is added here.

APPLICATIONS_PATH = "/applications"  # the "My Applications" page of the candidate portal


def applications_link(frontend_url: str) -> str:
    return f"{frontend_url.rstrip('/')}{APPLICATIONS_PATH}"


# What each status says to the candidate. Keys are the 5 statuses HR can set (see app/statuses.py).
STATUS_MESSAGES = {
    "Under review": "Your application is now under review.",
    "Shortlisted": (
        "Good news: you have been shortlisted for this role at HireScreen Technologies. "
        "Your profile and screening answers are now with the hiring manager."
    ),
    "Interview scheduled": "An interview has been scheduled for you. Please find the session details and join link below.",
    "Selected": "Congratulations! You have been selected for this position.",
    "Not selected": (
        "Thank you for taking the time to apply. After careful review, we will not be moving forward "
        "with your application for this role at this time. You are welcome to reapply for this position after 3 months."
    ),
}


def _link_button(link: str, label: str) -> str:
    return (
        f'<p><a href="{html.escape(link)}" style="background:#1d4ed8;color:#fff;padding:10px 18px;'
        f'border-radius:4px;text-decoration:none;display:inline-block">{html.escape(label)}</a></p>'
    )


def application_received_email(name: str, job_title: str, link: str) -> Tuple[str, str, str]:
    subject = f"We received your application: {job_title}"
    text = (
        f"Hi {name},\n\n"
        f"Thank you for applying for {job_title}. We have received your application.\n\n"
        "You can follow its status here:\n"
        f"{link}\n\n"
        "HireScreen Careers"
    )
    body = _wrap_html(
        f"<p>Hi {html.escape(name)},</p>"
        f"<p>Thank you for applying for <strong>{html.escape(job_title)}</strong>. We have received your application.</p>"
        + _link_button(link, "View my applications")
    )
    return subject, text, body


def rejection_email(name: str, job_title: str, link: str) -> Tuple[str, str, str]:
    """Candidate rejection email (friendly wording, mentions 3-month reapplication cooldown)."""
    return status_changed_email(name, job_title, "Not selected", link)


def status_changed_email(
    name: str,
    job_title: str,
    status: str,
    link: str,
    interview_details: Optional[dict] = None,
) -> Tuple[str, str, str]:
    """Only the new status (plus safe interview link/time if scheduled). No scores, notes, or internal details."""
    message = STATUS_MESSAGES.get(status, f"The status of your application is now: {status}.")
    subject = f"Update on your application: {job_title}"

    iv_text = ""
    iv_html = ""
    join_button = ""
    if status == "Interview scheduled" and isinstance(interview_details, dict):
        round_name = str(interview_details.get("round") or "").strip()
        date_str = str(interview_details.get("date") or "").strip()
        time_str = str(interview_details.get("time") or "").strip()
        duration = str(interview_details.get("duration") or "").strip()
        platform = str(interview_details.get("platform") or "").strip()
        panel_name = str(interview_details.get("interviewerName") or "").strip()
        focus_areas = str(interview_details.get("focusAreas") or "").strip()
        meeting_link = str(interview_details.get("meetingLink") or "").strip()
        lines = []
        html_rows = []
        if round_name:
            lines.append(f"Round: {round_name}")
            html_rows.append(f"<strong>Round:</strong> {html.escape(round_name)}")
        if date_str or time_str:
            when = f"{date_str} {time_str}".strip() + (f" ({duration})" if duration else "")
            lines.append(f"When: {when}")
            html_rows.append(f"<strong>When:</strong> {html.escape(when)}")
        if platform:
            lines.append(f"Platform: {platform}")
            html_rows.append(f"<strong>Platform:</strong> {html.escape(platform)}")
        if panel_name:
            lines.append(f"Panel: {panel_name}")
            html_rows.append(f"<strong>Panel:</strong> {html.escape(panel_name)}")
        if focus_areas:
            lines.append(f"Agenda: {focus_areas}")
            html_rows.append(f"<strong>Agenda:</strong> {html.escape(focus_areas)}")
        if meeting_link and meeting_link.startswith(("http://", "https://")):
            lines.append(f"Meeting link: {meeting_link}")
            html_rows.append(
                f'<strong>Meeting link:</strong> <a href="{html.escape(meeting_link)}">{html.escape(meeting_link)}</a>'
            )
            join_button = _link_button(meeting_link, "Join Interview")
        if lines:
            iv_text = "\n" + "\n".join(lines) + "\n"
            iv_html = (
                '<div style="background:#f0f3ff;border:1px solid #d8e3fb;border-radius:6px;padding:12px 14px;margin:12px 0">'
                + "<br>".join(html_rows)
                + "</div>"
            )

    text = (
        f"Hi {name},\n\n"
        f"There is an update on your application for {job_title}.\n\n"
        f"Status: {status}\n"
        f"{message}\n"
        f"{iv_text}\n"
        "You can see all your applications here:\n"
        f"{link}\n\n"
        "HireScreen Careers"
    )
    body = _wrap_html(
        f"<p>Hi {html.escape(name)},</p>"
        f"<p>There is an update on your application for <strong>{html.escape(job_title)}</strong>.</p>"
        f'<p style="font-size:16px"><strong>Status: {html.escape(status)}</strong></p>'
        f"<p>{html.escape(message)}</p>"
        f"{iv_html}"
        f"{join_button}"
        + _link_button(link, "View my applications")
    )
    return subject, text, body

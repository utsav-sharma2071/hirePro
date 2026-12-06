"""Input rules. They mirror the React sign-up form (src/utils/validators.js); the server is the real check."""
import re
from typing import Dict

EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")
MOBILE_RE = re.compile(r"^[6-9]\d{9}$")
MAX_EMAIL = 254
MAX_NAME = 100
MAX_PASSWORD = 128

PASSWORD_RULE_MESSAGE = "Password must be at least 8 characters and include 1 number."


def normalise_email(value: str) -> str:
    return (value or "").strip().lower()


def normalise_name(value: str) -> str:
    return " ".join((value or "").split())


def normalise_mobile(value: str) -> str:
    digits = re.sub(r"\D", "", value or "")
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    return digits


def validate_email(value: str) -> str:
    email = normalise_email(value)
    if not email:
        return "Email address is required."
    if len(email) > MAX_EMAIL or not EMAIL_RE.match(email):
        return "Enter a valid email address, for example name@example.com."
    return ""


def validate_full_name(value: str) -> str:
    name = normalise_name(value)
    if not name:
        return "Full name is required."
    if len(name) < 2:
        return "Enter your full name."
    if len(name) > MAX_NAME:
        return "Full name is too long."
    if any(ord(ch) < 32 for ch in name):
        return "Full name contains invalid characters."
    return ""


def validate_mobile(value: str) -> str:
    digits = normalise_mobile(value)
    if not digits:
        return "Mobile number is required."
    if not MOBILE_RE.match(digits):
        return "Enter a valid 10-digit mobile number."
    return ""


def validate_password(value: str) -> str:
    if not value:
        return "Password is required."
    if len(value) > MAX_PASSWORD:
        return f"Password must be at most {MAX_PASSWORD} characters."
    if len(value) < 8 or not re.search(r"\d", value):
        return PASSWORD_RULE_MESSAGE
    return ""


def validate_signup(full_name: str, email: str, mobile: str, password: str) -> Dict[str, str]:
    checks = {
        "fullName": validate_full_name(full_name),
        "email": validate_email(email),
        "mobile": validate_mobile(mobile),
        "password": validate_password(password),
    }
    return {field: message for field, message in checks.items() if message}

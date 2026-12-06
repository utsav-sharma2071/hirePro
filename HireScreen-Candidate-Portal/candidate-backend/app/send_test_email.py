"""Check your email settings (SMTP_* in .env) by sending one test email:

    python -m app.send_test_email you@example.com

With SMTP_HOST empty the email is just printed in the terminal (that is the safe way to test first).
If something is wrong you get the real error message instead of a silent failure.
"""
import sys

from .config import load_settings
from .emailer import build_mailer


def main() -> int:
    if len(sys.argv) != 2 or "@" not in sys.argv[1]:
        print("Usage: python -m app.send_test_email you@example.com")
        return 2
    settings = load_settings()
    where = f"{settings.smtp_host}:{settings.smtp_port} ({settings.smtp_security})" if settings.smtp_host else "the terminal (SMTP_HOST is empty)"
    print(f"Sending a test email to {sys.argv[1]} using {where} ...")
    try:
        build_mailer(settings).send(
            sys.argv[1],
            "HireScreen Careers test email",
            "If you can read this, your email settings work.\n\nHireScreen Careers",
            "<p>If you can read this, your email settings work.</p>",
        )
    except Exception as exc:  # show the real reason, e.g. wrong password or blocked port
        print(f"FAILED: {type(exc).__name__}: {exc}")
        return 1
    print("Done." if settings.smtp_host else "Done (printed above, nothing was really sent).")
    return 0


if __name__ == "__main__":
    sys.exit(main())

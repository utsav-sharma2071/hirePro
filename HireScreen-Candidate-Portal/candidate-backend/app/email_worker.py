"""Standalone scalable worker entrypoint: `python -m app.email_worker`."""
import logging
import signal
import time

from .config import load_settings
from .database import make_engine, make_session_factory
from .email_queue import process_email_queue
from .emailer import build_mailer

logger = logging.getLogger("candidate.email_worker")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = load_settings()
    engine = make_engine(settings.database_url)
    session_factory = make_session_factory(engine)
    mailer = build_mailer(settings)
    poll_seconds = max(1, settings.email_queue_poll_seconds or 5)
    running = True

    def stop(_signum, _frame):
        nonlocal running
        running = False

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    logger.info("Email queue worker started (batch=%s, poll=%ss)", settings.email_queue_batch_size, poll_seconds)

    while running:
        stats = process_email_queue(
            session_factory,
            mailer,
            batch_size=settings.email_queue_batch_size,
            rate_per_second=settings.email_rate_per_second,
        )
        if stats["claimed"] > 0:
            logger.info("Processed email batch: %s", stats)
            if stats["claimed"] >= settings.email_queue_batch_size:
                continue  # immediately drain backlog at scale without sleeping
        time.sleep(poll_seconds)


if __name__ == "__main__":
    main()

"""Re-application eligibility and 3-month rejection cooldown helpers."""
import calendar
from datetime import datetime
from typing import Optional, Tuple

from .models import Application
from .statuses import NOT_SELECTED

REAPPLICATION_COOLDOWN_MONTHS = 3


def add_months(moment: datetime, months: int = REAPPLICATION_COOLDOWN_MONTHS) -> datetime:
    """Adds calendar months to a UTC datetime, clamping day to the target month's length."""
    zero_month = (moment.month - 1) + months
    year = moment.year + zero_month // 12
    month = zero_month % 12 + 1
    last_day = calendar.monthrange(year, month)[1]
    return moment.replace(year=year, month=month, day=min(moment.day, last_day))


def application_eligibility(latest: Optional[Application], now: datetime) -> Tuple[bool, bool, Optional[str]]:
    """Evaluate a candidate's eligibility to apply to a job based on their latest application.

    Returns (blocks_new_apply, is_cooldown, reapply_after_iso_date).
    - No prior application -> (False, False, None)
    - Prior application not rejected -> (True, False, None)
    - Prior application rejected within 3 months -> (True, True, 'YYYY-MM-DD')
    - Prior application rejected >= 3 months ago -> (False, False, None)
    """
    if latest is None:
        return False, False, None
    if latest.status != NOT_SELECTED:
        return True, False, None
    eligible_at = add_months(latest.status_updated_at, REAPPLICATION_COOLDOWN_MONTHS)
    if now < eligible_at:
        return True, True, eligible_at.date().isoformat()
    return False, False, None

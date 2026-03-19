from datetime import datetime

from croniter import croniter


def compute_next_run(cron_expr: str, from_time: datetime) -> datetime:
    """Compute the next run time for a cron expression starting from from_time."""
    cron = croniter(cron_expr, from_time)
    return cron.get_next(datetime)


def validate_cron_expr(cron_expr: str) -> bool:
    """Return True if cron_expr is a valid cron expression."""
    return croniter.is_valid(cron_expr)

"""Background scheduler process.

Run it as its own process (never inside the API workers, or jobs would run once
per worker):

    python -m app.jobs.scheduler

Jobs:
- fetch_prices: every PRICE_FETCH_INTERVAL_MINUTES
- alerts: every 5 minutes (each farmer is sent at most once per period)
- retries: every 15 minutes
- retention: daily at 03:30 local time
"""

from __future__ import annotations

import logging
import signal

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.database.session import build_session_factory
from app.jobs.daily_alerts import run_alerts
from app.jobs.fetch_prices import run_fetch_prices
from app.jobs.retry_notifications import run_retention, run_retries

logger = logging.getLogger("krishikavach.scheduler")


def build_scheduler() -> BlockingScheduler:
    settings = get_settings()
    factory = build_session_factory(settings)
    scheduler = BlockingScheduler(timezone=settings.app_timezone)
    common = {"max_instances": 1, "coalesce": True, "misfire_grace_time": 300}
    scheduler.add_job(
        run_fetch_prices,
        IntervalTrigger(minutes=settings.price_fetch_interval_minutes),
        args=[settings, factory],
        id="fetch_prices",
        next_run_time=None,
        **common,
    )
    scheduler.add_job(
        run_alerts, IntervalTrigger(minutes=5), args=[settings, factory], id="alerts", **common
    )
    scheduler.add_job(
        run_retries, IntervalTrigger(minutes=15), args=[settings, factory], id="retries", **common
    )
    scheduler.add_job(
        run_retention,
        CronTrigger(hour=3, minute=30),
        args=[settings, factory],
        id="retention",
        **common,
    )
    return scheduler


def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    scheduler = build_scheduler()
    # Fetch once at startup so a fresh deployment has data quickly.
    from datetime import datetime

    scheduler.get_job("fetch_prices").modify(next_run_time=datetime.now(scheduler.timezone))

    def _stop(*_: object) -> None:
        logger.info("Stopping scheduler")
        scheduler.shutdown(wait=False)

    signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGTERM, _stop)
    logger.info(
        "Scheduler started (tz=%s, sms_enabled=%s)", settings.app_timezone, settings.sms_enabled
    )
    scheduler.start()


if __name__ == "__main__":
    main()

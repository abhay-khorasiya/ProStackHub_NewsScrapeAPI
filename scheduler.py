# ==========================================================
# scheduler.py
# Background scheduler for NewsScrape API
# ==========================================================

import atexit
import logging
from datetime import datetime, timezone
from threading import Lock
from typing import Any

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

from config_loader import load_config
from scraper import run_scrape


# ==========================================================
# CONFIGURATION
# ==========================================================

CONFIG = load_config()

SCHEDULER_CONFIG = CONFIG["scheduler"]

SCHEDULER_ENABLED = SCHEDULER_CONFIG.get(
    "enabled",
    True,
)

INTERVAL_HOURS = float(
    SCHEDULER_CONFIG.get(
        "interval_hours",
        6,
    )
)


# ==========================================================
# LOGGER
# ==========================================================

logger = logging.getLogger(
    "newscrape"
)


# ==========================================================
# SCHEDULER INSTANCE
# ==========================================================

scheduler = BackgroundScheduler(
    timezone="UTC"
)


# ==========================================================
# LOCK
# ==========================================================
# Prevents multiple scrape jobs from running at the same time.
# ==========================================================

scrape_lock = Lock()


# ==========================================================
# SCHEDULER STATE
# ==========================================================

_scheduler_started = False


# ==========================================================
# TIME HELPER
# ==========================================================

def utc_now() -> str:
    """
    Return the current UTC datetime in ISO format.
    """

    return datetime.now(
        timezone.utc
    ).isoformat()


# ==========================================================
# SCHEDULED SCRAPE JOB
# ==========================================================

def scheduled_scrape_job() -> None:
    """
    Run the scraper automatically.

    The lock ensures that a second scheduled scrape cannot
    start while the previous scrape is still running.
    """

    if not scrape_lock.acquire(
        blocking=False
    ):

        logger.warning(
            "Scheduled scrape skipped because "
            "another scrape is already running."
        )

        return

    try:

        logger.info(
            "=" * 60
        )

        logger.info(
            "Scheduled scrape started at %s",
            utc_now(),
        )

        result = run_scrape()

        logger.info(
            (
                "Scheduled scrape completed | "
                "run_id=%s | "
                "status=%s | "
                "scraped=%s | "
                "new=%s | "
                "duplicates=%s"
            ),
            result.get("run_id"),
            result.get("status"),
            result.get(
                "total_scraped"
            ),
            result.get(
                "new_articles"
            ),
            result.get(
                "duplicates"
            ),
        )

        logger.info(
            "=" * 60
        )

    except Exception as error:

        logger.exception(
            "Scheduled scrape failed: %s",
            error,
        )

    finally:

        scrape_lock.release()


# ==========================================================
# ADD SCHEDULED JOB
# ==========================================================

def add_scrape_job() -> None:
    """
    Add the repeating scrape job to APScheduler.

    Existing job with the same ID will be replaced.
    """

    scheduler.add_job(
        scheduled_scrape_job,

        trigger=IntervalTrigger(
            hours=INTERVAL_HOURS
        ),

        id="news_scrape_job",

        name=(
            "NewsScrape automatic scraping"
        ),

        replace_existing=True,

        max_instances=1,

        coalesce=True,

        misfire_grace_time=300,
    )


# ==========================================================
# START SCHEDULER
# ==========================================================

def start_scheduler() -> bool:
    """
    Start APScheduler.

    Returns:
        True  -> scheduler started
        False -> scheduler disabled or already running
    """

    global _scheduler_started

    if not SCHEDULER_ENABLED:

        logger.info(
            "Scheduler is disabled in config.yaml"
        )

        return False

    if _scheduler_started:

        logger.info(
            "Scheduler is already started."
        )

        return False

    if scheduler.running:

        _scheduler_started = True

        return False

    add_scrape_job()

    scheduler.start()

    _scheduler_started = True

    logger.info(
        (
            "Scheduler started successfully. "
            "News scraping will run every %s hour(s)."
        ),
        INTERVAL_HOURS,
    )

    return True


# ==========================================================
# STOP SCHEDULER
# ==========================================================

def stop_scheduler() -> bool:
    """
    Stop APScheduler safely.

    Returns:
        True  -> scheduler stopped
        False -> scheduler was not running
    """

    global _scheduler_started

    if not scheduler.running:

        _scheduler_started = False

        return False

    scheduler.shutdown(
        wait=False
    )

    _scheduler_started = False

    logger.info(
        "Scheduler stopped."
    )

    return True


# ==========================================================
# GET NEXT RUN TIME
# ==========================================================

def get_next_run_time() -> str | None:
    """
    Return the next scheduled scrape time.
    """

    job = scheduler.get_job(
        "news_scrape_job"
    )

    if job is None:

        return None

    next_run = job.next_run_time

    if next_run is None:

        return None

    return next_run.isoformat()


# ==========================================================
# GET SCHEDULER STATUS
# ==========================================================

def get_scheduler_status() -> dict[str, Any]:
    """
    Return scheduler status information.

    This will later be included in the /health API endpoint.
    """

    running = scheduler.running

    next_run_time = None

    if running:

        next_run_time = (
            get_next_run_time()
        )

    return {
        "enabled": (
            SCHEDULER_ENABLED
        ),

        "running": running,

        "interval_hours": (
            INTERVAL_HOURS
        ),

        "next_run_time": (
            next_run_time
        ),
    }


# ==========================================================
# MANUAL SCHEDULER TEST
# ==========================================================

def print_scheduler_status() -> None:
    """
    Print scheduler status in a readable format.
    """

    status = (
        get_scheduler_status()
    )

    print(
        "=" * 60
    )

    print(
        "NewsScrape Scheduler Status"
    )

    print(
        "=" * 60
    )

    print(
        f"Enabled       : "
        f"{status['enabled']}"
    )

    print(
        f"Running       : "
        f"{status['running']}"
    )

    print(
        f"Interval      : "
        f"{status['interval_hours']} hours"
    )

    print(
        f"Next Run Time : "
        f"{status['next_run_time']}"
    )

    print(
        "=" * 60
    )


# ==========================================================
# CLEAN SHUTDOWN
# ==========================================================

def shutdown_scheduler() -> None:
    """
    Automatically stop scheduler when Python exits.
    """

    try:

        if scheduler.running:

            scheduler.shutdown(
                wait=False
            )

    except Exception:

        pass


atexit.register(
    shutdown_scheduler
)


# ==========================================================
# DIRECT EXECUTION
# ==========================================================

if __name__ == "__main__":

    print()
    print(
        "Starting NewsScrape scheduler test..."
    )
    print()

    started = start_scheduler()

    print_scheduler_status()

    if started:

        print()
        print(
            "Scheduler started successfully."
        )

        print(
            (
                "It is configured to scrape "
                f"every {INTERVAL_HOURS} hours."
            )
        )

        print()

        print(
            "Press Ctrl+C to stop."
        )

        try:

            # Keep this script running only for
            # manual scheduler testing.
            while True:

                import time

                time.sleep(
                    1
                )

        except KeyboardInterrupt:

            print()
            print(
                "Stopping scheduler..."
            )

            stop_scheduler()

            print(
                "Scheduler stopped."
            )

    else:

        print()
        print(
            "Scheduler did not start."
        )
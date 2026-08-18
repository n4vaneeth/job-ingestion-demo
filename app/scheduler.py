import logging
import random

from apscheduler.schedulers.background import BackgroundScheduler

from .config import settings
from .db import log_run
from .ingest import run_ingest

logger = logging.getLogger("scheduler")
scheduler = BackgroundScheduler()


def run_and_log():
    result = run_ingest()
    log_run(result.source_used, result.count, result.errors)
    logger.info(
        "ingest run complete: source=%s count=%d errors=%s",
        result.source_used, result.count, result.errors,
    )
    return result


def start_scheduler():
    # Jittered interval -- a perfectly regular "every N minutes exactly" is
    # itself a detectable pattern. +/- a few minutes of randomness.
    minutes = max(settings.INGEST_INTERVAL_MINUTES + random.randint(-5, 5), 5)
    scheduler.add_job(run_and_log, "interval", minutes=minutes)
    scheduler.start()

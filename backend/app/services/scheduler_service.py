import logging
import os
from datetime import datetime, timedelta, timezone
from threading import Lock

from apscheduler.schedulers.background import BackgroundScheduler

from app.core.database import SessionLocal
from app.services.ingestion_service import ingest_market_news

logger = logging.getLogger(__name__)

INITIAL_JOB_ID = "initial_news_ingestion"
HOURLY_JOB_ID = "hourly_news_ingestion"
scheduler = BackgroundScheduler(timezone="UTC")
_ingestion_lock = Lock()
_status_lock = Lock()
_status = {"last_successful_ingestion_at": None, "last_result": None, "last_failure_at": None}


def _initial_delay_seconds() -> int:
    try:
        return max(0, int(os.getenv("NEWS_INITIAL_INGEST_DELAY_SECONDS", "15")))
    except ValueError:
        return 15


def _safe_result(stats: dict) -> dict:
    return {key: int(stats.get(key, 0)) for key in ("fetched", "inserted", "skipped", "failed")}


def _set_status(*, success: dict | None = None, failed: bool = False) -> None:
    now = datetime.now(timezone.utc).isoformat()
    with _status_lock:
        if success is not None:
            _status["last_successful_ingestion_at"] = now
            _status["last_result"] = _safe_result(success)
        if failed:
            _status["last_failure_at"] = now


def ingestion_status() -> dict:
    """Return a public-safe scheduler snapshot without provider details."""
    jobs = (scheduler.get_job(INITIAL_JOB_ID), scheduler.get_job(HOURLY_JOB_ID))
    next_runs = [job.next_run_time for job in jobs if job and job.next_run_time]
    with _status_lock:
        status = dict(_status)
    status["next_scheduled_execution_at"] = min(next_runs).isoformat() if next_runs else None
    return status


def scheduled_news_ingestion():
    """Fetch and persist financial news without overlapping scheduler executions."""
    if not _ingestion_lock.acquire(blocking=False):
        logger.warning("Scheduled news ingestion skipped because another run is active")
        return

    db = SessionLocal()
    try:
        logger.info("Scheduled news ingestion started")
        stats = ingest_market_news(db=db, symbols=None, limit=10)
        _set_status(success=stats)
        logger.info("Scheduled news ingestion completed (result=%s)", _safe_result(stats))
    except Exception as error:
        db.rollback()
        _set_status(failed=True)
        logger.error("Scheduled news ingestion failed (category=%s)", type(error).__name__)
    finally:
        db.close()
        _ingestion_lock.release()


def start_scheduler():
    """Register one delayed startup run and one hourly run for this process."""
    if scheduler.running:
        logger.info("News scheduler is already running")
        return

    run_date = datetime.now(timezone.utc) + timedelta(seconds=_initial_delay_seconds())
    scheduler.add_job(
        scheduled_news_ingestion,
        trigger="date",
        run_date=run_date,
        id=INITIAL_JOB_ID,
        name="Initial Global Financial News Ingestion",
        replace_existing=True,
        max_instances=1,
    )
    scheduler.add_job(
        scheduled_news_ingestion,
        trigger="interval",
        hours=1,
        id=HOURLY_JOB_ID,
        name="Hourly Global Financial News Ingestion",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    scheduler.start()
    logger.info("News scheduler started; initial ingestion scheduled for %s", run_date.isoformat())


def stop_scheduler():
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("News scheduler stopped")

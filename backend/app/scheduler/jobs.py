from __future__ import annotations

import logging

from apscheduler.schedulers.background import BackgroundScheduler

from app.collectors.orchestrator import run_source_sync
from app.config import get_settings
from app.db.session import SessionLocal
from app.notifications.service import dispatch_tracked_deadline_reminders

logger = logging.getLogger(__name__)
_scheduler: BackgroundScheduler | None = None


def scheduled_source_sync_job() -> None:
    db = SessionLocal()
    try:
        summaries = run_source_sync(db)
        logger.info("Periyodik resmî kaynak taraması tamamlandı: %s", summaries)
    except Exception as exc:
        logger.exception("Periyodik kaynak taramasında beklenmeyen hata: %s", exc)
    finally:
        db.close()


def scheduled_deadline_reminder_job() -> None:
    db = SessionLocal()
    try:
        count = dispatch_tracked_deadline_reminders(db)
        logger.info("Son başvuru hatırlatma kontrolü tamamlandı (üretilen: %d).", count)
    except Exception as exc:
        logger.exception("Son başvuru hatırlatma görevinde hata: %s", exc)
    finally:
        db.close()


def start_scheduler() -> None:
    global _scheduler
    settings = get_settings()
    if settings.app_env == "test" or not settings.enable_scheduler:
        return
    if _scheduler is not None and _scheduler.running:
        return

    scheduler = BackgroundScheduler(timezone="Europe/Istanbul")
    scheduler.add_job(
        scheduled_source_sync_job,
        trigger="interval",
        minutes=max(5, settings.scheduler_interval_minutes),
        id="official_source_sync",
        replace_existing=True,
        max_instances=1,
    )
    scheduler.add_job(
        scheduled_deadline_reminder_job,
        trigger="interval",
        hours=6,
        id="tracked_deadline_reminders",
        replace_existing=True,
        max_instances=1,
    )
    scheduler.start()
    _scheduler = scheduler


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        if _scheduler.running:
            _scheduler.shutdown(wait=False)
        _scheduler = None

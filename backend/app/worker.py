from __future__ import annotations

import logging
import signal
import threading

from app.config import get_settings
from app.db.base import Base
from app.db.seed import ensure_reference_data, seed_demo_announcements
from app.db.session import SessionLocal, engine
from app.scheduler.jobs import start_scheduler, stop_scheduler

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("app.worker")


def main() -> None:
    settings = get_settings()
    if settings.database_url.startswith("sqlite"):
        Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_reference_data(db)
        if settings.seed_demo_data:
            seed_demo_announcements(db)
        else:
            db.commit()
    finally:
        db.close()

    stop_event = threading.Event()

    def _handle_signal(signum, _frame) -> None:
        logger.info("Kapatma sinyali (%s) alındı, zamanlayıcı durduruluyor...", signum)
        stop_event.set()

    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    start_scheduler()
    logger.info(
        "KPSS arka plan worker başlatıldı (tarama aralığı: %d dk).",
        settings.scheduler_interval_minutes,
    )
    try:
        while not stop_event.is_set():
            stop_event.wait(timeout=2.0)
    finally:
        stop_scheduler()
        logger.info("KPSS worker temiz şekilde kapatıldı.")


if __name__ == "__main__":
    main()

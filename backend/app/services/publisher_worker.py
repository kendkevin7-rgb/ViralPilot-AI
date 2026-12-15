"""In-process publishing worker.

The modular monolith runs one background thread that polls for due publishing
jobs. It claims jobs with a conditional status transition so a second process
cannot publish the same job concurrently. When the platform moves to multiple
replicas, replace this loop with the Celery/Redis worker documented in the
roadmap; the service functions are already worker-agnostic.
"""

import logging
import threading

from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.services.notification_service import notify_upcoming
from app.services.publishing_service import process_due_jobs, recover_stale_jobs

logger = logging.getLogger("viralpilot.publisher_worker")


class PublisherWorker:
    def __init__(self, session_factory: sessionmaker = SessionLocal, interval: int = 15) -> None:
        self._session_factory = session_factory
        self._interval = interval
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._thread = threading.Thread(
            target=self._run, name="viralpilot-publisher", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=5)
            self._thread = None

    def _run(self) -> None:
        logger.info("publisher.worker.started interval_seconds=%s", self._interval)
        try:
            with self._session_factory() as db:
                recover_stale_jobs(db)
        except Exception:
            logger.exception("publisher.worker.recovery_failed")
        while not self._stop_event.is_set():
            try:
                with self._session_factory() as db:
                    summary = process_due_jobs(db)
                    upcoming = notify_upcoming(db)
                    if upcoming:
                        db.commit()
                if summary["processed"]:
                    logger.info("publisher.worker.batch %s", summary)
            except Exception:
                logger.exception("publisher.worker.loop_failed")
            self._stop_event.wait(self._interval)
        logger.info("publisher.worker.stopped")


_worker: PublisherWorker | None = None


def start_worker() -> PublisherWorker | None:
    global _worker
    settings = get_settings()
    if settings.environment == "testing" or not settings.publisher_worker_enabled:
        return None
    if _worker is None:
        _worker = PublisherWorker(interval=settings.publisher_poll_seconds)
        _worker.start()
    return _worker


def stop_worker() -> None:
    global _worker
    if _worker is not None:
        _worker.stop()
        _worker = None


__all__ = ["PublisherWorker", "start_worker", "stop_worker"]

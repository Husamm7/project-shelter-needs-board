import logging
import os
import threading
from datetime import datetime, timezone

from database.database import SessionLocal
from assignment_service.models import OutboxEvent
from assignment_service.rabbitmq_publisher import publish_message

logger = logging.getLogger(__name__)


def publish_one_pending_event() -> tuple[bool, int]:
    """Publish one outbox event. Returns (published, retry_attempt_count)."""
    db = SessionLocal()
    event_id = None

    try:
        event = (
            db.query(OutboxEvent)
            .filter(OutboxEvent.published_at.is_(None))
            .order_by(OutboxEvent.event_id.asc())
            .with_for_update(skip_locked=True)
            .first()
        )

        if event is None:
            db.rollback()
            return False, 0

        event_id = event.event_id
        message = dict(event.payload)
        publish_message(message)

        event.attempts = (event.attempts or 0) + 1
        event.published_at = datetime.now(timezone.utc)
        event.last_error = None
        db.commit()
        return True, 0

    except Exception as exc:
        db.rollback()
        attempts = 1

        if event_id is not None:
            retry_db = SessionLocal()
            try:
                failed_event = (
                    retry_db.query(OutboxEvent)
                    .filter(OutboxEvent.event_id == event_id)
                    .first()
                )
                if failed_event is not None:
                    failed_event.attempts = (failed_event.attempts or 0) + 1
                    failed_event.last_error = str(exc)[:1000]
                    attempts = failed_event.attempts
                    retry_db.commit()
            except Exception:
                retry_db.rollback()
                logger.exception("Could not record outbox publishing failure")
            finally:
                retry_db.close()

        logger.warning("Outbox event %s will be retried: %s", event_id, exc)
        return False, attempts

    finally:
        db.close()


def run_outbox_worker(stop_event: threading.Event) -> None:
    """Retry pending events with a small exponential backoff."""
    while not stop_event.is_set():
        published, attempts = publish_one_pending_event()

        if published:
            continue

        delay = 2 if attempts == 0 else min(2 ** min(attempts, 5), 30)
        stop_event.wait(delay)

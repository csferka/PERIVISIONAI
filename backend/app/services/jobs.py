"""Background job hand-off to the Redis queue (design §10: only OCR, LLM and push go there).

Callers enqueue only after their transaction commits, so a worker never sees a row that
was rolled back. Enqueue failures are logged and swallowed: the report / checkup is already
saved, and the doctor's inbox (which polls the database) does not depend on the queue.
"""

import logging
import uuid
from datetime import timedelta
from functools import cache

import redis
from rq import Queue, Retry

from app.core.config import get_settings

logger = logging.getLogger(__name__)

# job name -> dotted path of the worker function
JOBS = {
    "llm_explain": "app.workers.tasks.llm_explain",
    "ocr_document": "app.workers.tasks.ocr_document",
    "push_doctor": "app.workers.tasks.push_doctor",
    "push_mother_advice": "app.workers.tasks.push_mother_advice",
    "push_mother_notification": "app.workers.tasks.push_mother_notification",
    "red_alert_reminder": "app.workers.tasks.red_alert_reminder",
}
DELAYED = {"red_alert_reminder"}  # runs after settings.red_reminder_minutes


@cache
def queue() -> Queue:
    settings = get_settings()
    connection = redis.Redis.from_url(
        settings.redis_url, socket_connect_timeout=1, socket_timeout=2
    )
    return Queue(settings.queue_name, connection=connection)


def enqueue(job: str, **ids: uuid.UUID) -> None:
    args = [str(v) for v in ids.values()]
    log = {"job": job, **{k: str(v) for k, v in ids.items()}}
    try:
        if job in DELAYED:
            delay = timedelta(minutes=get_settings().red_reminder_minutes)
            queue().enqueue_in(delay, JOBS[job], *args)
        else:
            queue().enqueue(JOBS[job], *args, retry=Retry(max=3, interval=[10, 30, 60]))
    except redis.RedisError:
        logger.warning("job_enqueue_failed", extra=log)
        return
    logger.info("job_enqueued", extra=log)

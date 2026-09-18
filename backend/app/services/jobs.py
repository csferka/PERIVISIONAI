"""Background job hand-off (design §10: only OCR, LLM and push go to the queue).

Placeholder until the worker task: jobs are logged, not executed. Callers enqueue only
after their transaction commits, so a worker never sees a row that was rolled back.
"""

import logging
import uuid

logger = logging.getLogger(__name__)


def enqueue(job: str, **ids: uuid.UUID) -> None:
    logger.info("job_enqueued", extra={"job": job, **{k: str(v) for k, v in ids.items()}})

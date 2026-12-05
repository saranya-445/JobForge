import time

import redis

REDIS_URL = "redis://localhost:6379/0"
QUEUE_KEY = "jobs:pending"
SCHEDULED_KEY = "jobs:scheduled"

redis_client = redis.Redis.from_url(
    REDIS_URL,
    decode_responses=True,
    socket_timeout=30,
    socket_connect_timeout=5,
)


def enqueue(job_id: str) -> None:
    """Put a job id on the ticket rail."""
    redis_client.lpush(QUEUE_KEY, job_id)


def dequeue(timeout: int = 5) -> str | None:
    """Wait up to `timeout` seconds for a job id. Returns None if nothing arrives."""
    item = redis_client.brpop(QUEUE_KEY, timeout=timeout)
    if item is None:
        return None
    _, job_id = item
    return job_id


def schedule(job_id: str, delay_seconds: float) -> None:
    """Run this job again after a delay."""
    redis_client.zadd(SCHEDULED_KEY, {job_id: time.time() + delay_seconds})


def promote_due_jobs() -> None:
    """Move jobs whose wait is over from the scheduled set to the main queue."""
    due = redis_client.zrangebyscore(SCHEDULED_KEY, 0, time.time())
    for job_id in due:
        # zrem returns 1 only for the one worker that removed it,
        # so two workers can never both promote the same job
        if redis_client.zrem(SCHEDULED_KEY, job_id) == 1:
            enqueue(job_id)
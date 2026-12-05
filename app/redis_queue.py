import redis

REDIS_URL = "redis://localhost:6379/0"
QUEUE_KEY = "jobs:pending"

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
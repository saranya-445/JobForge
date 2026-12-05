from app.database import SessionLocal
from app.models import Job
from app.redis_queue import dequeue, promote_due_jobs, schedule
from app.tasks import TASKS


def process(job_id: str) -> None:
    db = SessionLocal()
    try:
        job = db.get(Job, job_id)
        if job is None:
            return

        job.status = "running"
        job.attempts += 1
        db.commit()

        retry_delay = None
        try:
            task = TASKS.get(job.task_type)
            if task is None:
                raise ValueError(f"Unknown task type: {job.task_type}")
            job.result = task(job.payload)
            job.status = "succeeded"
            job.error = None
        except Exception as exc:
            job.error = str(exc)
            if job.attempts < job.max_attempts:
                job.status = "retrying"
                retry_delay = 2 ** job.attempts  # 2s, then 4s, then 8s...
            else:
                job.status = "failed"
        db.commit()

        if retry_delay is not None:
            schedule(job_id, retry_delay)
            print(
                f"Job {job_id} failed (attempt {job.attempts}/{job.max_attempts}), "
                f"retrying in {retry_delay}s",
                flush=True,
            )
    finally:
        db.close()


def main() -> None:
    print("Worker started, waiting for jobs...", flush=True)
    try:
        while True:
            promote_due_jobs()
            job_id = dequeue(timeout=1)
            if job_id is None:
                continue
            print(f"Picked up job {job_id}", flush=True)
            process(job_id)
            print(f"Finished job {job_id}", flush=True)
    except KeyboardInterrupt:
        print("Worker stopped.")


if __name__ == "__main__":
    main()
from app.database import SessionLocal
from app.models import Job
from app.redis_queue import dequeue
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

        try:
            task = TASKS.get(job.task_type)
            if task is None:
                raise ValueError(f"Unknown task type: {job.task_type}")
            job.result = task(job.payload)
            job.status = "succeeded"
            job.error = None
        except Exception as exc:
            job.status = "failed"
            job.error = str(exc)
        db.commit()
    finally:
        db.close()


def main() -> None:
    print("Worker started, waiting for jobs...", flush=True)
    try:
        while True:
            job_id = dequeue(timeout=5)
            if job_id is None:
                continue
            print(f"Picked up job {job_id}", flush=True)
            process(job_id)
            print(f"Finished job {job_id}", flush=True)
    except KeyboardInterrupt:
        print("Worker stopped.")


if __name__ == "__main__":
    main()
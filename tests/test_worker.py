import pytest

from app import models, worker


@pytest.fixture
def scheduled(monkeypatch, db_session_factory):
    """Point the worker at the test database and record retry scheduling."""
    calls = []
    monkeypatch.setattr(worker, "SessionLocal", db_session_factory)
    monkeypatch.setattr(worker, "schedule", lambda job_id, delay: calls.append((job_id, delay)))
    return calls


def make_job(factory, task_type):
    db = factory()
    job = models.Job(task_type=task_type, payload={"to": "a@b.com"})
    db.add(job)
    db.commit()
    job_id = job.id
    db.close()
    return job_id


def get_job(factory, job_id):
    db = factory()
    job = db.get(models.Job, job_id)
    db.close()
    return job


def test_successful_job(db_session_factory, scheduled, monkeypatch):
    monkeypatch.setitem(worker.TASKS, "send_email", lambda p: {"sent_to": p["to"]})
    job_id = make_job(db_session_factory, "send_email")

    worker.process(job_id)

    job = get_job(db_session_factory, job_id)
    assert job.status == "succeeded"
    assert job.result == {"sent_to": "a@b.com"}
    assert job.attempts == 1
    assert scheduled == []


def test_failed_job_is_scheduled_for_retry(db_session_factory, scheduled):
    job_id = make_job(db_session_factory, "always_fails")

    worker.process(job_id)

    job = get_job(db_session_factory, job_id)
    assert job.status == "retrying"
    assert job.attempts == 1
    assert job.error == "this task always fails"
    assert scheduled == [(job_id, 2)]


def test_backoff_doubles_each_attempt(db_session_factory, scheduled):
    job_id = make_job(db_session_factory, "always_fails")

    worker.process(job_id)
    worker.process(job_id)

    assert scheduled == [(job_id, 2), (job_id, 4)]


def test_job_fails_permanently_after_max_attempts(db_session_factory, scheduled):
    job_id = make_job(db_session_factory, "always_fails")

    for _ in range(3):
        worker.process(job_id)

    job = get_job(db_session_factory, job_id)
    assert job.status == "failed"
    assert job.attempts == 3
    assert len(scheduled) == 2  # no retry scheduled after the last attempt


def test_unknown_task_type_is_recorded_as_an_error(db_session_factory, scheduled):
    job_id = make_job(db_session_factory, "does_not_exist")

    worker.process(job_id)

    job = get_job(db_session_factory, job_id)
    assert "Unknown task type" in job.error


def test_missing_job_is_ignored(db_session_factory, scheduled):
    worker.process("no-such-job")  # should not raise
    assert scheduled == []
import pytest
from fastapi.testclient import TestClient

from app import main
from app.database import get_db


@pytest.fixture
def client(db_session_factory, monkeypatch):
    enqueued = []
    monkeypatch.setattr(main, "enqueue", enqueued.append)  # don't touch real Redis

    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    main.app.dependency_overrides[get_db] = override_get_db
    test_client = TestClient(main.app)
    test_client.enqueued = enqueued
    yield test_client
    main.app.dependency_overrides.clear()


JOB = {"task_type": "send_email", "payload": {"to": "a@b.com"}}


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_job_is_pending_and_gets_enqueued(client):
    response = client.post("/jobs", json=JOB)
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "pending"
    assert body["attempts"] == 0
    assert client.enqueued == [body["id"]]


def test_get_job_returns_what_was_created(client):
    created = client.post("/jobs", json=JOB).json()
    fetched = client.get(f"/jobs/{created['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == created["id"]


def test_get_missing_job_returns_404(client):
    assert client.get("/jobs/does-not-exist").status_code == 404


def test_create_job_without_task_type_is_rejected(client):
    assert client.post("/jobs", json={}).status_code == 422
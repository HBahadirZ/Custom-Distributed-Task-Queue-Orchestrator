"""Tests for FastAPI orchestrator endpoints."""

import pytest
from fastapi.testclient import TestClient

from orchestrator.main import app
from queue_engine.broker import Broker, TaskStatus


@pytest.fixture
def api_client(fake_redis):
    test_broker = Broker(redis_url="redis://localhost")
    test_broker._redis = fake_redis

    import orchestrator.main as main_module

    main_module.broker = test_broker
    with TestClient(app) as client:
        yield client
    main_module.broker = None


def test_health(api_client):
    response = api_client.get("/health")
    assert response.status_code == 200
    assert response.json()["redis"] == "connected"


def test_submit_returns_202(api_client):
    response = api_client.post(
        "/tasks/submit",
        json={
            "task_path": "queue_engine.tasks.crunch_dataset",
            "args": [],
            "kwargs": {"csv_path": "/data/a.csv", "output_path": "/data/out.json"},
        },
    )
    assert response.status_code == 202
    body = response.json()
    assert "task_id" in body
    assert body["status"] == TaskStatus.PENDING


def test_submit_rejects_non_whitelisted_path(api_client):
    response = api_client.post(
        "/tasks/submit",
        json={"task_path": "os.system", "args": ["rm -rf /"], "kwargs": {}},
    )
    assert response.status_code == 400


def test_get_task_after_submit(api_client):
    submit = api_client.post(
        "/tasks/submit",
        json={
            "task_path": "queue_engine.tasks.resize_image",
            "kwargs": {},
        },
    )
    task_id = submit.json()["task_id"]
    get_resp = api_client.get(f"/tasks/{task_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["task_id"] == task_id
    assert get_resp.json()["status"] == TaskStatus.PENDING


def test_get_unknown_task_404(api_client):
    response = api_client.get("/tasks/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404

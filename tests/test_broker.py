"""Tests for Redis broker queue and state operations."""

from queue_engine.broker import TaskStatus


def test_enqueue_dequeue_fifo_order(broker):
    broker.enqueue({"task_id": "1", "task_path": "queue_engine.tasks.crunch_dataset"})
    broker.enqueue({"task_id": "2", "task_path": "queue_engine.tasks.resize_image"})

    first = broker.dequeue(timeout=1)
    second = broker.dequeue(timeout=1)

    assert first["task_id"] == "1"
    assert second["task_id"] == "2"


def test_task_lifecycle(broker):
    task_id = "abc-123"
    payload = {
        "task_id": task_id,
        "task_path": "queue_engine.tasks.crunch_dataset",
        "args": [],
        "kwargs": {"csv_path": "/tmp/a.csv"},
    }
    broker.create_task_record(task_id, payload)
    record = broker.get_task(task_id)
    assert record["status"] == TaskStatus.PENDING

    broker.update_status(task_id, TaskStatus.STARTED)
    assert broker.get_task(task_id)["status"] == TaskStatus.STARTED
    assert broker.get_task(task_id)["started_at"]

    broker.update_status(task_id, TaskStatus.SUCCESS, result={"ok": True})
    final = broker.get_task(task_id)
    assert final["status"] == TaskStatus.SUCCESS
    assert final["result"] == {"ok": True}
    assert final["finished_at"]


def test_failure_stores_traceback(broker):
    task_id = "fail-1"
    broker.create_task_record(task_id, {"task_id": task_id, "task_path": "x"})
    broker.update_status(
        task_id,
        TaskStatus.FAILURE,
        error="boom",
        traceback="Traceback...\nRuntimeError: boom",
    )
    record = broker.get_task(task_id)
    assert record["status"] == TaskStatus.FAILURE
    assert record["error"] == "boom"
    assert "RuntimeError" in record["traceback"]


def test_get_missing_task_returns_none(broker):
    assert broker.get_task("nonexistent") is None

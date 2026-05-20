"""Fault tolerance: failed tasks do not break subsequent processing."""

from queue_engine.broker import TaskStatus
from queue_engine.worker import execute_task_payload


def test_failing_task_records_failure_and_next_succeeds(broker, sample_paths):
    fail_payload = {
        "task_id": "fail-1",
        "task_path": "queue_engine.tasks.fail_on_purpose",
        "args": [],
        "kwargs": {"message": "demo crash"},
    }
    broker.create_task_record(fail_payload["task_id"], fail_payload)
    execute_task_payload(broker, fail_payload)

    fail_record = broker.get_task("fail-1")
    assert fail_record["status"] == TaskStatus.FAILURE
    assert fail_record["error"]
    assert "RuntimeError" in fail_record["traceback"]

    ok_payload = {
        "task_id": "ok-1",
        "task_path": "queue_engine.tasks.crunch_dataset",
        "args": [],
        "kwargs": {
            "csv_path": str(sample_paths["csv"]),
            "output_path": str(sample_paths["out"] / "after_fail.json"),
        },
    }
    broker.create_task_record(ok_payload["task_id"], ok_payload)
    execute_task_payload(broker, ok_payload)

    ok_record = broker.get_task("ok-1")
    assert ok_record["status"] == TaskStatus.SUCCESS


def test_rejects_disallowed_task_path(broker):
    payload = {
        "task_id": "bad-1",
        "task_path": "subprocess.call",
        "args": [],
        "kwargs": {},
    }
    broker.create_task_record(payload["task_id"], payload)
    execute_task_payload(broker, payload)
    record = broker.get_task("bad-1")
    assert record["status"] == TaskStatus.FAILURE
    assert "not allowed" in record["error"].lower()

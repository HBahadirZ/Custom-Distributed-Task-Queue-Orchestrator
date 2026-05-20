"""End-to-end worker execution against real task functions."""

from queue_engine.broker import TaskStatus
from queue_engine.worker import execute_task_payload


def test_resize_image_task(broker, sample_paths):
    out = sample_paths["out"] / "resized.jpg"
    payload = {
        "task_id": "resize-1",
        "task_path": "queue_engine.tasks.resize_image",
        "args": [],
        "kwargs": {
            "input_path": str(sample_paths["image"]),
            "output_path": str(out),
            "max_side": 200,
        },
    }
    broker.create_task_record(payload["task_id"], payload)
    execute_task_payload(broker, payload)

    record = broker.get_task("resize-1")
    assert record["status"] == TaskStatus.SUCCESS
    assert out.exists()
    assert record["result"]["output_bytes"] > 0


def test_crunch_dataset_task(broker, sample_paths):
    out = sample_paths["out"] / "summary.json"
    payload = {
        "task_id": "crunch-1",
        "task_path": "queue_engine.tasks.crunch_dataset",
        "args": [],
        "kwargs": {
            "csv_path": str(sample_paths["csv"]),
            "output_path": str(out),
        },
    }
    broker.create_task_record(payload["task_id"], payload)
    execute_task_payload(broker, payload)

    record = broker.get_task("crunch-1")
    assert record["status"] == TaskStatus.SUCCESS
    assert out.exists()
    assert record["result"]["row_count"] == 3


def test_pdf_report_task(broker, sample_paths):
    out = sample_paths["out"] / "report.pdf"
    payload = {
        "task_id": "pdf-1",
        "task_path": "queue_engine.tasks.generate_pdf_report",
        "args": [],
        "kwargs": {
            "csv_path": str(sample_paths["csv"]),
            "output_path": str(out),
        },
    }
    broker.create_task_record(payload["task_id"], payload)
    execute_task_payload(broker, payload)

    record = broker.get_task("pdf-1")
    assert record["status"] == TaskStatus.SUCCESS
    assert out.exists()
    assert record["result"]["pdf_bytes"] > 0

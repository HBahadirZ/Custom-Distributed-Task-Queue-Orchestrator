"""Submit example tasks against the orchestrator API."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import httpx

ORCHESTRATOR_URL = os.environ.get("ORCHESTRATOR_URL", "http://localhost:8000")
DATA_ROOT = Path(os.environ.get("DATA_ROOT", "/workspace/data"))


def submit_and_poll(client: httpx.Client, task_path: str, kwargs: dict) -> dict:
    response = client.post(
        f"{ORCHESTRATOR_URL}/tasks/submit",
        json={"task_path": task_path, "args": [], "kwargs": kwargs},
        timeout=30.0,
    )
    response.raise_for_status()
    task_id = response.json()["task_id"]
    print(f"Submitted {task_path} -> task_id={task_id}")

    for _ in range(60):
        status_resp = client.get(f"{ORCHESTRATOR_URL}/tasks/{task_id}", timeout=30.0)
        status_resp.raise_for_status()
        record = status_resp.json()
        status = record["status"]
        if status in ("SUCCESS", "FAILURE"):
            print(f"  status={status}")
            if status == "SUCCESS":
                print(f"  result={record.get('result')}")
            else:
                print(f"  error={record.get('error')}")
            return record
        time.sleep(1)

    raise TimeoutError(f"Task {task_id} did not complete in time")


def main() -> None:
    samples = DATA_ROOT / "samples"
    out = DATA_ROOT / "out"
    out.mkdir(parents=True, exist_ok=True)

    examples = [
        (
            "queue_engine.tasks.resize_image",
            {
                "input_path": str(samples / "photo.png"),
                "output_path": str(out / "photo_resized.jpg"),
                "max_side": 800,
            },
        ),
        (
            "queue_engine.tasks.generate_pdf_report",
            {
                "csv_path": str(samples / "sales.csv"),
                "output_path": str(out / "sales_report.pdf"),
                "title": "Regional Sales Report",
            },
        ),
        (
            "queue_engine.tasks.crunch_dataset",
            {
                "csv_path": str(samples / "sales.csv"),
                "output_path": str(out / "sales_summary.json"),
            },
        ),
    ]

    with httpx.Client() as client:
        health = client.get(f"{ORCHESTRATOR_URL}/health", timeout=10.0)
        health.raise_for_status()
        print(f"Orchestrator healthy: {health.json()}")

        for task_path, kwargs in examples:
            submit_and_poll(client, task_path, kwargs)

    print("All example tasks finished.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except httpx.HTTPError as exc:
        print(f"HTTP error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc

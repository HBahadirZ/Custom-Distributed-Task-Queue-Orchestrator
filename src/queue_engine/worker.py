"""Isolated worker process execution loop."""

from __future__ import annotations

import importlib
import traceback
from multiprocessing.synchronize import Event
from typing import Any

from queue_engine.broker import Broker, TaskStatus
from queue_engine.tasks import is_task_path_allowed


def resolve_task_callable(task_path: str):
    if not is_task_path_allowed(task_path):
        raise ValueError(f"Task path not allowed: {task_path}")
    module_path, function_name = task_path.rsplit(".", 1)
    module = importlib.import_module(module_path)
    fn = getattr(module, function_name, None)
    if fn is None or not callable(fn):
        raise ValueError(f"Callable not found: {task_path}")
    return fn


def execute_task_payload(
    broker: Broker,
    payload: dict[str, Any],
    shutdown_event: Event | None = None,
) -> bool:
    """
    Process a single task payload. Returns False if shutdown was requested
    before processing; True after attempt (success or failure).
    """
    if shutdown_event and shutdown_event.is_set():
        return False

    task_id = payload["task_id"]
    task_path = payload["task_path"]
    args = payload.get("args", [])
    kwargs = payload.get("kwargs", {})

    broker.update_status(task_id, TaskStatus.STARTED)

    try:
        fn = resolve_task_callable(task_path)
        result = fn(*args, **kwargs)
        if not isinstance(result, (dict, list, str, int, float, bool)) and result is not None:
            result = str(result)
        broker.update_status(task_id, TaskStatus.SUCCESS, result=result)
    except Exception as exc:
        broker.update_status(
            task_id,
            TaskStatus.FAILURE,
            error=str(exc),
            traceback=traceback.format_exc(),
        )
    return True


def run_worker(
    redis_url: str,
    queue_key: str,
    task_key_prefix: str,
    broker_timeout: int,
    shutdown_event: Event | None = None,
) -> None:
    """Blocking worker loop: BRPOP tasks until shutdown."""
    broker = Broker(
        redis_url=redis_url,
        queue_key=queue_key,
        task_key_prefix=task_key_prefix,
    )
    try:
        while not (shutdown_event and shutdown_event.is_set()):
            timeout = broker_timeout if shutdown_event else 0
            payload = broker.dequeue(timeout=timeout)
            if payload is None:
                if shutdown_event and shutdown_event.is_set():
                    break
                continue
            execute_task_payload(broker, payload, shutdown_event)
    finally:
        broker.close()


def run_worker_entry(
    redis_url: str,
    queue_key: str,
    task_key_prefix: str,
    broker_timeout: int,
    shutdown_event: Event | None = None,
) -> None:
    """Entry point for multiprocessing workers."""
    run_worker(redis_url, queue_key, task_key_prefix, broker_timeout, shutdown_event)

"""Low-level Redis abstraction for queue operations and task state."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from enum import Enum
from typing import Any

import redis


class TaskStatus(str, Enum):
    PENDING = "PENDING"
    STARTED = "STARTED"
    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class Broker:
    """Redis-backed FIFO queue and per-task state hashes."""

    def __init__(
        self,
        redis_url: str = "redis://localhost:6379/0",
        queue_key: str = "task_queue",
        task_key_prefix: str = "task:",
        decode_responses: bool = True,
    ) -> None:
        self._redis = redis.from_url(redis_url, decode_responses=decode_responses)
        self.queue_key = queue_key
        self.task_key_prefix = task_key_prefix

    def _task_key(self, task_id: str) -> str:
        return f"{self.task_key_prefix}{task_id}"

    def ping(self) -> bool:
        return bool(self._redis.ping())

    def enqueue(self, payload: dict[str, Any]) -> None:
        self._redis.lpush(self.queue_key, json.dumps(payload))

    def dequeue(self, timeout: int = 0) -> dict[str, Any] | None:
        result = self._redis.brpop(self.queue_key, timeout=timeout)
        if result is None:
            return None
        _, raw = result
        return json.loads(raw)

    def create_task_record(self, task_id: str, payload: dict[str, Any]) -> None:
        key = self._task_key(task_id)
        self._redis.hset(
            key,
            mapping={
                "task_id": task_id,
                "status": TaskStatus.PENDING,
                "task_path": payload.get("task_path", ""),
                "args": json.dumps(payload.get("args", [])),
                "kwargs": json.dumps(payload.get("kwargs", {})),
                "result": "",
                "error": "",
                "traceback": "",
                "created_at": _utc_now_iso(),
                "started_at": "",
                "finished_at": "",
            },
        )

    def update_status(
        self,
        task_id: str,
        status: TaskStatus,
        *,
        result: Any = None,
        error: str = "",
        traceback: str = "",
    ) -> None:
        key = self._task_key(task_id)
        mapping: dict[str, str] = {"status": status}
        if status == TaskStatus.STARTED:
            mapping["started_at"] = _utc_now_iso()
        if status in (TaskStatus.SUCCESS, TaskStatus.FAILURE):
            mapping["finished_at"] = _utc_now_iso()
        if result is not None:
            mapping["result"] = json.dumps(result) if not isinstance(result, str) else result
        if error:
            mapping["error"] = error
        if traceback:
            mapping["traceback"] = traceback
        self._redis.hset(key, mapping=mapping)

    def get_task(self, task_id: str) -> dict[str, Any] | None:
        key = self._task_key(task_id)
        data = self._redis.hgetall(key)
        if not data:
            return None
        return self._deserialize_task_record(data)

    @staticmethod
    def _deserialize_task_record(data: dict[str, str]) -> dict[str, Any]:
        record: dict[str, Any] = dict(data)
        for field in ("args", "kwargs", "result"):
            raw = record.get(field) or ""
            if raw:
                try:
                    record[field] = json.loads(raw)
                except json.JSONDecodeError:
                    record[field] = raw
            else:
                record[field] = [] if field == "args" else {} if field == "kwargs" else None
        return record

    def close(self) -> None:
        self._redis.close()

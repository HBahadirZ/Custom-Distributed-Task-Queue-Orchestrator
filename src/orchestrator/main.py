"""FastAPI orchestrator: submit tasks and poll status."""

from __future__ import annotations

import uuid
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, status

from orchestrator.schemas import (
    HealthResponse,
    TaskRecordResponse,
    TaskSubmitRequest,
    TaskSubmitResponse,
)
from orchestrator.settings import settings
from queue_engine.broker import Broker, TaskStatus
from queue_engine.tasks import is_task_path_allowed

broker: Broker | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    del app
    global broker
    broker = Broker(
        redis_url=settings.redis_url,
        queue_key=settings.queue_key,
        task_key_prefix=settings.task_key_prefix,
    )
    yield
    if broker is not None:
        broker.close()
        broker = None


app = FastAPI(
    title="Distributed Task Queue",
    description="Submit background tasks to a Redis-backed worker pool.",
    version="1.0.0",
    lifespan=lifespan,
)


def _get_broker() -> Broker:
    if broker is None:
        raise HTTPException(status_code=503, detail="Broker not initialized")
    return broker


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    b = _get_broker()
    try:
        ok = b.ping()
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return HealthResponse(
        status="ok" if ok else "degraded",
        redis="connected" if ok else "unreachable",
    )


@app.post(
    "/tasks/submit",
    response_model=TaskSubmitResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def submit_task(body: TaskSubmitRequest) -> TaskSubmitResponse:
    if not is_task_path_allowed(body.task_path):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Task path not allowed: {body.task_path}. "
            "Only queue_engine.tasks.* functions are permitted.",
        )

    task_id = str(uuid.uuid4())
    payload: dict[str, Any] = {
        "task_id": task_id,
        "task_path": body.task_path,
        "args": body.args,
        "kwargs": body.kwargs,
    }

    b = _get_broker()
    b.create_task_record(task_id, payload)
    b.enqueue(payload)

    return TaskSubmitResponse(task_id=task_id, status=TaskStatus.PENDING)


@app.get("/tasks/{task_id}", response_model=TaskRecordResponse)
def get_task(task_id: str) -> TaskRecordResponse:
    b = _get_broker()
    record = b.get_task(task_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Task not found: {task_id}")
    return TaskRecordResponse(**record)

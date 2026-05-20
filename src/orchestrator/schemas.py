"""Pydantic models for API request and response bodies."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class TaskSubmitRequest(BaseModel):
    task_path: str = Field(
        ...,
        examples=["queue_engine.tasks.resize_image"],
        description="Dotted path to module.function (whitelist enforced).",
    )
    args: list[Any] = Field(default_factory=list)
    kwargs: dict[str, Any] = Field(default_factory=dict)


class TaskSubmitResponse(BaseModel):
    task_id: str
    status: str


class TaskRecordResponse(BaseModel):
    task_id: str
    status: str
    task_path: str
    args: list[Any] = Field(default_factory=list)
    kwargs: dict[str, Any] = Field(default_factory=dict)
    result: Any = None
    error: str = ""
    traceback: str = ""
    created_at: str = ""
    started_at: str = ""
    finished_at: str = ""


class HealthResponse(BaseModel):
    status: str
    redis: str

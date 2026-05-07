from datetime import datetime
from enum import Enum
from typing import Any
from pydantic import BaseModel

class TaskStatus(str, Enum):
    PENDING  = "pending"
    RUNNING  = "running"
    DONE     = "done"
    FAILED   = "failed"

# Allowed forward transitions. Anything not listed is rejected.
ALLOWED_TRANSITIONS: dict[TaskStatus, set[TaskStatus]] = {
    TaskStatus.PENDING: {TaskStatus.RUNNING, TaskStatus.FAILED},
    TaskStatus.RUNNING: {TaskStatus.DONE, TaskStatus.FAILED},
    TaskStatus.DONE:    set(),
    TaskStatus.FAILED:  set(),
}

class SubmitRequest(BaseModel):
    user: str
    output_dir: str = "outputs"

class TaskResponse(BaseModel):
    task_id:     str
    status:      TaskStatus
    result:      dict[str, Any] | None = None
    error:       str | None = None
    elapsed_s:   float | None = None
    created_at:  datetime | None = None
    updated_at:  datetime | None = None
    finished_at: datetime | None = None
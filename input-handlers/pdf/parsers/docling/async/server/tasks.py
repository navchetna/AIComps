import logging
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from server.models import ALLOWED_TRANSITIONS, TaskStatus

logger = logging.getLogger(__name__)


def _now() -> datetime:
    return datetime.now(timezone.utc)


class InvalidTransition(RuntimeError):
    """Raised when trying to move a task to a disallowed status."""


@dataclass
class Task:
    id:            str
    user:          str
    pdf_path:      str
    output_dir:    str
    original_name: str
    status:      TaskStatus = TaskStatus.PENDING
    result:      dict[str, Any] | None = None
    error:       str | None = None
    created_at:  datetime = field(default_factory=_now)
    updated_at:  datetime = field(default_factory=_now)
    finished_at: datetime | None = None


class TaskStore:
    """In-memory store. Thread-safe; enforces status invariants."""

    def __init__(self) -> None:
        self._tasks: dict[str, Task] = {}
        self._lock = threading.RLock()

    # ── create ────────────────────────────────────────────────────────
    def create(self, user: str, pdf_path: str, output_dir: str, original_name: str) -> Task:
        task = Task(
            id=str(uuid.uuid4()),
            user=user,
            pdf_path=pdf_path,
            output_dir=output_dir,
            original_name=original_name,
        )
        with self._lock:
            self._tasks[task.id] = task
        return task

    # ── read ──────────────────────────────────────────────────────────
    def get(self, task_id: str) -> Task | None:
        with self._lock:
            return self._tasks.get(task_id)

    # ── transitions ───────────────────────────────────────────────────
    def _transition(
        self,
        task_id: str,
        new_status: TaskStatus,
        *,
        result: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> Task:
        with self._lock:
            task = self._tasks.get(task_id)
            if task is None:
                raise KeyError(task_id)

            allowed = ALLOWED_TRANSITIONS[task.status]
            if new_status not in allowed:
                raise InvalidTransition(
                    f"Task {task_id}: {task.status.value} -> {new_status.value} "
                    f"not allowed (allowed: {[s.value for s in allowed]})"
                )

            # Enforce field invariants per status.
            if new_status is TaskStatus.DONE:
                if result is None:
                    raise ValueError("DONE requires a result payload")
                if error is not None:
                    raise ValueError("DONE cannot carry an error")
                task.result = result
                task.error = None
                task.finished_at = _now()
            elif new_status is TaskStatus.FAILED:
                if not error:
                    raise ValueError("FAILED requires a non-empty error message")
                task.error = error
                task.result = None
                task.finished_at = _now()
            elif new_status is TaskStatus.RUNNING:
                # Clear stale fields defensively (should already be empty).
                task.result = None
                task.error = None

            task.status = new_status
            task.updated_at = _now()
            return task

    def mark_running(self, task_id: str) -> Task:
        return self._transition(task_id, TaskStatus.RUNNING)

    def mark_done(self, task_id: str, result: dict[str, Any]) -> Task:
        return self._transition(task_id, TaskStatus.DONE, result=result)

    def mark_failed(self, task_id: str, error: str) -> Task:
        return self._transition(task_id, TaskStatus.FAILED, error=error or "unknown error")


# Singleton shared across the app
store = TaskStore()

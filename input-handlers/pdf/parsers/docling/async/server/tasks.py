"""SQLite-backed task store. Same public API as the previous in-memory version.

State is persisted to ``tasks.db`` (path configurable via the
``TASKS_DB_PATH`` env var). Status invariants are enforced in Python; SQLite
is just durable storage. A single connection is reused across threads,
guarded by an RLock because the worker pool calls into the store from
multiple threads.
"""

from __future__ import annotations

import json
import logging
import os
import sqlite3
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from server.models import ALLOWED_TRANSITIONS, TaskStatus

logger = logging.getLogger(__name__)

DB_PATH = os.environ.get("TASKS_DB_PATH", "tasks.db")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt else None


def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value)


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


_SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id            TEXT PRIMARY KEY,
    user          TEXT NOT NULL,
    pdf_path      TEXT NOT NULL,
    output_dir    TEXT NOT NULL,
    original_name TEXT NOT NULL,
    status        TEXT NOT NULL,
    result_json   TEXT,
    error         TEXT,
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL,
    finished_at   TEXT
);
CREATE INDEX IF NOT EXISTS idx_tasks_status      ON tasks(status);
CREATE INDEX IF NOT EXISTS idx_tasks_user_status ON tasks(user, status);
"""


def _row_to_task(row: sqlite3.Row) -> Task:
    return Task(
        id=row["id"],
        user=row["user"],
        pdf_path=row["pdf_path"],
        output_dir=row["output_dir"],
        original_name=row["original_name"],
        status=TaskStatus(row["status"]),
        result=json.loads(row["result_json"]) if row["result_json"] else None,
        error=row["error"],
        created_at=_parse_iso(row["created_at"]) or _now(),
        updated_at=_parse_iso(row["updated_at"]) or _now(),
        finished_at=_parse_iso(row["finished_at"]),
    )


class TaskStore:
    """SQLite-backed store. Thread-safe; enforces status invariants."""

    def __init__(self, db_path: str = DB_PATH) -> None:
        self._db_path = db_path
        self._lock = threading.RLock()
        # ``check_same_thread=False`` is safe because every call goes through
        # ``self._lock``. WAL mode lets readers run alongside the writer and
        # tolerates a hard crash without corrupting the DB.
        self._conn = sqlite3.connect(db_path, check_same_thread=False, isolation_level=None)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA synchronous=NORMAL")
        self._conn.execute("PRAGMA foreign_keys=ON")
        self._conn.executescript(_SCHEMA)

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
            self._conn.execute(
                """
                INSERT INTO tasks (id, user, pdf_path, output_dir, original_name,
                                   status, result_json, error,
                                   created_at, updated_at, finished_at)
                VALUES (?, ?, ?, ?, ?, ?, NULL, NULL, ?, ?, NULL)
                """,
                (task.id, task.user, task.pdf_path, task.output_dir,
                 task.original_name, task.status.value,
                 _iso(task.created_at), _iso(task.updated_at)),
            )
        return task

    # ── read ──────────────────────────────────────────────────────────
    def get(self, task_id: str) -> Task | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM tasks WHERE id = ?", (task_id,)
            ).fetchone()
        return _row_to_task(row) if row else None

    def list_by_status(self, status: TaskStatus) -> list[Task]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM tasks WHERE status = ? ORDER BY created_at",
                (status.value,),
            ).fetchall()
        return [_row_to_task(r) for r in rows]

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
            row = self._conn.execute(
                "SELECT * FROM tasks WHERE id = ?", (task_id,)
            ).fetchone()
            if row is None:
                raise KeyError(task_id)

            current = TaskStatus(row["status"])
            allowed = ALLOWED_TRANSITIONS[current]
            if new_status not in allowed:
                raise InvalidTransition(
                    f"Task {task_id}: {current.value} -> {new_status.value} "
                    f"not allowed (allowed: {[s.value for s in allowed]})"
                )

            now = _now()
            new_result_json: str | None = row["result_json"]
            new_error: str | None = row["error"]
            new_finished: str | None = row["finished_at"]

            if new_status is TaskStatus.DONE:
                if result is None:
                    raise ValueError("DONE requires a result payload")
                if error is not None:
                    raise ValueError("DONE cannot carry an error")
                new_result_json = json.dumps(result)
                new_error = None
                new_finished = _iso(now)
            elif new_status is TaskStatus.FAILED:
                if not error:
                    raise ValueError("FAILED requires a non-empty error message")
                new_error = error
                new_result_json = None
                new_finished = _iso(now)
            elif new_status is TaskStatus.RUNNING:
                new_result_json = None
                new_error = None

            self._conn.execute(
                """
                UPDATE tasks
                   SET status = ?, result_json = ?, error = ?,
                       updated_at = ?, finished_at = ?
                 WHERE id = ?
                """,
                (new_status.value, new_result_json, new_error,
                 _iso(now), new_finished, task_id),
            )

            updated = self._conn.execute(
                "SELECT * FROM tasks WHERE id = ?", (task_id,)
            ).fetchone()
        return _row_to_task(updated)

    def mark_running(self, task_id: str) -> Task:
        return self._transition(task_id, TaskStatus.RUNNING)

    def mark_done(self, task_id: str, result: dict[str, Any]) -> Task:
        return self._transition(task_id, TaskStatus.DONE, result=result)

    def mark_failed(self, task_id: str, error: str) -> Task:
        return self._transition(task_id, TaskStatus.FAILED, error=error or "unknown error")

    # ── recovery ──────────────────────────────────────────────────────
    def recover_orphans(self, reason: str = "interrupted by server restart") -> int:
        """Fail any PENDING/RUNNING tasks left behind by a previous process.

        Called once on startup. Returns the number of tasks rewritten.
        """
        with self._lock:
            now = _iso(_now())
            cursor = self._conn.execute(
                """
                UPDATE tasks
                   SET status = ?, error = ?, result_json = NULL,
                       updated_at = ?, finished_at = ?
                 WHERE status IN (?, ?)
                """,
                (TaskStatus.FAILED.value, reason, now, now,
                 TaskStatus.PENDING.value, TaskStatus.RUNNING.value),
            )
            count = cursor.rowcount or 0
        if count:
            logger.warning("Recovered %d orphaned task(s) as FAILED", count)
        return count

    # ── lifecycle ─────────────────────────────────────────────────────
    def close(self) -> None:
        with self._lock:
            self._conn.close()


# Singleton shared across the app
store = TaskStore()

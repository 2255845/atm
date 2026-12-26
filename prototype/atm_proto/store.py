"""SQLite storage: tasks plus an append-only event history, always written in one transaction."""
import json
import sqlite3
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from .models import (TRANSITIONS, EmulatorResult, Event, InvalidTransition, PauseReason, Role, Status, Task,
                     utc_text)

APPLICATION_ID = 0x41544D31  # "ATM1": recognises our own file, so another database is never altered
SCHEMA = (
    f"PRAGMA application_id = {APPLICATION_ID}",
    """CREATE TABLE tasks(
        id TEXT PRIMARY KEY, title TEXT NOT NULL, description TEXT NOT NULL, role TEXT NOT NULL,
        status TEXT NOT NULL, pause_reason TEXT, result TEXT, error TEXT,
        created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
        CHECK ((status = 'completed') = (result IS NOT NULL)),
        CHECK ((status = 'failed') = (error IS NOT NULL)),
        CHECK ((status = 'paused') = (pause_reason IS NOT NULL)))""",
    """CREATE TABLE events(
        id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL REFERENCES tasks(id), at TEXT NOT NULL,
        from_status TEXT, to_status TEXT NOT NULL, details TEXT NOT NULL)""",
    "CREATE TRIGGER events_no_update BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT, 'events are append-only'); END",
    "CREATE TRIGGER events_no_delete BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT, 'events are append-only'); END",
    # INSERT OR REPLACE removes the old row without firing the delete trigger
    """CREATE TRIGGER events_no_replace BEFORE INSERT ON events
        WHEN EXISTS (SELECT 1 FROM events WHERE id = NEW.id)
        BEGIN SELECT RAISE(ABORT, 'events are append-only'); END""",
)


class Store:
    def __init__(self, path: Path) -> None:
        """Open the prototype database at exactly this path. Its folder must already exist."""
        exists = path.exists()
        self._db = sqlite3.connect(path, isolation_level=None)
        try:
            self._db.row_factory = sqlite3.Row
            self._db.execute("PRAGMA foreign_keys = ON")
            if exists:
                if self._db.execute("PRAGMA application_id").fetchone()[0] != APPLICATION_ID:
                    raise ValueError(f"not an ATM prototype database: {path}")
            else:
                with self._transaction():
                    for statement in SCHEMA:
                        self._db.execute(statement)
        except BaseException:
            self._db.close()
            raise

    def close(self) -> None:
        self._db.close()

    @contextmanager
    def _transaction(self) -> Iterator[None]:
        self._db.execute("BEGIN IMMEDIATE")
        try:
            yield
            self._db.execute("COMMIT")
        except BaseException:
            if self._db.in_transaction:
                self._db.execute("ROLLBACK")
            raise

    def create_task(self, title: str, description: str, role: Role) -> Task:
        if not title.strip():
            raise ValueError("a task needs a title")
        task_id, now = str(uuid.uuid4()), utc_text(datetime.now(timezone.utc))
        with self._transaction():
            self._db.execute(
                "INSERT INTO tasks(id, title, description, role, status, created_at, updated_at)"
                " VALUES(?, ?, ?, ?, ?, ?, ?)",
                (task_id, title, description, role.value, Status.QUEUED.value, now, now))
            self._add_event(task_id, now, None, Status.QUEUED, {"role": role.value})
        return self.get_task(task_id)

    def start(self, task_id: str, details: dict[str, object]) -> Task:
        return self._change(task_id, Status.RUNNING, details)

    def pause(self, task_id: str, reason: PauseReason, details: dict[str, object] | None = None) -> Task:
        return self._change(task_id, Status.PAUSED, {"reason": reason.value, **(details or {})}, pause_reason=reason)

    def requeue(self, task_id: str) -> Task:
        return self._change(task_id, Status.QUEUED, {})

    def cancel(self, task_id: str) -> Task:
        return self._change(task_id, Status.CANCELLED, {})

    def finish(self, task_id: str, outcome: EmulatorResult) -> Task:
        """The only way to complete or fail a task; the emulator outcome decides which."""
        if outcome.success:
            return self._change(task_id, Status.COMPLETED, {"result": outcome.text}, result=outcome.text)
        return self._change(task_id, Status.FAILED, {"error": outcome.text}, error=outcome.text)

    def _change(self, task_id: str, to: Status, details: dict[str, object], pause_reason: PauseReason | None = None,
                result: str | None = None, error: str | None = None) -> Task:
        with self._transaction():
            current = self.get_task(task_id).status
            if to not in TRANSITIONS[current]:
                raise InvalidTransition(f"{current.value} -> {to.value}")
            now = utc_text(datetime.now(timezone.utc))
            self._db.execute(
                "UPDATE tasks SET status = ?, pause_reason = ?, result = ?, error = ?, updated_at = ? WHERE id = ?",
                (to.value, pause_reason.value if pause_reason else None, result, error, now, task_id))
            self._add_event(task_id, now, current, to, details)
        return self.get_task(task_id)

    def _add_event(self, task_id: str, at: str, before: Status | None, after: Status,
                   details: dict[str, object]) -> None:
        self._db.execute(
            "INSERT INTO events(task_id, at, from_status, to_status, details) VALUES(?, ?, ?, ?, ?)",
            (task_id, at, before.value if before else None, after.value, json.dumps(details, ensure_ascii=False)))

    def get_task(self, task_id: str) -> Task:
        row = self._db.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if row is None:
            raise KeyError(task_id)
        return self._task(row)

    def tasks(self) -> list[Task]:
        return [self._task(row) for row in self._db.execute("SELECT * FROM tasks ORDER BY created_at, rowid")]

    def events(self, task_id: str) -> list[Event]:
        rows = self._db.execute("SELECT * FROM events WHERE task_id = ? ORDER BY id", (task_id,))
        return [Event(row["id"], row["task_id"], row["at"], Status(row["from_status"]) if row["from_status"] else None,
                      Status(row["to_status"]), json.loads(row["details"])) for row in rows]

    @staticmethod
    def _task(row: sqlite3.Row) -> Task:
        return Task(row["id"], row["title"], row["description"], Role(row["role"]), Status(row["status"]),
                    PauseReason(row["pause_reason"]) if row["pause_reason"] else None, row["result"], row["error"],
                    row["created_at"], row["updated_at"])

"""SQLite storage. A task change and its history event are always written in one transaction."""
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from .model import SIMULATED, TRANSITIONS, Event, InvalidTransition, Project, Status, Task

APPLICATION_ID = 0x41544D50  # "ATMP": differs from the prototype, so neither can open the other's file
SCHEMA_VERSION = 1
SCHEMA = (
    """CREATE TABLE projects(
        id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL)""",
    f"""CREATE TABLE tasks(
        id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id),
        title TEXT NOT NULL, description TEXT NOT NULL, assignee TEXT, status TEXT NOT NULL,
        result TEXT, error TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
        CHECK (status IN ({", ".join(f"'{status.value}'" for status in Status)})),
        CHECK ((status = 'created') = (assignee IS NULL)),
        CHECK ((status = 'completed') = (result IS NOT NULL)),
        CHECK ((status = 'failed') = (error IS NOT NULL)),
        CHECK (result IS NULL OR substr(result, 1, {len(SIMULATED)}) = '{SIMULATED}'))""",
    """CREATE TABLE events(
        id INTEGER PRIMARY KEY, task_id INTEGER NOT NULL REFERENCES tasks(id), at TEXT NOT NULL,
        from_status TEXT, to_status TEXT NOT NULL, note TEXT NOT NULL)""",
    "CREATE TRIGGER events_no_update BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT, 'events are append-only'); END",
    "CREATE TRIGGER events_no_delete BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT, 'events are append-only'); END",
    # INSERT OR REPLACE removes the old row without firing the delete trigger
    """CREATE TRIGGER events_no_replace BEFORE INSERT ON events
        WHEN EXISTS (SELECT 1 FROM events WHERE id = NEW.id)
        BEGIN SELECT RAISE(ABORT, 'events are append-only'); END""",
)


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


class Store:
    def __init__(self, path: Path) -> None:
        """Open the database, or create it if the file is missing or empty. Its folder must exist."""
        fresh = not path.exists() or path.stat().st_size == 0
        self._db = sqlite3.connect(path, isolation_level=None)
        try:
            self._db.row_factory = sqlite3.Row
            self._db.execute("PRAGMA foreign_keys = ON")
            if fresh:
                self._create()
            self._check(path)
        except BaseException:
            self._db.close()
            raise

    def _create(self) -> None:
        with self._transaction():
            if self._value("SELECT count(*) FROM sqlite_master"):
                return  # another window created it a moment ago
            self._db.execute(f"PRAGMA application_id = {APPLICATION_ID}")
            self._db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            for statement in SCHEMA:
                self._db.execute(statement)

    def _check(self, path: Path) -> None:
        """Refuse foreign, unknown or damaged files. Nothing is repaired."""
        if self._value("PRAGMA application_id") != APPLICATION_ID:
            raise ValueError(f"это не база ATM: {path}")
        version = self._value("PRAGMA user_version")
        if version != SCHEMA_VERSION:
            raise ValueError(f"неподдерживаемая версия базы ATM: {version}")
        found = {row[0] for row in self._db.execute("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL")}
        if found != set(SCHEMA):
            raise ValueError("структура базы ATM изменена или неполна")
        problem = self._value("PRAGMA integrity_check(1)")
        if problem != "ok" or self._db.execute("PRAGMA foreign_key_check").fetchall():
            raise ValueError(f"база ATM повреждена: {problem}")
        if self._value("""SELECT count(*) FROM tasks WHERE status IS NOT
                          (SELECT to_status FROM events WHERE task_id = tasks.id ORDER BY id DESC LIMIT 1)"""):
            raise ValueError("состояние задачи в базе ATM расходится с её историей")

    def close(self) -> None:
        self._db.close()

    def _value(self, sql: str) -> object:
        return self._db.execute(sql).fetchone()[0]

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

    def create_project(self, name: str) -> Project:
        name = " ".join(name.split())
        if not name:
            raise ValueError("введите название проекта")
        with self._transaction():
            if self._db.execute("SELECT 1 FROM projects WHERE name = ?", (name,)).fetchone():
                raise ValueError(f"проект «{name}» уже есть")
            new = self._db.execute("INSERT INTO projects(name, created_at) VALUES(?, ?)", (name, now())).lastrowid
        return Project(**self._db.execute("SELECT * FROM projects WHERE id = ?", (new,)).fetchone())

    def projects(self) -> list[Project]:
        return [Project(**row) for row in self._db.execute("SELECT * FROM projects ORDER BY id")]

    def create_task(self, project_id: int, title: str, description: str) -> Task:
        title = " ".join(title.split())
        if not title:
            raise ValueError("введите название задачи")
        moment = now()
        with self._transaction():
            new = self._db.execute(
                "INSERT INTO tasks(project_id, title, description, status, created_at, updated_at)"
                " VALUES(?, ?, ?, ?, ?, ?)",
                (project_id, title, description.strip(), Status.CREATED.value, moment, moment)).lastrowid
            self._add_event(new, moment, None, Status.CREATED, "Задача создана")
        return self.task(new)

    def change(self, task_id: int, to: Status, note: str, *, assignee: str | None = None, result: str | None = None,
               error: str | None = None) -> Task:
        """Move a task to another status and record the event. The current status is read inside the transaction."""
        with self._transaction():
            current = self.task(task_id).status
            if to not in TRANSITIONS[current]:
                raise InvalidTransition(f"переход {current.value} -> {to.value} невозможен")
            moment = now()
            self._db.execute(
                "UPDATE tasks SET status = ?, assignee = coalesce(?, assignee), result = ?, error = ?, updated_at = ?"
                " WHERE id = ?", (to.value, assignee, result, error, moment, task_id))
            self._add_event(task_id, moment, current, to, note)
        return self.task(task_id)

    def _add_event(self, task_id: int, at: str, before: Status | None, after: Status, note: str) -> None:
        self._db.execute("INSERT INTO events(task_id, at, from_status, to_status, note) VALUES(?, ?, ?, ?, ?)",
                         (task_id, at, before.value if before else None, after.value, note))

    def task(self, task_id: int) -> Task:
        row = self._db.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if row is None:
            raise LookupError(f"нет задачи {task_id}")
        return self._task(row)

    def tasks(self, project_id: int) -> list[Task]:
        return [self._task(row) for row in
                self._db.execute("SELECT * FROM tasks WHERE project_id = ? ORDER BY id", (project_id,))]

    def events(self, task_id: int) -> list[Event]:
        return [Event(row["id"], row["task_id"], row["at"], Status(row["from_status"]) if row["from_status"] else None,
                      Status(row["to_status"]), row["note"])
                for row in self._db.execute("SELECT * FROM events WHERE task_id = ? ORDER BY id", (task_id,))]

    @staticmethod
    def _task(row: sqlite3.Row) -> Task:
        return Task(**{**dict(row), "status": Status(row["status"])})

"""SQLite storage. A task change and its history event are always written in one transaction."""
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .model import SIMULATED, TRANSITIONS, Event, InvalidTransition, Project, Snapshot, Status, Task

APPLICATION_ID = 0x41544D50  # "ATMP": differs from the prototype, so neither can open the other's file
SCHEMA_VERSION = 1
SIDECARS = ("-journal", "-wal", "-shm")  # files that SQLite keeps next to a database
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


class EmptyDatabase(Exception):
    """The file exists but has no content. Only the user can decide to start a new database in it."""


def is_new(path: Path, confirmed_empty: bool) -> bool:
    """Decide before SQLite touches the path, because SQLite deletes a journal that lies next to an empty file."""
    exists = path.exists()
    if exists and path.stat().st_size:
        return False
    sidecars = [name for name in (path.name + suffix for suffix in SIDECARS) if path.with_name(name).exists()]
    if sidecars:
        raise ValueError(f"файл базы {'пуст' if exists else 'не найден'}, но рядом есть {', '.join(sidecars)}. "
                         "Новая база не создана, файлы не изменены. Сохраните их копии и проверьте, "
                         "не осталось ли в них нужных данных")
    if not exists:
        path.touch(exist_ok=False)
    elif not confirmed_empty:
        raise EmptyDatabase(str(path))
    return True


def check_history(task: Task, events: list[Event]) -> None:
    """Refuse a history that Store cannot have written.

    Event ids are numbered across the whole database, so gaps inside one task are normal. Times are not compared
    with each other, because the computer's clock may be set back.
    """
    previous = None
    for event in events:
        if previous is None:
            follows = event.from_status is None and event.to_status is Status.CREATED
        else:
            follows = event.from_status is previous.to_status and event.to_status in TRANSITIONS[previous.to_status]
        if not follows:
            before = event.from_status.value if event.from_status else "нет"
            raise damaged(task.id, event.id, f"недопустимый переход: {before} -> {event.to_status.value}")
        previous = event
    if previous is None:
        raise damaged(task.id, None, "нет ни одного события")
    if previous.to_status is not task.status:
        raise damaged(task.id, previous.id,
                      f"последнее событие {previous.to_status.value}, а задача {task.status.value}")
    if (task.created_at, task.updated_at) != (events[0].at, previous.at):
        raise damaged(task.id, previous.id, "время задачи расходится с историей")


def damaged(task_id: object, event_id: object, problem: str) -> ValueError:
    place = f"задача #{task_id}" + (f", событие #{event_id}" if event_id is not None else "")
    return ValueError(f"история в базе ATM повреждена: {place}: {problem}")


class Store:
    def __init__(self, path: Path, *, confirmed_empty: bool = False) -> None:
        """Open the database, or create it if there is no file. Its folder must exist.

        An existing empty file raises EmptyDatabase unless the user has confirmed a new database in it.
        """
        new = is_new(path, confirmed_empty)
        self._db = sqlite3.connect(path, isolation_level=None)
        try:
            self._db.row_factory = sqlite3.Row
            self._db.execute("PRAGMA foreign_keys = ON")
            if new:
                self._create()
            with self._transaction("DEFERRED"):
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
        # Writers take turns, a rollback frees its number and nothing is ever deleted, so ids run from 1 without gaps
        count, first, last = self._db.execute("SELECT count(*), min(id), max(id) FROM events").fetchone()
        if count and (first, last) != (1, count):
            raise ValueError(f"история в базе ATM повреждена: событий {count}, а их номера идут от {first} до {last}")
        histories: dict[int, list[Event]] = {}
        for row in self._db.execute("SELECT * FROM events ORDER BY id"):
            histories.setdefault(row["task_id"], []).append(self._event(row))
        for row in self._db.execute("SELECT * FROM tasks ORDER BY id"):
            check_history(self._task(row), histories.get(row["id"], []))

    def close(self) -> None:
        self._db.close()

    def _value(self, sql: str) -> object:
        return self._db.execute(sql).fetchone()[0]

    @contextmanager
    def _transaction(self, mode: str = "IMMEDIATE") -> Iterator[None]:
        """IMMEDIATE for writing. DEFERRED for reading: every read inside sees the same state of the database."""
        self._db.execute(f"BEGIN {mode}")
        try:
            yield
            self._db.execute("COMMIT")
        except BaseException:
            if self._db.in_transaction:
                self._db.execute("ROLLBACK")
            raise

    # Each writing method reads its return value before COMMIT and reads nothing after it.
    # So an exception from it means that nothing was saved, and a return means that everything was.

    def create_project(self, name: str) -> Project:
        name = " ".join(name.split())
        if not name:
            raise ValueError("введите название проекта")
        with self._transaction():
            if self._db.execute("SELECT 1 FROM projects WHERE name = ?", (name,)).fetchone():
                raise ValueError(f"проект «{name}» уже есть")
            new = self._db.execute("INSERT INTO projects(name, created_at) VALUES(?, ?)", (name, now())).lastrowid
            project = Project(**self._db.execute("SELECT * FROM projects WHERE id = ?", (new,)).fetchone())
        return project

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
            task = self.task(new)
        return task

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
            task = self.task(task_id)
        return task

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
        return [self._event(row) for row in
                self._db.execute("SELECT * FROM events WHERE task_id = ? ORDER BY id", (task_id,))]

    def snapshot(self, project_id: int | None = None, task_id: int | None = None) -> Snapshot:
        """Everything the window shows, read in one transaction so that its parts always agree."""
        with self._transaction("DEFERRED"):
            projects = self.projects()
            project = next((each for each in projects if each.id == project_id), None)
            tasks = self.tasks(project.id) if project else []
            task = next((each for each in tasks if each.id == task_id), None)
            events = self.events(task.id) if task else []
        if task:
            check_history(task, events)  # the file may have been changed since it was opened
        return Snapshot(projects, project, tasks, task, events)

    @staticmethod
    def _event(row: sqlite3.Row) -> Event:
        try:
            if datetime.fromisoformat(row["at"]).utcoffset() != timedelta(0):
                raise ValueError(f"время не в UTC: {row['at']}")
            return Event(row["id"], row["task_id"], row["at"],
                         None if row["from_status"] is None else Status(row["from_status"]), Status(row["to_status"]),
                         row["note"])
        except (ValueError, TypeError) as error:
            raise damaged(row["task_id"], row["id"], str(error)) from error

    @staticmethod
    def _task(row: sqlite3.Row) -> Task:
        return Task(**{**dict(row), "status": Status(row["status"])})

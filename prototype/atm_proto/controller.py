"""What the window does, without any window code. All rules stay in Store and Orchestrator."""
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from math import ceil
from pathlib import Path

from .emulators import ClaudeEmulator, CodexEmulator
from .models import TRANSITIONS, Availability, Event, Quota, Role, Status, Task
from .orchestrator import Orchestrator
from .store import SCHEMA, Store


def short_time(text: str) -> str:
    """Stored UTC time without the fraction."""
    return f"{text[:19].replace('T', ' ')} UTC"


def describe(error: BaseException) -> str:
    return f"{type(error).__name__}: {error}"


def headline(task: Task) -> str:
    return task.status.value.upper() + (f" - {task.pause_reason.value}" if task.pause_reason else "")


def allowed(task: Task) -> frozenset[Status]:
    """Taken from the state machine itself, so the buttons cannot disagree with it."""
    return TRANSITIONS[task.status]


def details_text(task: Task, events: list[Event]) -> str:
    lines = [f"Title: {task.title}", f"ID: {task.id}", f"Assigned to: {task.role.value} emulator",
             f"Status: {task.status.value}"]
    if task.pause_reason:
        lines.append(f"Pause reason: {task.pause_reason.value}")
    lines += [f"Created: {short_time(task.created_at)}", f"Last update: {short_time(task.updated_at)}"]
    if task.result is not None:
        lines.append(f"Result: {task.result}")
    if task.error is not None:
        lines.append(f"Error: {task.error}")
    lines += ["", "Description:", task.description or "(none)", "", "Event history (append-only):"]
    for event in events:
        before = event.from_status.value if event.from_status else "new"
        lines.append(f"#{event.id}  {short_time(event.at)}  {before} -> {event.to_status.value}")
        if event.details:
            lines.append(f"    {json.dumps(event.details, ensure_ascii=False)}")
    return "\n".join(lines)


def schema(db: sqlite3.Connection) -> set[tuple[str, ...]]:
    return {tuple(row) for row in db.execute(
        "SELECT type, name, tbl_name, sql FROM sqlite_master WHERE name NOT GLOB 'sqlite_*'")}


def validate(store: Store) -> None:
    """Read everything the window needs, without changing the file: exact schema, every task and its history."""
    reference = sqlite3.connect(":memory:")
    try:
        for statement in SCHEMA:
            reference.execute(statement)
        expected = schema(reference)
    finally:
        reference.close()
    store._db.execute("BEGIN")  # one consistent snapshot; nothing is written
    try:
        if schema(store._db) != expected:
            raise ValueError("the schema or the event protection is not the expected one")
        for task in store.tasks():
            events = store.events(task.id)
            if not events or events[-1].to_status is not task.status:
                raise ValueError(f"the event history does not match task {task.id}")
            details_text(task, events)
    except (ValueError, TypeError, AttributeError) as error:
        raise ValueError(f"damaged or incomplete ATM prototype database: {describe(error)}") from error
    finally:
        if store._db.in_transaction:
            store._db.execute("ROLLBACK")


class Controller:
    def __init__(self) -> None:
        self.path: Path | None = None
        self._store: Store | None = None
        self._orchestrator: Orchestrator | None = None

    def open(self, path: Path, create: bool) -> str:
        """Open an existing database or create a new one. On any error the current database stays open."""
        path = path.absolute()
        if create and path.exists():
            raise FileExistsError(f"file already exists and was not changed: {path}")
        if not create and not path.is_file():
            raise FileNotFoundError(f"no such database file: {path}")
        store = Store(path)
        try:
            validate(store)
        except BaseException:
            store.close()
            raise
        self.close()
        self.path, self._store = path, store
        self._orchestrator = Orchestrator(store, [ClaudeEmulator(), CodexEmulator()])
        return f"{'Created' if create else 'Opened'} {path}. Simulated quota is unknown for both emulators."

    def close(self) -> None:
        if self._store:
            self._store.close()
        self.path = self._store = self._orchestrator = None

    @property
    def store(self) -> Store:
        if self._store is None:
            raise RuntimeError("open or create a database first")
        return self._store

    @property
    def orchestrator(self) -> Orchestrator:
        if self._orchestrator is None:
            raise RuntimeError("open or create a database first")
        return self._orchestrator

    def tasks(self) -> list[Task]:
        return self._store.tasks() if self._store else []

    def create_task(self, title: str, description: str, role: str) -> Task:
        if not role:
            raise ValueError("choose the Claude or the Codex emulator")
        return self.store.create_task(title.strip(), description.strip(), Role(role))

    def dispatch(self, task_id: str) -> str:
        task = self.orchestrator.dispatch(task_id)
        if task.status is Status.PAUSED:
            return (f"Dispatch blocked: {task.pause_reason.value}. No emulator was called. To try again, record a new "
                    f"simulated quota observation for {task.role.value}, requeue the task and dispatch it.")
        return f"The {task.role.value} emulator finished the task: {task.status.value}."

    def requeue(self, task_id: str) -> str:
        self.store.requeue(task_id)
        return "Task requeued. It was not dispatched."

    def cancel(self, task_id: str) -> str:
        self.store.cancel(task_id)
        return "Task cancelled."

    def record_quota(self, role: str, availability: str, reset_at: str, reliable: bool) -> str:
        """Record a simulated observation made now. A reset time is used only if the user typed one."""
        if not role or not availability:
            raise ValueError("choose an emulator and a simulated quota state")
        reset = None
        if reset_at.strip():
            try:
                reset = datetime.fromisoformat(reset_at.strip())
            except ValueError:
                reset = None
            if reset is None or reset.utcoffset() is None:
                raise ValueError("write the reset time with a UTC offset, for example 2030-01-31T18:00+00:00")
        self.orchestrator.set_quota(Role(role), Quota(Availability(availability), datetime.now(timezone.utc),
                                                      "entered in the GUI (simulated)", "", reset, reliable))
        return f"Simulated quota recorded for {role}: {availability}. No task was requeued or dispatched."

    def quota_text(self, role: Role) -> str:
        if self._orchestrator is None:
            return "no database open"
        quota = self._orchestrator.quota(role)
        if quota.detail:
            return f"{quota.availability.value} ({quota.detail})"
        parts = [quota.availability.value, f"recorded {short_time(quota.observed_at.isoformat())}"]
        if quota.reset_at:
            trust = "marked reliable" if quota.reset_is_reliable else "NOT marked reliable"
            parts.append(f"reset time {quota.reset_at.replace(tzinfo=None).isoformat(' ')} UTC, {trust}")
        if quota.availability is not Availability.AVAILABLE:
            now = datetime.now(timezone.utc)
            left = quota.time_to_reset(now)
            # Rounded up and only here, after the exact check, so a reset that is still ahead never shows as zero
            recovery = f"Reset in {timedelta(seconds=ceil(left.total_seconds()))}" if left else quota.recovery_text(now)
            parts.append(f"at last refresh: {recovery}")
        return "; ".join(parts)

    def details(self, task_id: str) -> str:
        return details_text(self.store.get_task(task_id), self.store.events(task_id))

"""Data types and the task state machine."""
from dataclasses import dataclass
from enum import Enum

SIMULATED = "SYNTHETIC / SIMULATED"  # every simulator result starts with this; the database refuses one without it


class Status(Enum):
    CREATED = "created"
    ASSIGNED = "assigned"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    INTERRUPTED = "interrupted"


# There is no way back to RUNNING, so a task is simulated at most once and nothing can be retried by accident
TRANSITIONS: dict[Status, frozenset[Status]] = {
    Status.CREATED: frozenset({Status.ASSIGNED}),
    Status.ASSIGNED: frozenset({Status.RUNNING}),
    Status.RUNNING: frozenset({Status.COMPLETED, Status.FAILED, Status.INTERRUPTED}),
    Status.COMPLETED: frozenset(),
    Status.FAILED: frozenset(),
    Status.INTERRUPTED: frozenset(),
}


class InvalidTransition(Exception):
    """The requested status change is not allowed from the current status."""


@dataclass(frozen=True)
class Project:
    id: int
    name: str
    created_at: str


@dataclass(frozen=True)
class Task:
    id: int
    project_id: int
    title: str
    description: str
    assignee: str | None
    status: Status
    result: str | None
    error: str | None
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class Event:
    id: int
    task_id: int
    at: str
    from_status: Status | None
    to_status: Status
    note: str


@dataclass(frozen=True)
class Snapshot:
    """What the window shows at one moment: all projects, and the selected project and task if they exist."""
    projects: list[Project]
    project: Project | None
    tasks: list[Task]
    task: Task | None
    events: list[Event]

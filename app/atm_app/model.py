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


class Kind(Enum):
    """What the user asked for. The outcome of a simulation is an operation of its own, recorded with its start."""
    PROJECT = "project"
    TASK = "task"
    ASSIGN = "assign"
    START = "start"
    OUTCOME = "outcome"
    INTERRUPT = "interrupt"


class State(Enum):
    """An operation is recorded as an intent before anything is changed. The other two states are final."""
    INTENT = "intent"
    APPLIED = "applied"
    ABANDONED = "abandoned"


class Phase(Enum):
    """How far a window has come with its own operation. The database does not know it, and it ends with the window."""
    REQUESTED = "requested"  # COMMIT of the intent was sent. Whether it is recorded is unknown; the change is not begun
    RECORDED = "recorded"  # the intent is recorded, and no statement of the change was issued
    STARTED = "started"  # a statement of the change was issued. Not committed, and not proved to be undone
    COMMITTING = "committing"  # COMMIT of the change was sent, so it may be saved
    UNDONE = "undone"  # the change is certainly not there, but the intent is still open


# The only statuses that an applied operation can have given to its task
RESULTS: dict[Kind, frozenset[Status]] = {
    Kind.PROJECT: frozenset(),
    Kind.TASK: frozenset({Status.CREATED}),
    Kind.ASSIGN: frozenset({Status.ASSIGNED}),
    Kind.START: frozenset({Status.RUNNING}),
    Kind.OUTCOME: TRANSITIONS[Status.RUNNING],
    Kind.INTERRUPT: frozenset({Status.INTERRUPTED}),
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
class Operation:
    """One request to change the database, known by its random token and never by its text or time."""
    token: str
    kind: Kind
    subject: str
    state: State | None  # None: a COMMIT was sent, and this window does not know how it ended
    project_id: int | None = None
    task_id: int | None = None
    event_id: int | None = None
    result: Status | None = None  # what an applied operation has made of the task
    phase: Phase | None = None  # None: read from the database, or final

    @property
    def settled(self) -> bool:
        return self.state in (State.APPLIED, State.ABANDONED)


@dataclass(frozen=True)
class Change:
    """One row that is about to be written, with every column. before is None for a new row."""
    table: str
    before: tuple[str | int | None, ...] | None
    after: tuple[str | int | None, ...]


@dataclass(frozen=True)
class Snapshot:
    """What the window shows at one moment: all projects, and the selected project and task if they exist."""
    projects: list[Project]
    project: Project | None
    tasks: list[Task]
    task: Task | None
    events: list[Event]
    operations: list[Operation]  # open, or not yet acknowledged by a window that has shown them

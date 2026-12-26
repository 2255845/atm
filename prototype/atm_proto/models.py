"""Data types and rules shared by the store and the orchestrator."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum

RECOVERY_UNKNOWN = "Recovery time unknown"


class Role(Enum):
    CLAUDE = "claude"
    CODEX = "codex"


class Status(Enum):
    QUEUED = "queued"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


TRANSITIONS: dict[Status, frozenset[Status]] = {
    Status.QUEUED: frozenset({Status.RUNNING, Status.PAUSED, Status.CANCELLED}),
    Status.RUNNING: frozenset({Status.PAUSED, Status.COMPLETED, Status.FAILED, Status.CANCELLED}),
    Status.PAUSED: frozenset({Status.QUEUED, Status.CANCELLED}),
    Status.COMPLETED: frozenset(),
    Status.FAILED: frozenset(),
    Status.CANCELLED: frozenset(),
}


class PauseReason(Enum):
    OWNER = "OWNER"
    INTERRUPTED = "INTERRUPTED"
    CONFIRMED_EXHAUSTED = "CONFIRMED_EXHAUSTED"
    SUSPECTED_EXHAUSTED = "SUSPECTED_EXHAUSTED"
    WAITING_FOR_QUOTA_POLICY = "WAITING_FOR_QUOTA_POLICY"


class Availability(Enum):
    AVAILABLE = "available"
    CONFIRMED_EXHAUSTED = "confirmed_exhausted"
    SUSPECTED_EXHAUSTED = "suspected_exhausted"
    UNKNOWN = "unknown"


class InvalidTransition(Exception):
    """The requested status change is not allowed from the current status or run."""


class InvalidResult(Exception):
    """The emulator returned something other than a valid EmulatorResult."""


class MissingEmulator(Exception):
    """The quota allows the run, but no emulator is registered for the assigned role."""


class UnorderedQuota(Exception):
    """The observation cannot be proven newer than the one already held."""


def to_utc(moment: datetime) -> datetime:
    """Naive datetimes are rejected, not guessed.

    Python compares and subtracts datetimes that share a tzinfo by wall clock, which is wrong when clocks go back.
    """
    if moment.utcoffset() is None:
        raise ValueError("a timezone-aware datetime is required")
    return moment.astimezone(timezone.utc)


def utc_text(moment: datetime) -> str:
    """UTC ISO 8601 with microseconds."""
    return to_utc(moment).isoformat(timespec="microseconds")


@dataclass(frozen=True)
class Quota:
    """One observation about an agent. Every field is supplied by the caller; nothing is estimated.

    Both times are converted to UTC on creation, so they can be compared safely.
    """
    availability: Availability
    observed_at: datetime
    source: str
    detail: str = ""
    reset_at: datetime | None = None
    reset_is_reliable: bool = False

    def __post_init__(self) -> None:
        for name, kind in (("availability", Availability), ("observed_at", datetime), ("source", str),
                           ("detail", str), ("reset_at", datetime | None), ("reset_is_reliable", bool)):
            if not isinstance(getattr(self, name), kind):
                raise TypeError(f"{name} has the wrong type: {type(getattr(self, name)).__name__}")
        object.__setattr__(self, "observed_at", to_utc(self.observed_at))
        if not self.source.strip():
            raise ValueError("a quota observation needs a source")
        if self.reset_at is not None:
            object.__setattr__(self, "reset_at", to_utc(self.reset_at))
        elif self.reset_is_reliable:
            raise ValueError("a reliable reset needs a reset time")

    def time_to_reset(self, now: datetime) -> timedelta | None:
        """Remaining time, or None when no reliable reset time was supplied. Zero does not mean available."""
        if self.reset_at is None or not self.reset_is_reliable:
            return None
        return max(self.reset_at - to_utc(now), timedelta(0))

    def recovery_text(self, now: datetime) -> str:
        left = self.time_to_reset(now)
        if left is None:
            return RECOVERY_UNKNOWN
        if not left:
            return "Reset time reached; availability not confirmed"
        return f"Reset in {left}"

    def as_dict(self) -> dict[str, object]:
        return {
            "availability": self.availability.value,
            "observed_at": utc_text(self.observed_at),
            "source": self.source,
            "detail": self.detail,
            "reset_at": utc_text(self.reset_at) if self.reset_at else None,
            "reset_is_reliable": self.reset_is_reliable,
        }


@dataclass(frozen=True)
class EmulatorResult:
    success: bool
    text: str

    def check(self) -> None:
        """Type hints are not enforced at run time, so the values are checked before they are stored."""
        if type(self.success) is not bool:
            raise InvalidResult(f"success must be a bool, not {type(self.success).__name__}")
        if type(self.text) is not str or not self.text.strip():
            raise InvalidResult("text must be a non-empty string")
        self.text.encode("utf-8")  # SQLite cannot store lone surrogates


@dataclass(frozen=True)
class Task:
    id: str
    title: str
    description: str
    role: Role
    status: Status
    pause_reason: PauseReason | None
    result: str | None
    error: str | None
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class Event:
    id: int
    task_id: str
    at: str
    from_status: Status | None
    to_status: Status
    details: dict[str, object]

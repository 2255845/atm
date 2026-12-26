"""Read-only check of a whole database before the window switches to it. It never repairs anything.

It accepts only what Store, Orchestrator and RealDispatcher can write. It finds contradictions, not a careful
consistent forgery.
Numbers in event details must be finite. Store.pause can write NaN or Infinity, but such a file is refused here.
Times are compared as recorded, so it assumes that the computer's clock was not set back between related records.
"""
import json
import sqlite3
import uuid
from contextlib import closing
from datetime import datetime, timedelta
from math import isfinite

from .models import (TRANSITIONS, Availability, EmulatorResult, Event, InvalidResult, PauseReason, Quota, Role, Status,
                     Task, utc_text)
from .orchestrator import BLOCKS
from .store import SCHEMA, Store

DISPATCH_KEYS = {"agent", "emulated", "quota"}
REAL_PAUSE_KEYS = {"real_run", "cause", "exit_code", "exhausted_agent", "limit_type", "account_record", "observation"}
EXHAUSTED_REASONS = {PauseReason.CONFIRMED_EXHAUSTED: Availability.CONFIRMED_EXHAUSTED,
                     PauseReason.SUSPECTED_EXHAUSTED: Availability.SUSPECTED_EXHAUSTED}
MAX_QUOTA_AGE = timedelta(minutes=5)
TICKET_LIFETIME = timedelta(minutes=2)
# Between the first check of a real launch and its event, e.g. for a busy database. It permits nothing: the launch is
# checked again before the program may run, so a late event must be followed by an end without a program.
WRITING_TIME = timedelta(seconds=30)
# No real run for these roles. Decided by role and not by the adapter, so that no other adapter can lift it.
UNCONFINED = {Role.CODEX: "its read-only mode is not documented to keep file reads inside the sandbox folder"}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def read(db: sqlite3.Connection, sql: str, *values: object) -> list[tuple | sqlite3.Row]:
    """All rows, with the cursor closed: an open one, kept alive by a traceback, would keep the file in use."""
    with closing(db.execute(sql, values)) as cursor:
        return cursor.fetchall()


def schema(db: sqlite3.Connection) -> set[tuple[str, ...]]:
    return {tuple(row) for row in read(
        db, "SELECT type, name, tbl_name, sql FROM sqlite_master WHERE name NOT GLOB 'sqlite_*'")}


def unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    require(len(result) == len(pairs), "a JSON object has a repeated key")
    return result


def finite(text: str) -> float:
    """Gets every JSON number with a fraction or exponent, and the non-standard NaN, Infinity and -Infinity."""
    number = float(text)
    require(isfinite(number), f"the event details contain a value that is not a finite number: {text[:40]}")
    return number


def read_events(db: sqlite3.Connection, task_id: str) -> list[Event]:
    """Like Store.events, but strict: Store accepts repeated keys, non-finite numbers and an empty status."""
    events = []
    for number, at, before, after, details in read(
            db, "SELECT id, at, from_status, to_status, details FROM events WHERE task_id = ? ORDER BY id", task_id):
        require(isinstance(details, str), f"the event history has missing or unreadable details: event {number}")
        values = json.loads(details, object_pairs_hook=unique_keys, parse_float=finite, parse_constant=finite)
        events.append(Event(number, task_id, at, None if before is None else Status(before), Status(after), values))
    return events


def validate(store: Store) -> None:
    """Check the exact schema, every task and every event."""
    reference = sqlite3.connect(":memory:")
    try:
        for statement in SCHEMA:
            reference.execute(statement)
        expected = schema(reference)
    finally:
        reference.close()
    db = store._db
    db.execute("BEGIN")  # one consistent snapshot; nothing is written
    try:
        require(schema(db) == expected, "the schema or the event protection is not the expected one")
        problem = read(db, "PRAGMA integrity_check(1)")[0][0]
        require(problem == "ok", problem)
        # Every event is numbered in the transaction that writes it, so the unique numbers run from 1 without gaps.
        # The counter is only compared, never used as an amount of work.
        count, first, last = read(db, "SELECT count(*), min(id), max(id) FROM events")[0]
        require(count == 0 or (first, last) == (1, count), "the event history has missing or unreadable rows")
        counter = [tuple(row) for row in read(db, "SELECT name, seq FROM sqlite_sequence LIMIT 2")]
        require(counter == ([("events", count)] if count else []) and all(type(seq) is int for _, seq in counter),
                "the event counter does not match the event history")
        checked, journal = 0, []
        for row in read(db, "SELECT * FROM tasks ORDER BY created_at, rowid"):
            task = Store._task(row)
            events = read_events(db, task.id)
            check_task(task, events)
            checked += len(events)
            journal += ((event, task.role) for event in events)
        require(checked == count, "some events belong to no task")
        check_real_starts(journal)
    except (ValueError, TypeError, AttributeError, LookupError, OverflowError, RecursionError, InvalidResult) as error:
        raise ValueError(f"damaged or incomplete ATM prototype database: {type(error).__name__}: {error}") from error
    finally:
        if db.in_transaction:
            db.execute("ROLLBACK")


def reports_exhaustion(event: Event) -> bool:
    """A limit of a real CLI. Simulated ones are recorded without this name and concern only the emulators."""
    return event.to_status is Status.PAUSED and "exhausted_agent" in event.details


def is_real_start(event: Event) -> bool:
    return event.to_status is Status.RUNNING and event.details.get("emulated") is False


def check_real_starts(journal: list[tuple[Event, Role]]) -> None:
    """Across all tasks: nothing ends an exhausted state, so no real run of that agent can start after it."""
    exhausted: dict[Role, int] = {}
    for event, role in sorted(journal, key=lambda each: each[0].id):
        if reports_exhaustion(event):
            exhausted.setdefault(role, event.id)
        elif is_real_start(event):
            require(role not in exhausted, f"the real run in event {event.id} started after the exhausted limit in "
                                           f"event {exhausted.get(role)}")


def check_task(task: Task, events: list[Event]) -> None:
    require(str(uuid.UUID(task.id)) == task.id, "a task ID is not a canonical UUID")
    require(isinstance(task.title, str) and task.title.strip() != "" and isinstance(task.description, str),
            f"wrong task fields in {task.id}")
    require(bool(events), f"task {task.id} has no events")
    previous = None
    for event in events:
        where = f"event {event.id} of task {task.id}"
        if previous is None:
            follows = event.from_status is None and event.to_status is Status.QUEUED
        else:
            follows = event.from_status is previous.to_status and event.to_status in TRANSITIONS[previous.to_status]
        require(follows, f"{where} does not follow from the one before it")
        require(utc_text(datetime.fromisoformat(event.at)) == event.at and (not previous or previous.at <= event.at),
                f"wrong or unordered times: {where}")
        require(isinstance(event.details, dict), f"the details are not a JSON object: {where}")
        require(details_match(task, event, previous), f"unexpected details: {where}")
        json.dumps(event.details, ensure_ascii=False, allow_nan=False).encode()  # must be displayable
        previous = event
    for event, following in zip(events, [*events[1:], None]):
        if is_real_start(event) and is_late(event):
            require(following is not None and ended_without_program(following),
                    f"event {event.id} of task {task.id} started a real run without a valid permission")
    require(task.status is previous.to_status, f"the status of task {task.id} differs from its event history")
    require((task.created_at, task.updated_at) == (events[0].at, previous.at),
            f"the times of task {task.id} differ from its event history")
    require(task.pause_reason is (PauseReason(previous.details["reason"]) if task.status is Status.PAUSED else None),
            f"the pause reason of task {task.id} differs from its event history")


def details_match(task: Task, event: Event, previous: Event | None) -> bool:
    """Completed and failed end a history, so their payload must equal the task's own result or error."""
    details = event.details
    match event.to_status:
        case Status.QUEUED:
            return details == ({} if previous else {"role": task.role.value})
        case Status.CANCELLED:
            return details == {}
        case Status.RUNNING:
            if details.get("emulated") is False:
                check_real_dispatch(task, event, details)
            else:
                check_dispatch(task, event, details, None)
            return True
        case Status.PAUSED:
            reason = PauseReason(details["reason"])
            notes = {key: value for key, value in details.items() if key != "reason"}
            if is_real_start(previous) and (
                    REAL_PAUSE_KEYS & notes.keys() or reason in BLOCKS.values()):
                check_real_pause(task, event, previous, notes, reason)
                return True
            markers = DISPATCH_KEYS & notes.keys()
            # Store.pause lets a caller use any reason and any notes, and nothing records who paused the task.
            # Dispatch uses only the reasons in BLOCKS and always writes all three markers. So a pause for another
            # reason is manual unless it has all three, and one without markers is accepted whatever its reason.
            if markers and (reason in BLOCKS.values() or markers == DISPATCH_KEYS):
                check_dispatch(task, event, notes, reason)
                return previous.to_status is Status.QUEUED
            return True
        case Status.COMPLETED:
            EmulatorResult(True, task.result).check()
            return type(details.get("run")) is int and details == {"run": previous.id, "result": task.result}
        case Status.FAILED:
            EmulatorResult(False, task.error).check()
            return type(details.get("run")) is int and details == {"run": previous.id, "error": task.error}
    return False


def read_quota(seen: dict[str, object]) -> Quota:
    reset = seen["reset_at"]
    return Quota(Availability(seen["availability"]), datetime.fromisoformat(seen["observed_at"]), seen["source"],
                 seen["detail"], None if reset is None else datetime.fromisoformat(reset), seen["reset_is_reliable"])


def check_real_dispatch(task: Task, event: Event, details: dict[str, object]) -> None:
    """A real run needs a permitted role, a fresh ticket, and a fresh available quota or an accepted unknown one."""
    require(task.role not in UNCONFINED,
            f"{task.role.value} may not have a real run: event {event.id} of task {task.id}")
    quota, ticket_at, at = read_quota(details["quota"]), details["ticket_at"], datetime.fromisoformat(event.at)
    require(utc_text(datetime.fromisoformat(ticket_at)) == ticket_at
            and timedelta(0) <= at - datetime.fromisoformat(ticket_at) <= TICKET_LIFETIME + WRITING_TIME
            and timedelta(0) <= at - quota.observed_at <= MAX_QUOTA_AGE + WRITING_TIME,
            f"wrong times in the real dispatch: event {event.id} of task {task.id}")
    require(same(details, {"agent": task.role.value, "emulated": False, "quota": quota.as_dict(),
                           "quota_override": quota.availability is Availability.UNKNOWN, "ticket_at": ticket_at})
            and quota.availability in (Availability.AVAILABLE, Availability.UNKNOWN),
            f"the recorded real dispatch of task {task.id} contradicts its outcome")


def is_late(event: Event) -> bool:
    """Recorded when the ticket or the quota observation was no longer valid. The program may not run after that."""
    at, quota = datetime.fromisoformat(event.at), read_quota(event.details["quota"])
    return (at - datetime.fromisoformat(event.details["ticket_at"]) > TICKET_LIFETIME
            or quota.availability is Availability.AVAILABLE and at - quota.observed_at > MAX_QUOTA_AGE)


def ended_without_program(event: Event) -> bool:
    """No answer, no reported limit and no exit code."""
    return event.to_status is Status.CANCELLED or (
        event.to_status is Status.PAUSED and not reports_exhaustion(event) and event.details.get("exit_code") is None)


def check_real_pause(task: Task, event: Event, previous: Event, notes: dict[str, object], reason: PauseReason) -> None:
    """What RealDispatcher writes when a real run ends without an answer. It must belong to the run before it."""
    where = f"the pause after a real run: event {event.id} of task {task.id}"
    if reason is PauseReason.INTERRUPTED:
        expected = {"real_run": previous.id, "cause": notes["cause"], "exit_code": notes["exit_code"]}
        require(type(notes["cause"]) is str and notes["cause"].strip() != ""
                and (notes["exit_code"] is None or type(notes["exit_code"]) is int), f"wrong fields in {where}")
    else:
        quota = read_quota(notes["observation"])
        expected = {"real_run": previous.id, "exhausted_agent": task.role.value, "limit_type": notes["limit_type"],
                    "account_record": notes["account_record"], "observation": quota.as_dict()}
        require(quota.availability is EXHAUSTED_REASONS.get(reason)
                and previous.at <= utc_text(quota.observed_at) <= event.at
                and type(notes["limit_type"]) is str and notes["limit_type"].strip() != ""
                and type(notes["account_record"]) is bool, f"wrong fields in {where}")
    require(same(notes, expected), f"contradictory fields in {where}")


def same(first: object, second: object) -> bool:
    """Equal as JSON. Python alone treats 0, 0.0 and False as equal."""
    return json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)


def check_dispatch(task: Task, event: Event, details: dict[str, object], block: PauseReason | None) -> None:
    """The recorded agent and quota observation must be the ones that lead Orchestrator.dispatch to this outcome."""
    quota = read_quota(details["quota"])
    require(quota.observed_at <= datetime.fromisoformat(event.at),
            f"the quota observation is later than its dispatch: event {event.id} of task {task.id}")
    require(details == {"agent": task.role.value, "emulated": True, "quota": quota.as_dict()}
            and details["emulated"] is True and BLOCKS[quota.availability] is block,
            f"the recorded dispatch of task {task.id} contradicts its outcome")

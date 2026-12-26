"""Databases with the exact schema and protection but a contradictory journal must not replace the open one."""
import sqlite3
import tempfile
import tracemalloc
import unittest
from collections.abc import Callable
from pathlib import Path
from unittest import mock

from atm_proto import controller as controller_module
from atm_proto.controller import Controller
from atm_proto.emulators import ClaudeEmulator, CodexEmulator
from atm_proto.models import Availability, PauseReason, Role, Status
from atm_proto.orchestrator import Orchestrator
from atm_proto.store import SCHEMA, Store

from .support import Counting, quota

TRIGGERS = [statement for statement in SCHEMA if statement.startswith("CREATE TRIGGER")]
LATER = "2999-01-01T00:00:00.000000+00:00"
# Removes event 2 and renumbers the rest, so that only the history itself can reveal the gap
CLOSE_GAP = ["DELETE FROM events WHERE id = 2", "UPDATE events SET id = 2 WHERE id = 3",
             "UPDATE sqlite_sequence SET seq = 2"]


def orchestrator(store: Store, claude: ClaudeEmulator) -> Orchestrator:
    result = Orchestrator(store, [claude, CodexEmulator()])
    result.set_quota(Role.CLAUDE, quota(Availability.AVAILABLE))
    return result


def empty(store: Store) -> None:
    pass


def completed(store: Store) -> None:
    orchestrator(store, ClaudeEmulator()).dispatch(store.create_task("Task", "", Role.CLAUDE).id)


def failed(store: Store) -> None:
    orchestrator(store, ClaudeEmulator(succeed=False)).dispatch(store.create_task("Task", "", Role.CLAUDE).id)


def blocked(store: Store) -> None:
    orchestrator(store, ClaudeEmulator()).dispatch(store.create_task("Task", "", Role.CODEX).id)


def requeued(store: Store) -> None:
    task_id = store.create_task("Task", "", Role.CLAUDE).id
    store.pause(task_id, PauseReason.OWNER, {"note": "kept"})
    store.requeue(task_id)


def cancelled(store: Store) -> None:
    store.cancel(store.create_task("Task", "", Role.CLAUDE).id)


def interrupted(store: Store) -> None:
    task_id = store.create_task("Task", "", Role.CLAUDE).id
    try:
        orchestrator(store, Counting(KeyboardInterrupt())).dispatch(task_id)
    except KeyboardInterrupt:
        pass


def recovered(store: Store) -> None:
    interrupted(store)
    task_id = store.tasks()[-1].id
    store.pause(task_id, PauseReason.INTERRUPTED)
    store.requeue(task_id)
    orchestrator(store, ClaudeEmulator()).dispatch(task_id)


def paused(reason: PauseReason, notes: dict[str, object]) -> Callable[[Store], None]:
    """A manual pause through the public Store.pause, which accepts any notes except `reason`."""
    return lambda store: store.pause(store.create_task("Task", "", Role.CLAUDE).id, reason, notes)


def details(path: str, value: str, event: int) -> str:
    return f"UPDATE events SET details = json_set(details, '$.{path}', json('{value}')) WHERE id = {event}"


def note(raw: str) -> list[str]:
    """Replace the note of the manual pause made by `requeued` with this raw JSON text."""
    return [f"UPDATE events SET details = '{{\"reason\": \"OWNER\", \"note\": {raw}}}' WHERE id = 2"]


# name: (how the database was made, what was changed afterwards, expected message)
CASES: dict[str, tuple[Callable[[Store], None], list[str], str]] = {
    # The counterexamples from R55
    "missing middle event": (completed, ["DELETE FROM events WHERE id = 2"], "missing or unreadable"),
    "missing middle event, renumbered": (completed, CLOSE_GAP, "does not follow"),
    "queued to completed": (completed, [*CLOSE_GAP, "UPDATE events SET from_status = 'queued' WHERE id = 2"],
                            "does not follow"),
    "cancelled predecessor": (completed, ["UPDATE events SET from_status = 'cancelled' WHERE id = 3"],
                              "does not follow"),
    "task result differs": (completed, ["UPDATE tasks SET result = 'other'"], "details"),
    "details are a list": (completed, ["UPDATE events SET details = '[1]' WHERE id = 2"], "JSON object"),
    "details are a scalar": (requeued, ["UPDATE events SET details = '0' WHERE id = 3"], "JSON object"),
    "orphan event": (completed, [f"INSERT INTO events(task_id, at, from_status, to_status, details) VALUES('gone', "
                                 f"'{LATER}', NULL, 'queued', '{{\"role\": \"claude\"}}')"], "belong to no task"),
    "invalid creation time": (completed, ["UPDATE tasks SET created_at = 'yesterday'"], "times"),
    # Start and continuity
    "no events": (cancelled, ["DELETE FROM events", "DELETE FROM sqlite_sequence"], "no events"),
    "first event has a predecessor": (requeued, ["UPDATE events SET from_status = 'paused' WHERE id = 1"],
                                      "does not follow"),
    "empty predecessor": (requeued, ["UPDATE events SET from_status = '' WHERE id = 1"], "not a valid Status"),
    "created as running": (interrupted, ["DELETE FROM events WHERE id = 1", "UPDATE events SET id = 1, from_status = "
                                         "NULL", "UPDATE sqlite_sequence SET seq = 1"], "does not follow"),
    "events swapped": (requeued, ["UPDATE events SET id = 9 WHERE id = 2", "UPDATE events SET id = 2 WHERE id = 3",
                                  "UPDATE events SET id = 3 WHERE id = 9"], "does not follow"),
    "removed pause and requeue": (recovered, ["DELETE FROM events WHERE id IN (3, 4)"], "missing or unreadable"),
    "removed last event": (cancelled, ["DELETE FROM events WHERE id = 2"], "counter"),
    "duplicated last event": (cancelled, ["INSERT INTO events(task_id, at, from_status, to_status, details) SELECT "
                                          "task_id, at, from_status, to_status, details FROM events WHERE id = 2"],
                              "does not follow"),
    # Times
    "event time without zone": (requeued, ["UPDATE events SET at = '2026-01-01T12:00:00' WHERE id = 2"], "timezone"),
    "event time not text": (requeued, ["UPDATE events SET at = x'00' WHERE id = 2"], "TypeError"),
    "empty event time": (requeued, ["UPDATE events SET at = '' WHERE id = 2"], "isoformat"),
    "event time in another form": (requeued, ["UPDATE events SET at = '2026-01-01T12:00:00Z' WHERE id = 1"], "times"),
    "times go back": (requeued, [f"UPDATE events SET at = '{LATER}' WHERE id = 2"], "times"),
    "task update time differs": (requeued, [f"UPDATE tasks SET updated_at = '{LATER}'"], "times"),
    # Agreement between the task and its journal
    "task status differs": (requeued, ["UPDATE tasks SET status = 'cancelled'"], "status"),
    "task role differs": (completed, ["UPDATE tasks SET role = 'codex'"], "details"),
    "task error differs": (failed, ["UPDATE tasks SET error = 'other'"], "details"),
    "pause reason differs": (blocked, ["UPDATE tasks SET pause_reason = 'OWNER'"], "pause reason"),
    "result on a queued task": (requeued, ["PRAGMA ignore_check_constraints = ON", "UPDATE tasks SET result = 'x'"],
                                "CHECK"),
    "blank title": (requeued, ["UPDATE tasks SET title = ' '"], "task fields"),
    "title not text": (requeued, ["UPDATE tasks SET title = x'41'"], "task fields"),
    "description not text": (requeued, ["UPDATE tasks SET description = x'41'"], "task fields"),
    "id is not a UUID": (requeued, ["UPDATE tasks SET id = 'x'", "UPDATE events SET task_id = 'x'"], "UUID"),
    # Details of each kind of event
    "run of another event": (completed, [details("run", "1", 3)], "details"),
    "run is a boolean": (completed, [details("run", "true", 3)], "details"),
    "run is not an integer": (completed, [details("run", "2.0", 3)], "details"),
    "run missing": (completed, ["UPDATE events SET details = json_remove(details, '$.run') WHERE id = 3"], "details"),
    "blank result on both sides": (completed, ["UPDATE tasks SET result = ' '", details("result", '" "', 3)],
                                   "InvalidResult"),
    "requeue with details": (requeued, ["UPDATE events SET details = '{\"x\": 1}' WHERE id = 3"], "details"),
    "details stored as a blob": (completed, ["UPDATE events SET details = CAST(details AS BLOB) WHERE id = 2"],
                                 "missing or unreadable"),
    "unknown pause reason": (requeued, [details("reason", '"other"', 2)], "PauseReason"),
    "pause reason missing": (requeued, ["UPDATE events SET details = '{}' WHERE id = 2"], "KeyError"),
    "another agent ran": (completed, [details("agent", '"codex"', 2)], "dispatch"),
    "not marked as emulated": (completed, [details("emulated", "1", 2)], "dispatch"),
    "ran on exhausted quota": (completed, [details("quota.availability", '"confirmed_exhausted"', 2)], "dispatch"),
    "blocked on available quota": (blocked, [details("quota.availability", '"available"', 2)], "dispatch"),
    "reliability is text": (completed, [details("quota.reset_is_reliable", '"false"', 2)], "reset_is_reliable"),
    "unknown quota field": (completed, [details("quota.extra", "1", 2)], "dispatch"),
    "running without quota": (completed, ["UPDATE events SET details = '{}' WHERE id = 2"], "KeyError"),
    # R57-01: the counter SQLite keeps for event numbers
    "second counter": (completed, ["INSERT INTO sqlite_sequence VALUES('events', 1)"], "counter"),
    "second counter, equal": (completed, ["INSERT INTO sqlite_sequence VALUES('events', 3)"], "counter"),
    "second counter, NULL": (completed, ["INSERT INTO sqlite_sequence VALUES('events', NULL)"], "counter"),
    "NULL counter": (completed, ["UPDATE sqlite_sequence SET seq = NULL"], "counter"),
    "missing counter": (completed, ["DELETE FROM sqlite_sequence"], "counter"),
    "text counter": (completed, ["UPDATE sqlite_sequence SET seq = '3x'"], "counter"),
    "fractional counter": (completed, ["UPDATE sqlite_sequence SET seq = 3.5"], "counter"),
    "real counter": (completed, ["UPDATE sqlite_sequence SET seq = 3.0"], "counter"),
    "inflated counter": (completed, [f"UPDATE sqlite_sequence SET seq = {2 ** 62}"], "counter"),
    "NULL counter, empty": (empty, ["INSERT INTO sqlite_sequence VALUES('events', NULL)"], "counter"),
    "zero counter, empty": (empty, ["INSERT INTO sqlite_sequence VALUES('events', 0)"], "counter"),
    "counter after a full deletion": (completed, ["DELETE FROM events", "DELETE FROM tasks"], "counter"),
    # R57-02: repeated keys
    "repeated role": (completed, ["UPDATE events SET details = '{\"role\": \"codex\", \"role\": \"claude\"}' "
                                  "WHERE id = 1"], "repeated key"),
    "repeated availability": (completed, ["UPDATE events SET details = replace(details, '\"availability\":', "
                                          "'\"availability\": \"unknown\", \"availability\":') WHERE id = 2"],
                              "repeated key"),
    "repeated key in a note": (requeued, ["UPDATE events SET details = '{\"reason\": \"OWNER\", \"note\": "
                                          "[{\"a\": 1, \"\\u0061\": 1}]}' WHERE id = 2"], "repeated key"),
    "malformed JSON": (completed, ["UPDATE events SET details = '{' WHERE id = 2"], "JSONDecodeError"),
    # R57-03: observations from after the dispatch
    "run observed later": (completed, [details("quota.observed_at", f'"{LATER}"', 2)], "later than"),
    "block observed later": (blocked, [details("quota.observed_at", f'"{LATER}"', 2)], "later than"),
    # R57-04: damaged dispatch evidence
    "blocked without quota": (blocked, ["UPDATE events SET details = json_remove(details, '$.quota') WHERE id = 2"],
                              "KeyError"),
    "blocked, not emulated, no quota": (blocked, ["UPDATE events SET details = '{\"reason\": "
                                                  "\"WAITING_FOR_QUOTA_POLICY\", \"agent\": \"codex\", \"emulated\": "
                                                  "false}' WHERE id = 2"], "KeyError"),
    "blocked, not emulated": (blocked, [details("emulated", "false", 2)], "dispatch"),
    "blocked without agent": (blocked, ["UPDATE events SET details = json_remove(details, '$.agent') WHERE id = 2"],
                              "dispatch"),
    "blocked with only a quota text": (paused(PauseReason.WAITING_FOR_QUOTA_POLICY, {"quota": "note"}), [],
                                       "TypeError"),
    "blocked for another agent": (blocked, [details("agent", '"claude"', 2)], "dispatch"),
    "blocked for another reason": (blocked, [details("reason", '"CONFIRMED_EXHAUSTED"', 2),
                                             "UPDATE tasks SET pause_reason = 'CONFIRMED_EXHAUSTED'"], "dispatch"),
    "dispatch evidence on an owner pause": (blocked, [details("reason", '"OWNER"', 2),
                                                      "UPDATE tasks SET pause_reason = 'OWNER'"], "dispatch"),
    # R59-01: numbers that are not finite
    "NaN": (requeued, note("NaN"), "not a finite number"),
    "Infinity": (requeued, note("Infinity"), "not a finite number"),
    "negative Infinity": (requeued, note("-Infinity"), "not a finite number"),
    "overflow": (requeued, note("1e9999"), "not a finite number"),
    "negative overflow": (requeued, note("-1e9999"), "not a finite number"),
    "smallest overflow": (requeued, note("1.8e308"), "not a finite number"),
    "NaN in arrays": (requeued, note("[1, [NaN]]"), "not a finite number"),
    "Infinity in objects": (requeued, note('{"a": {"b": -Infinity}}'), "not a finite number"),
    "overflow in an object in an array": (requeued, note('{"a": [0, {"b": 1e9999}]}'), "not a finite number"),
    "negative overflow in an array in an object": (requeued, note('[{"a": [-1e9999]}]'), "not a finite number"),
    "NaN written by Store.pause": (paused(PauseReason.OWNER, {"note": float("nan")}), [], "not a finite number"),
    "infinite number in a quota": (completed, ["UPDATE events SET details = replace(details, '\"reset_at\": null', "
                                               "'\"reset_at\": 1e9999') WHERE id = 2"], "not a finite number"),
}

SAME_TIME = "UPDATE events SET details = json_set(details, '$.quota.observed_at', at) WHERE id = 2"
EARLIER = details("quota.observed_at", '"2020-01-01T00:00:00.000000+00:00"', 2)
RESET = [details("quota.reset_at", f'"{LATER}"', 2), details("quota.reset_is_reliable", "true", 2)]
ACCEPTED: dict[str, tuple[Callable[[Store], None], list[str]]] = {
    "run observed at the same time": (completed, [SAME_TIME]),
    "run observed earlier": (completed, [EARLIER]),
    "run with a future reset": (completed, RESET),
    "block observed at the same time": (blocked, [SAME_TIME]),
    "block observed earlier": (blocked, [EARLIER]),
    "block with a future reset": (blocked, RESET),
    "owner note named quota": (paused(PauseReason.OWNER, {"quota": "owner note"}), []),
    "owner notes of any shape": (paused(PauseReason.OWNER, {"agent": None, "emulated": False, "x": [{"y": {}}]}), []),
    "interruption note": (paused(PauseReason.INTERRUPTED, {"agent": "gone"}), []),
    "ordinary numbers": (requeued, note('[0, -7, -0.0, 1.5, 2.5e3, 1E+2, {"a": -1e-5}]')),
    "largest and smallest floats": (requeued, note("[1.7976931348623157e308, -1.7976931348623157e308, 5e-324]")),
    "integer larger than any float": (requeued, note("1" + "0" * 400)),
    "names of numbers as text": (requeued, note('["NaN", "Infinity", "-Infinity", "1e9999"]')),
    # Cannot be told apart from damaged dispatch evidence that lost all three markers
    "manual pause with a quota reason": (paused(PauseReason.CONFIRMED_EXHAUSTED, {"note": "seen by owner"}), []),
}


class ValidationTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.active = Controller()
        self.addCleanup(self.active.close)

    def candidate(self, name: str, make: Callable[[Store], None], statements: list[str]) -> Path:
        path = self.folder / f"{name}.db"
        store = Store(path)
        make(store)
        store.close()
        db = sqlite3.connect(path)
        for trigger in TRIGGERS:
            db.execute(f"DROP TRIGGER {trigger.split()[2]}")
        for statement in statements:
            self.assertNotEqual(db.execute(statement).rowcount, 0, statement)
        for trigger in TRIGGERS:
            db.execute(trigger)
        db.commit()
        db.close()
        return path

    def test_contradictory_journal_is_refused_and_the_session_survives(self):
        active_path = self.folder / "active.db"
        self.active.open(active_path, create=True)
        self.active.record_quota("claude", "available", "", False)
        observation = self.active.orchestrator.quota(Role.CLAUDE)
        session, dispatcher = self.active.store, self.active.orchestrator
        for name, (make, statements, message) in CASES.items():
            with self.subTest(case=name):
                path = self.candidate(name, make, statements)
                before, tasks, opened = path.read_bytes(), self.active.tasks(), []

                def remember(path: Path) -> Store:
                    opened.append(Store(path))
                    return opened[-1]

                refused = None
                with mock.patch.object(controller_module, "Store", side_effect=remember):
                    try:
                        self.active.open(path, create=False)
                    except ValueError as error:  # assertRaises would clear the traceback and hide a file still in use
                        refused = str(error)
                        self.assertEqual(path.read_bytes(), before)
                        path.rename(path.with_suffix(".closed"))  # only Windows refuses this for an open file
                self.assertIsNotNone(refused, "the database was accepted")
                self.assertRegex(refused, f"damaged or incomplete.*{message}")
                with self.assertRaisesRegex(sqlite3.ProgrammingError, "closed"):
                    opened[0].tasks()
                self.assertEqual((self.active.path, self.active.tasks()), (active_path, tasks))
                self.assertIs(self.active.store, session)
                self.assertIs(self.active.orchestrator, dispatcher)
                self.assertIs(self.active.orchestrator.quota(Role.CLAUDE), observation)
                task = self.active.create_task(name, "", "claude")
                self.assertIn("completed", self.active.dispatch(task.id))

    def test_inflated_counter_costs_no_memory(self):
        path = self.candidate("inflated", completed, ["UPDATE sqlite_sequence SET seq = 2000000"])
        tracemalloc.start()
        self.addCleanup(tracemalloc.stop)
        with self.assertRaisesRegex(ValueError, "counter"):
            self.active.open(path, create=False)
        self.assertLess(tracemalloc.get_traced_memory()[1], 2_000_000)

    def test_genuine_evidence_and_manual_notes_are_accepted(self):
        for name, (make, statements) in ACCEPTED.items():
            with self.subTest(case=name):
                path = self.candidate(name, make, statements)
                before = path.read_bytes()
                store = Store(path)
                history = store.events(store.tasks()[0].id)
                store.close()
                self.active.open(path, create=False)
                self.assertEqual(self.active.store.events(self.active.tasks()[0].id), history)
                self.active.close()
                self.assertEqual(path.read_bytes(), before)

    def test_every_supported_history_is_accepted_unchanged(self):
        def queued(store: Store) -> None:
            store.create_task("Task", "", Role.CODEX)

        def rolled_back(store: Store) -> None:
            store._db.execute("CREATE TEMP TRIGGER refuse AFTER INSERT ON main.events "
                              "BEGIN SELECT RAISE(ABORT, 'refused'); END")
            with self.assertRaisesRegex(sqlite3.IntegrityError, "refused"):
                store.create_task("Task", "", Role.CLAUDE)
            store._db.execute("DROP TRIGGER refuse")

        makers = (rolled_back, queued, completed, failed, blocked, requeued, cancelled, interrupted, recovered)

        def everything(store: Store) -> None:
            for make in makers:
                make(store)
                rolled_back(store)  # must not leave a gap in the numbers

        for make in (empty, *makers, everything):
            name = make.__name__
            with self.subTest(history=name):
                path = self.candidate(name, make, [])
                before = path.read_bytes()
                self.active.open(path, create=False)
                self.active.open(path, create=False)
                self.active.close()
                self.assertEqual(path.read_bytes(), before)

    def test_database_used_through_the_window_logic_reopens(self):
        path = self.folder / "used.db"
        self.active.open(path, create=True)
        first, second = (self.active.create_task("Task", "Text", role.value) for role in Role)
        self.active.dispatch(first.id)
        self.active.record_quota("claude", "suspected_exhausted", "2999-01-31T18:00+02:00", True)
        self.active.requeue(first.id)
        self.active.dispatch(first.id)
        self.active.record_quota("claude", "available", "", False)
        self.active.requeue(first.id)
        self.active.dispatch(first.id)
        self.active.cancel(second.id)
        tasks = self.active.tasks()
        self.active.open(path, create=False)
        self.assertEqual(self.active.tasks(), tasks)
        self.assertEqual([task.status for task in tasks], [Status.COMPLETED, Status.CANCELLED])

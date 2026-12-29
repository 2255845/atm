"""Operations, migration and notices: what is known after an error, a crash or a restart.

Errors are put at exact places with a proxy around the real connection. "saved" runs the real COMMIT and then reports an
error, "lost" undoes the transaction and reports the same error. The answers are always compared with what a separate
connection finds. Crashes are real: a child process ends at once.
"""
import contextlib
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import weakref
from datetime import datetime
from pathlib import Path
from unittest import mock

from atm_app import store as storage
from atm_app.model import SIMULATED, Kind, Phase, State, Status
from atm_app.presenter import Line, Report
from atm_app.service import Service
from atm_app.store import (NOTICE, SCHEMA, SCHEMA_V1, Copy, DamagedDatabase, NeedsMigration, NeedsRecovery,
                           OpenOperation, Outcome, Store, clean, create_database, create_new, migrate_database,
                           recover_database, write_notice)

from .test_core import APP, Fake, FileCase

TIME = "2026-01-01T00:00:00.000000+00:00"


class Faulty:
    """A connection that fails at chosen COMMITs, counted from 1: {2: "saved"}. "die" ends the process."""

    def __init__(self, db: sqlite3.Connection, faults: dict[int, str]) -> None:
        self.db, self.faults, self.commits = db, faults, 0

    def __getattr__(self, name):
        return getattr(self.db, name)

    def execute(self, sql, *values):
        if sql != "COMMIT":
            return self.db.execute(sql, *values)
        self.commits += 1
        fault = self.faults.get(self.commits, "")
        if fault == "die before":
            os._exit(7)
        self.db.execute("ROLLBACK" if fault == "lost" else "COMMIT")
        if fault == "die after":
            os._exit(7)
        if fault:
            raise sqlite3.OperationalError("disk I/O error")


class Display:
    """A surface that shows what it is given, for a store without a window. It notices every change, as the field does."""

    def __init__(self) -> None:
        self.count, self.text, self.seen = 0, "", True

    def __setattr__(self, name: str, value: object) -> None:
        if name in ("text", "seen"):
            self.count += 1
        super().__setattr__(name, value)

    def changes(self) -> int:
        return self.count

    def show(self, text: str, good: bool) -> None:
        self.text = text

    def read(self) -> str:
        return self.text

    def visible(self) -> bool:
        return self.seen


PRESENTERS: weakref.WeakKeyDictionary = weakref.WeakKeyDictionary()  # a store gives out only one


def presenter(store: Store):
    if store not in PRESENTERS:
        PRESENTERS[store] = store.presenter(Display())
    return PRESENTERS[store]


def see(store: Store, *tokens: str) -> None:
    """Show these operations, or all that the store knows, and mark them as seen, as the window does."""
    known = store.recent | {each.token: each for each in store.snapshot().operations}
    lines = [Line(f"операция {token}", (known[token],)) for token in tokens or store.recent]
    shown = presenter(store)
    shown.acknowledge(shown.show(Report(tuple(lines))))


class OperationCase(FileCase):
    # action: number of COMMITs, and the statuses that the change adds to the history
    ACTIONS = {"project": 2, "task": 2, "assign": 2, "run": 3, "failed run": 3, "stopped run": 3, "interrupt": 2}

    def prepare(self, action: str) -> int:
        """A project, and a task in the state that the action needs. Everything is acknowledged."""
        self.fresh()
        self.path = self.folder / "atm.db"
        self.open()
        self.store.create_project("П")
        task = self.store.create_task(1, "Задача", "").id if action not in ("project", "task") else 0
        if action in ("run", "failed run", "stopped run", "interrupt"):
            self.service.assign(task)
        if action == "interrupt":
            self.leave_running(task)
        if self.store.recent:
            see(self.store)
        return task

    @staticmethod
    def perform(store: Store, action: str) -> object:
        outcome = {"failed run": RuntimeError("сбой"), "stopped run": KeyboardInterrupt()}.get(action, SIMULATED)
        service = Service(store, Fake(outcome))
        return {"project": lambda: store.create_project("Новый"), "task": lambda: store.create_task(1, "Новая", "x"),
                "assign": lambda: service.assign(1), "interrupt": lambda: service.mark_interrupted(1)}.get(
                    action, lambda: service.simulate(1))()

    def rows(self, sql: str) -> list[tuple]:
        db = sqlite3.connect(self.path)
        try:
            return db.execute(sql).fetchall()
        finally:
            db.close()

    def counts(self) -> tuple[int, ...]:
        return tuple(self.rows(f"SELECT count(*) FROM {table}")[0][0] for table in ("projects", "tasks", "events"))

    def states(self) -> list[tuple]:
        return self.rows("SELECT kind, state FROM operations WHERE acknowledged = 0 ORDER BY id")

    def expected(self, action: str, last: int) -> tuple[tuple[int, ...], list[tuple]]:
        """New rows and operations if the COMMITs up to this one have worked and nothing followed but the fence."""
        first = {"failed run": "start", "stopped run": "start", "run": "start"}.get(action, action)
        if last < 1:
            return (0, 0, 0), []
        if last == 1:
            return (0, 0, 0), [(first, "abandoned")]
        added = {"project": (1, 0, 0), "task": (0, 1, 1)}.get(action, (0, 0, last - 1))
        return added, [(first, "applied")] + (
            [("outcome", "applied" if last == 3 else "abandoned")] if first == "start" else [])

    def check(self, action: str, before: tuple[int, ...], last: int) -> None:
        added, states = self.expected(action, last)
        self.assertEqual(tuple(b - a for a, b in zip(before, self.counts())), added)
        self.assertEqual(self.states(), states)

    def child(self, code: str, *args: object, **options) -> subprocess.Popen:
        code = ("import os, sqlite3, sys\nfrom pathlib import Path\nfrom atm_app.store import *\n"
                "from atm_app import store as storage\nfrom tests.test_operations import Faulty, OperationCase\n"
                "storage.SIDECAR_WAIT = 0\n" + code)
        # The child writes Russian text, and what it uses by default depends on the version of Python and on Windows
        return subprocess.Popen([sys.executable, "-B", "-X", "utf8", "-c", code, *map(str, args)], cwd=APP, text=True,
                                encoding="utf-8", stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, **options)

    def restart(self) -> None:
        """Start ATM again. If the crash has left a journal, go on with the recovered copy, as the user would."""
        try:
            self.open()
        except NeedsRecovery:
            self.path = recover_database(self.path).path
            self.open()


class BoundaryOfCommitTest(OperationCase):
    def each(self, body, *faults: str) -> None:
        for action, commits in self.ACTIONS.items():
            for number in range(1, commits + 1):
                for fault in faults:
                    with self.subTest(action=action, commit=number, fault=fault):
                        self.prepare(action)
                        body(action, number, fault)

    def fails(self, action: str) -> None:
        with self.assertRaises((sqlite3.OperationalError, KeyboardInterrupt)):
            self.perform(self.store, action)

    def test_error_at_every_commit_gets_an_exact_answer(self):
        def body(action: str, number: int, fault: str) -> None:
            before, real = self.counts(), self.store._db
            self.store._db = Faulty(real, {number: fault})
            self.fails(action)
            self.store._db = real
            last = number if fault == "saved" else number - 1
            self.check(action, before, last)
            known = [(each.kind.value, each.state.value) for each in self.store.recent.values()]
            stored = self.expected(action, last)[1]
            self.assertEqual(known[:len(stored)], stored)
            self.assertEqual({state for _, state in known[len(stored):]}, {"abandoned"} if len(known) > len(stored)
                             else set())  # never recorded counts as not saved
            if last < 2:
                self.perform(self.store, action) if action != "stopped run" else self.fails(action)
                self.assertEqual(tuple(b - a for a, b in zip(before, self.counts())),
                                 self.expected(action, self.ACTIONS[action])[0])

        self.each(body, "saved", "lost")

    def test_nothing_can_be_changed_until_the_answer_is_known(self):
        def body(action: str, number: int, fault: str) -> None:
            before, real = self.counts(), self.store._db
            self.store._db = faulty = Faulty(real, {number: fault})
            with mock.patch.object(self.store, "settle", side_effect=sqlite3.OperationalError("still broken")):
                self.fails(action)
            waiting = [each for each in self.store.recent.values() if not each.settled]
            self.assertTrue(waiting)
            self.assertTrue(any(each.state is None for each in waiting))
            # The first transaction does not send the change
            self.assertIs(waiting[0].phase, Phase.COMMITTING if number > 1 else Phase.REQUESTED)
            after = self.counts()
            for other in self.ACTIONS:
                with self.assertRaises(Exception):
                    self.perform(self.store, other)
            self.store._db = real
            self.assertEqual(self.counts(), after)
            self.assertEqual(faulty.commits, number)
            for _ in range(2):  # settling twice is the same as once
                self.store.settle()
                self.check(action, before, number if fault == "saved" else number - 1)
            self.store.create_project("После")

        self.each(body, "saved", "lost")

    def test_error_of_the_fence_is_not_an_answer(self):
        for fault in ("saved", "lost"):
            for second in ("saved", "lost"):
                with self.subTest(change=fault, fence=second):
                    self.prepare("task")
                    before, real = self.counts(), self.store._db
                    self.store._db = Faulty(real, {2: fault, 3: second, 4: second})
                    self.fails("task")
                    (each,) = self.store.recent.values()
                    self.assertIsNone(each.state)
                    with self.assertRaises(sqlite3.OperationalError):
                        self.store.settle()
                    self.assertFalse(next(iter(self.store.recent.values())).settled)
                    self.store.settle()
                    self.store._db = real
                    self.check("task", before, 2 if fault == "saved" else 1)

    def test_ctrl_c_right_after_commit_is_not_called_unsaved(self):
        self.prepare("task")
        before, remember = self.counts(), storage.replace

        def stop(operation, **changes):
            if changes.get("state") is State.APPLIED:
                raise KeyboardInterrupt
            return remember(operation, **changes)

        with mock.patch.object(storage, "replace", stop), self.assertRaises(KeyboardInterrupt):
            self.perform(self.store, "task")
        self.check("task", before, 2)
        self.assertIs(next(iter(self.store.recent.values())).state, State.APPLIED)

    def test_process_that_dies_at_any_commit(self):
        code = ("store = Store(Path(sys.argv[1]))\nstore._db = Faulty(store._db, {int(sys.argv[3]): sys.argv[4]})\n"
                "OperationCase.perform(store, sys.argv[2])")
        def body(action: str, number: int, fault: str) -> None:
            before = self.counts()
            self.store.close()
            child = self.child(code, self.path, action, number, fault)
            errors = child.communicate(timeout=60)[1]
            self.assertEqual(child.returncode, 7, errors)
            self.restart()
            last = number if fault == "die after" else number - 1
            added, states = self.expected(action, last)
            self.assertEqual(tuple(b - a for a, b in zip(before, self.counts())), added)
            shown = self.store.snapshot().operations
            finished = last == self.ACTIONS[action] or not last
            self.assertEqual([each.settled for each in shown], [True] * (len(states) - (not finished))
                             + [False] * (not finished))
            if not finished:
                for other in self.ACTIONS:  # no way around the open operation, not even for the same request
                    with self.assertRaises(Exception):
                        self.perform(self.store, other)
                self.assertEqual(tuple(b - a for a, b in zip(before, self.counts())), added)
                self.store.adopt(shown[-1])
                self.store.settle()
            self.check(action, before, last)
            if last < 2:
                self.perform(self.store, action) if action != "stopped run" else self.fails(action)
                self.assertEqual(tuple(b - a for a, b in zip(before, self.counts())),
                                 self.expected(action, self.ACTIONS[action])[0])
            elif action in ("run", "failed run", "stopped run") and last == 2:
                self.assertIs(self.store.task(1).status, Status.RUNNING)
                self.assertIs(self.service.mark_interrupted(1).status, Status.INTERRUPTED)

        self.each(body, "die before", "die after")

    def test_commit_refused_by_a_reader_is_rolled_back(self):
        self.prepare("task")
        reader = sqlite3.connect(self.path, isolation_level=None)
        self.addCleanup(reader.close)
        self.store._db.execute("PRAGMA busy_timeout = 0")
        before = self.counts()
        apply = self.store._apply

        def held(*args):
            reader.execute("BEGIN")
            reader.execute("SELECT * FROM projects").fetchall()
            # On Linux closing any descriptor of the file in this process would drop the reader's lock
            with mock.patch.object(self.store, "_check_files"):
                return apply(*args)

        with mock.patch.object(self.store, "_apply", held), self.assertRaisesRegex(sqlite3.OperationalError, "locked"):
            self.perform(self.store, "task")
        self.assertFalse(self.store._db.in_transaction)
        (each,) = self.store.recent.values()
        self.assertIs(each.state, State.INTENT)
        reader.execute("COMMIT")
        self.store.settle()
        self.check("task", before, 1)

    def test_transaction_that_cannot_be_rolled_back_keeps_everybody_out(self):
        self.prepare("task")
        before, real = self.counts(), self.store._db

        class Stuck(Faulty):
            def execute(self, sql, *values):
                if sql == "ROLLBACK" or sql == "COMMIT" and self.db.execute(
                        "SELECT count(*) FROM tasks").fetchone()[0]:
                    raise sqlite3.OperationalError("disk I/O error")
                return self.db.execute(sql, *values)

        self.store._db = Stuck(real, {})
        self.fails("task")
        self.assertTrue(real.in_transaction)
        for _ in range(2):
            with self.assertRaisesRegex(OpenOperation, "прежняя запись не завершена"):
                self.store.settle()
        # The checks above must not have dropped the lock: a fence of another process cannot be granted
        code = ("try: sqlite3.connect(sys.argv[1], timeout=0, isolation_level=None).execute('BEGIN IMMEDIATE')\n"
                "except sqlite3.OperationalError as error: print(error)")
        self.assertEqual(self.child(code, self.path).communicate(timeout=60)[0].strip(), "database is locked")
        self.store.close()
        self.restart()
        self.store.adopt(self.store.snapshot().operations[-1])
        self.store.settle()
        self.check("task", before, 1)

    @unittest.skipUnless(sys.platform == "linux", "file size limits")
    def test_real_write_error_of_commit(self):
        code = ("import resource, signal\nsignal.signal(signal.SIGXFSZ, signal.SIG_IGN)\n"
                "store = Store(Path(sys.argv[1]))\nold = resource.getrlimit(resource.RLIMIT_FSIZE)\napply = store._apply\n"
                "class Limited(Faulty):\n"
                "    def execute(self, sql, *values):\n"
                "        if sql == 'COMMIT': resource.setrlimit(resource.RLIMIT_FSIZE,"
                " (os.stat(sys.argv[1]).st_size, old[1]))\n"
                "        try: return self.db.execute(sql, *values)\n"
                "        finally: resource.setrlimit(resource.RLIMIT_FSIZE, old)\n"
                "def limited(*args):\n    store._db = Limited(store._db, {})\n    return apply(*args)\n"
                "store._apply = limited\n"
                "try: store.create_task(1, 'Новая', 'x' * 50000)\n"
                "except sqlite3.OperationalError as error: print(error.sqlite_errorname)\n"
                "store._db = store._db.db\nstore.settle()\nprint(*[each.state.value for each in store.recent.values()])")
        self.prepare("task")
        before = self.counts()
        self.store.close()
        output, errors = self.child(code, self.path).communicate(timeout=60)
        self.assertEqual(output.split(), ["SQLITE_IOERR_WRITE", "abandoned"], errors)
        self.restart()
        self.check("task", before, 1)


class WindowsTest(OperationCase):
    """Several windows. Whoever gets the write lock first decides, and the other one learns it."""

    PAUSED = ("store = Store(Path(sys.argv[1]))\napply = store._apply\n"
              "def paused(*args):\n    print('ready', flush=True)\n    sys.stdin.readline()\n    return apply(*args)\n"
              "store._apply = paused\n"
              "try: OperationCase.perform(store, sys.argv[2])\nexcept Exception as error: print(error)\n"
              "print(*[each.state.value for each in store.recent.values()])")

    def test_change_that_comes_after_the_fence_is_refused(self):
        for action in ("project", "task", "assign", "run", "interrupt"):
            with self.subTest(action):
                self.prepare(action)
                before = self.counts()
                child = self.child(self.PAUSED, self.path, action)
                self.assertEqual(child.stdout.readline(), "ready\n")
                (each,) = self.store.snapshot().operations
                self.assertIs(each.state, State.INTENT)
                with self.assertRaises(OpenOperation):
                    self.perform(self.store, "project")
                self.store.adopt(each)
                self.store.settle()
                self.perform(self.store, action)
                after = self.counts()
                output, errors = child.communicate("\n", timeout=60)
                self.assertEqual(output.splitlines(), ["операцию закрыло другое окно ATM", "abandoned"], errors)
                self.assertEqual(self.counts(), after)
                self.assertEqual(tuple(b - a for a, b in zip(before, after)),
                                 self.expected(action, self.ACTIONS[action])[0])

    def test_fence_waits_for_a_change_that_is_being_committed(self):
        code = ("store = Store(Path(sys.argv[1]))\n"
                "class Slow(Faulty):\n"
                "    def execute(self, sql, *values):\n"
                "        if sql == 'COMMIT':\n"
                "            self.commits += 1\n"
                "            if self.commits == 2: print('ready', flush=True); sys.stdin.readline()\n"
                "        return self.db.execute(sql, *values)\n"
                "store._db = Slow(store._db, {})\nOperationCase.perform(store, 'task')")
        self.prepare("task")
        before = self.counts()
        child = self.child(code, self.path)
        self.assertEqual(child.stdout.readline(), "ready\n")
        token = sqlite3.connect(f"{self.path.as_uri()}?mode=ro", uri=True)
        (found,) = token.execute("SELECT token FROM operations WHERE state = 'intent'").fetchone()
        token.close()
        self.store.adopt(storage.Operation(found, Kind.TASK, "Новая", None, 1))
        self.store._db.execute("PRAGMA busy_timeout = 0")
        with self.assertRaises((ValueError, sqlite3.OperationalError)):  # the journal is there and the lock is held
            self.store.settle()
        with mock.patch.object(self.store, "_check_files"), self.assertRaisesRegex(sqlite3.OperationalError, "locked"):
            self.store.settle()
        self.assertIsNone(self.store.recent[found].state)
        self.assertEqual(child.communicate("\n", timeout=60)[1], "")
        self.store.settle()
        self.assertIs(self.store.recent[found].state, State.APPLIED)
        self.check("task", before, 2)

    def test_fence_leaves_the_operations_of_others_alone(self):
        """Its own first transaction was lost, and another window has opened an operation since."""
        self.prepare("task")
        other = Store(self.path)
        self.addCleanup(other.close)
        real = self.store._db
        self.store._db = Faulty(real, {1: "lost"})
        with mock.patch.object(self.store, "settle", side_effect=sqlite3.OperationalError("busy")), \
                self.assertRaises(sqlite3.OperationalError):
            self.perform(self.store, "task")
        self.store._db = real
        theirs = other._intend(Kind.TASK, "Чужая", lambda: None, 1)
        self.store.settle()
        self.assertEqual([each.state for each in self.store.recent.values()], [State.ABANDONED])
        self.assertEqual([(each.token, each.state) for each in self.store.snapshot().operations],
                         [(theirs.token, State.INTENT)])

    def test_equal_requests_at_the_same_time_are_told_apart(self):
        """The rows are identical, down to the number. Only the token tells whose they are."""
        for action in ("project", "task"):
            with self.subTest(action), mock.patch.object(storage, "now", return_value=TIME):
                self.prepare(action)
                other = Store(self.path)
                self.addCleanup(other.close)
                real, before = self.store._db, self.counts()
                seen = []
                self.store._db = Faulty(real, {2: "lost"})
                add = self.store._db.execute

                def execute(sql, *values):
                    if sql == "COMMIT":
                        seen.append([row[:] for row in real.execute(
                            f"SELECT * FROM {action}s ORDER BY id DESC LIMIT 1")])
                    return add(sql, *values)

                self.store._db.execute = execute
                with self.assertRaises(sqlite3.OperationalError):
                    self.perform(self.store, action)
                self.store._db = real
                self.perform(other, action)
                self.assertEqual(self.rows(f"SELECT * FROM {action}s ORDER BY id DESC LIMIT 1"), seen[1])
                self.store.settle()
                (mine,), (theirs,) = self.store.recent.values(), other.recent.values()
                self.assertEqual((mine.state, theirs.state), (State.ABANDONED, State.APPLIED))
                self.assertEqual(tuple(b - a for a, b in zip(before, self.counts())), self.expected(action, 2)[0])
                other.close()  # Windows does not remove a file that is open

    def test_equal_task_from_another_window_is_refused_until_it_has_been_seen(self):
        self.prepare("task")
        other = Store(self.path)
        self.addCleanup(other.close)
        self.store.snapshot(1)
        self.store.create_task(1, "Новая", "x"), self.store.create_task(1, "Новая", "x")  # on purpose: allowed
        self.store.create_task(1, "Задача", "")
        with self.assertRaisesRegex(ValueError, "такая же задача #1 появилась в другом окне"):
            other.create_task(1, " Новая ", "x\n")
        self.assertEqual(self.counts()[1], 3)
        self.assertEqual(self.rows("SELECT count(*) FROM operations WHERE state = 'intent'"), [(0,)])
        other.create_task(1, "Новая", "другое описание")
        other.snapshot(1)
        self.assertEqual(other.create_task(1, "Новая", "x").id, 5)

    def test_equal_task_that_appears_between_the_two_transactions_is_refused(self):
        self.prepare("task")
        intend = self.store._intend

        def late(*args):
            operation = intend(*args)
            self.corrupt("INSERT INTO tasks SELECT 1, 1, 'Новая', 'x', NULL, 'created', NULL, NULL, '%s', '%s'"
                         % (TIME, TIME), "INSERT INTO events VALUES(1, 1, '%s', NULL, 'created', 'x')" % TIME,
                         "UPDATE operations SET id = 3 WHERE id = 2",
                         "INSERT INTO operations SELECT 2, printf('%032d', 2), 'task', 'Новая', 'applied', 1, 1, 1, 1")
            return operation

        with mock.patch.object(self.store, "_intend", late), self.assertRaisesRegex(ValueError, "такая же задача"):
            self.perform(self.store, "task")
        self.assertEqual(self.counts()[1], 1)

    def test_processes_with_an_old_screen_create_one_task(self):
        code = ("store = Store(Path(sys.argv[1]))\nstorage.SIDECAR_WAIT = 30\nprint('ready', flush=True)\n"
                "sys.stdin.readline()\n"
                "while True:\n"
                "    try: store.create_task(1, 'Новая', 'x'); print('created'); break\n"
                "    except OpenOperation: store.settle()\n"
                "    except ValueError as error: print('refused' if 'такая же' in str(error) else error); break")
        self.prepare("task")
        children = [self.child(code, self.path) for _ in range(4)]
        for each in children:
            self.assertEqual(each.stdout.readline(), "ready\n")
        for each in children:
            each.stdin.write("\n")
            each.stdin.flush()
        results = [each.communicate(timeout=120) for each in children]
        self.assertEqual(sorted(output.strip() for output, _ in results), ["created"] + ["refused"] * 3, results)
        self.assertEqual(self.counts(), (1, 1, 1))


class RestartTest(OperationCase):
    def test_results_are_kept_until_they_are_acknowledged(self):
        self.prepare("run")
        self.perform(self.store, "run")
        self.perform(self.store, "project")
        self.store.close()
        for _ in range(2):
            self.open()
            shown = self.store.snapshot().operations
            self.assertEqual([(each.kind, each.state, each.project_id, each.task_id, each.result) for each in shown], [
                (Kind.START, State.APPLIED, 1, 1, Status.RUNNING), (Kind.OUTCOME, State.APPLIED, 1, 1, Status.COMPLETED),
                (Kind.PROJECT, State.APPLIED, 2, None, None)])
            real = self.store._db
            self.store._db = Faulty(real, {1: "lost"})
            with self.assertRaises(sqlite3.OperationalError):
                self.store._mark_seen(tuple(shown))
            self.store._db = real
            self.store.close()
        self.open()
        counts = self.counts()
        for _ in range(2):
            self.store._mark_seen(tuple(shown))
        self.assertEqual((self.store.snapshot().operations, self.counts()), ([], counts))

    def test_open_operation_next_to_finished_ones(self):
        self.prepare("project")
        self.perform(self.store, "project")
        operation = self.store._intend(Kind.TASK, "Новая", lambda: None, 1)
        self.reopen()
        shown = self.store.snapshot().operations
        self.assertEqual([each.state for each in shown], [State.APPLIED, State.INTENT])
        with self.assertRaises(OpenOperation):
            self.store._mark_seen(tuple(shown))
        self.assertEqual(len(self.store.snapshot().operations), 2)  # one open operation refuses them all
        see(self.store, *(each.token for each in shown))  # a report may show it, but only the final one is marked
        self.assertEqual([each.token for each in self.store.snapshot().operations], [operation.token])
        self.store.adopt(shown[1])
        self.store.settle()
        self.perform(self.store, "task")

    def test_journal_and_open_operation_together(self):
        self.prepare("task")
        self.store._intend(Kind.TASK, "Новая", lambda: None, 1)
        self.store.close()
        old = self.path
        self.crash_inside()
        with self.assertRaises(NeedsRecovery):
            Store(old)
        self.restart()
        self.assertNotEqual(self.path, old)
        (each,) = self.store.snapshot().operations
        self.assertIs(each.state, State.INTENT)
        self.store.adopt(each)
        self.store.settle()
        self.perform(self.store, "task")
        self.assertEqual(self.counts(), (1, 1, 1))

    def crash_inside(self) -> None:
        code = ("db = sqlite3.connect(sys.argv[1], isolation_level=None)\ndb.execute('PRAGMA cache_size = 2')\n"
                "db.execute('BEGIN IMMEDIATE')\ndb.execute('PRAGMA user_version = 3')\n"
                "token = db.execute('SELECT token FROM operations ORDER BY id DESC').fetchone()[0]\n"
                "db.create_function('atm_writer', -1, lambda *row: token)\n"
                "db.create_function('atm_row', -1, lambda *row: 1)\n"
                "for i in range(400): db.execute('INSERT INTO tasks(project_id, title, description, status, created_at,"
                " updated_at) VALUES(1, ?, ?, ?, ?, ?)', (f'{i}', 'y' * 900, 'created', 'x', 'x'))\nos._exit(7)")
        child = self.child(code, self.path)
        child.communicate(timeout=60)
        self.assertEqual(child.returncode, 7)

    def test_description_is_short_and_safe(self):
        self.store.create_project("П")
        self.store.create_task(1, "a\u202e\x07b\u200b" + "я" * 5000, "")
        subject = self.store.snapshot().operations[-1].subject
        self.assertEqual(subject, "a b " + "я" * 75 + "…")
        for text in ("\u200b", "  x\r\ny ", "\ufeff\u2028", "я" * 79 + " z", "x" * 81, "😀" * 90, "\u00ad" * 3):
            with self.subTest(ascii(text)):
                self.assertEqual(clean(clean(text)), clean(text))  # or a stored one could not be checked
                self.assertLessEqual(len(clean(text)), 80)


class ConstraintTest(OperationCase):
    """The rules are in the database, so they also hold for a program that skips ATM's own checks."""

    def test_rules_of_the_table(self):
        self.prepare("task")
        self.perform(self.store, "task")
        self.store._intend(Kind.TASK, "открыта", lambda: None, 1)
        insert = "INSERT INTO operations(token, kind, subject, state, project_id, task_id) VALUES"
        token = "f" * 32
        others = [sql for sql in SCHEMA if "_authorized" in sql or "atm_row" in sql]  # these rules hold even without them
        self.raw(*(f"DROP TRIGGER {sql.split()[2]}" for sql in others))
        for sql in (f"{insert}('{token}', 'task', 'x', 'intent', 1, NULL)",  # a second open one
                    f"INSERT OR REPLACE{insert[6:]}('{token}', 'task', 'x', 'intent', 1, NULL)",
                    "UPDATE operations SET state = 'intent', event_id = NULL, task_id = NULL WHERE id = 2",
                    "UPDATE operations SET state = 'abandoned', event_id = NULL, task_id = NULL WHERE id = 2",
                    "UPDATE operations SET event_id = NULL WHERE id = 2", "UPDATE operations SET token = 'x'",
                    "UPDATE operations SET subject = 'x'", "UPDATE operations SET kind = 'project' WHERE id = 2",
                    "UPDATE operations SET acknowledged = 0 WHERE id = 1", "DELETE FROM operations",
                    "UPDATE operations SET acknowledged = 1 WHERE state = 'intent'",
                    "UPDATE operations SET state = 'applied' WHERE state = 'intent'",
                    "UPDATE OR REPLACE operations SET state = 'applied', task_id = 1, event_id = 1"
                    " WHERE state = 'intent'"):
            with self.subTest(sql), self.assertRaises(sqlite3.IntegrityError):
                self.store._db.execute(sql)
        self.store._db.execute("UPDATE operations SET state = 'abandoned' WHERE state = 'intent'")
        for sql in (f"{insert}('{token}', 'task', 'x', 'applied', 1, 1)",
                    f"{insert}('{token}', 'task', 'x', 'abandoned', 1, NULL)",
                    f"{insert}('{token}', 'other', 'x', 'intent', 1, NULL)",
                    f"{insert}('{'F' * 32}', 'task', 'x', 'intent', 1, NULL)",
                    f"{insert}('{token}', 'task', '{'x' * 81}', 'intent', 1, NULL)",
                    f"{insert}('{token}', 'task', 'x', 'intent', NULL, NULL)",
                    f"{insert}('{token}', 'assign', 'x', 'intent', 1, NULL)",
                    f"{insert}('{token}', 'task', 'x', 'intent', 99, NULL)",
                    f"INSERT OR REPLACE{insert[6:]}((SELECT token FROM operations WHERE id = 1), 'project', 'x',"
                    " 'intent', NULL, NULL)"):
            with self.subTest(sql), self.assertRaises(sqlite3.IntegrityError):
                self.store._db.execute(sql)
        self.raw(*others)
        self.store.snapshot()

    def test_change_without_an_operation_is_refused_by_the_database(self):
        """What any program does that does not know atm_writer."""
        self.prepare("assign")
        for sql in (f"INSERT INTO projects(name, created_at) VALUES('x', '{TIME}')",
                    "INSERT INTO tasks(project_id, title, description, status, created_at, updated_at)"
                    f" VALUES(1, 'x', '', 'created', '{TIME}', '{TIME}')",
                    "UPDATE tasks SET status = 'assigned', assignee = 'x'",
                    f"INSERT INTO events(task_id, at, from_status, to_status, note) VALUES(1, '{TIME}', 'created',"
                    " 'assigned', '')"):
            with self.subTest(sql), self.assertRaisesRegex(sqlite3.OperationalError, "atm_(writer|row)"):
                self.raw(sql)

    def test_contradictory_operations_stop_everything(self):
        self.prepare("run")
        self.perform(self.store, "run")
        self.store.create_task(1, "Вторая", "")
        self.assertRaises(sqlite3.IntegrityError, self.corrupt,  # two open ones cannot even be stored
                          "UPDATE operations SET state = 'intent', event_id = NULL, task_id = NULL WHERE id IN (2, 6)")
        self.store.close()  # 1 project, 2 task, 3 assign, 4 start, 5 outcome, 6 task; events 1-5
        good = self.path.read_bytes()
        cases = {
            "gap": ("UPDATE operations SET id = 9 WHERE id = 6", "операция #9"),
            "unknown state": ("UPDATE operations SET state = 'done' WHERE id = 3", "операция #3: в поле state неизвестное"),
            "unknown kind": ("UPDATE operations SET kind = 'x' WHERE id = 3", "операция #3: в поле kind неизвестное"),
            "bytes": ("UPDATE operations SET subject = x'41' WHERE id = 3", "операция #3: в поле subject не текст"),
            "event of another task": ("UPDATE operations SET task_id = 2 WHERE id = 3", "операция #3: событие #2"),
            "event of another kind": ("UPDATE operations SET kind = 'interrupt' WHERE id = 3", "операция #3: событие"),
            "missing event": ("UPDATE operations SET event_id = 77 WHERE id = 6", "операция #6: она ссылается на запись #77 в events"),
            "wrong project": ("UPDATE operations SET project_id = 2 WHERE id = 6", "операция #6: нет проекта #2"),
            "missing task": ("UPDATE operations SET state = 'abandoned', event_id = NULL, kind = 'assign',"
                             " task_id = 9 WHERE id = 6", "операция #6: задача #9"),
            "open but already done": ("UPDATE operations SET state = 'intent', event_id = NULL, kind = 'assign',"
                                      " task_id = 1, subject = 'Задача' WHERE id = 6", "операция #6: она открыта"),
            "start without outcome": ("UPDATE operations SET kind = 'interrupt', state = 'abandoned',"
                                      " event_id = NULL WHERE id = 5", "операция #5: итог симуляции"),
            "outcome without start": ("UPDATE operations SET kind = 'interrupt', state = 'abandoned',"
                                      " event_id = NULL WHERE id = 4", "операция #5: она ссылается на запись #4"),
            "change without an operation": ("UPDATE operations SET state = 'abandoned', event_id = NULL,"
                                            " task_id = NULL WHERE id = 6", "последняя запись в tasks имеет номер 2"),
            "project without an operation": (f"INSERT INTO projects VALUES(2, 'x', '{TIME}')", "последняя запись в projects имеет номер 2"),
            "out of order": ("UPDATE operations SET event_id = NULL, state = 'abandoned', task_id = NULL WHERE id = 2; "
                             "INSERT INTO operations SELECT 7, printf('%032d', 7), 'task', subject, 'applied', 1, 1, 1, 0"
                             " FROM operations WHERE id = 2", "операция #3: она ссылается на запись #2"),
        }
        for name, (sql, place) in cases.items():
            with self.subTest(name):
                self.path.write_bytes(good)
                self.corrupt(*sql.split("; "))
                before = self.path.read_bytes()
                with self.assertRaisesRegex(DamagedDatabase, f"повреждены.*{place}"):
                    Store(self.path)
                self.assertEqual(self.path.read_bytes(), before)
        self.path.write_bytes(good)
        self.open()

    def test_start_without_an_outcome_at_the_end_is_refused(self):
        self.prepare("run")
        self.leave_running(1)
        self.corrupt("DELETE FROM operations WHERE id = (SELECT max(id) FROM operations)")
        with self.assertRaisesRegex(DamagedDatabase, "нет операции итога"):
            self.store.snapshot()

    def test_settings_of_the_connection(self):
        self.assertEqual([self.store._db.execute(f"PRAGMA {name}").fetchone()[0]
                          for name in ("journal_mode", "synchronous", "foreign_keys")], ["delete", 3, 1])


class MigrationTest(FileCase):
    def old(self) -> bytes:
        """A database as T1, T2 and T3 have written it, with every status in it and a simulation left running."""
        self.fresh()
        db = sqlite3.connect(":memory:", isolation_level=None)
        script = (Path(__file__).parent / "t1_database.sql").read_text(encoding="utf-8")
        db.executescript(script)
        self.assertEqual({row[0] for row in db.execute("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL")},
                         set(SCHEMA_V1))
        image = db.serialize()
        db.close()
        target = sqlite3.connect(self.path)
        source = sqlite3.connect(":memory:")
        source.deserialize(image)
        source.backup(target)
        source.close(), target.close()
        return self.path.read_bytes()

    @staticmethod
    def content(path: Path) -> list:
        db = sqlite3.connect(path)
        try:
            return [db.execute(f"SELECT * FROM {table} ORDER BY id").fetchall()
                    for table in ("projects", "tasks", "events")]
        finally:
            db.close()

    def backups(self) -> list[Path]:
        return sorted(self.folder.glob("atm-v1-backup-*.db"))

    def test_old_database_is_not_even_opened_without_consent(self):
        self.old()
        with self.no_sqlite(), self.assertRaises(NeedsMigration):
            Store(self.path)

    def test_everything_is_kept_and_the_copy_is_exact(self):
        image = self.old()
        content = self.content(self.path)
        done = migrate_database(self.path)
        self.assertEqual((done.outcome, done.verified, done.copy, done.problems), (Outcome.SUCCESS, True, Copy.EQUAL, ()))
        self.assertEqual(done.counts, tuple(map(len, content)))
        self.assertEqual(self.backups(), [done.backup])
        self.assertEqual(set(self.files()), {"atm.db", done.backup.name})
        self.assertEqual(done.backup.read_bytes(), image)
        self.assertEqual((self.content(self.path), self.content(done.backup)), (content, content))
        self.open()
        running = next(row[0] for row in content[1] if row[5] == "running")
        self.assertIs(self.service.mark_interrupted(running).status, Status.INTERRUPTED)
        self.reopen()
        with self.assertRaisesRegex(ValueError, "уже новой версии"):
            migrate_database(self.path)

    def refused(self, reason: str, image: bytes, copies: int) -> None:
        """Nothing is changed. Without a new copy that is an error, and with one a result that names it."""
        before = self.backups()
        if copies == len(before):
            with self.assertRaisesRegex(ValueError, reason):
                migrate_database(self.path)
        else:
            done = migrate_database(self.path)
            self.assertEqual((done.outcome, done.verified, done.counts), (Outcome.FAILED, False, ()))
            self.assertRegex("; ".join(done.problems), reason)
            self.assertEqual([done.backup], [each for each in self.backups() if each not in before])
            self.assertIs(done.copy, Copy.EQUAL if done.backup.read_bytes() == image else Copy.DIFFERENT)
        self.assertEqual(self.path.read_bytes(), image)
        self.assertEqual(len(self.backups()), copies)
        with self.assertRaises(NeedsMigration):
            Store(self.path)

    def test_no_change_without_a_verified_copy(self):
        image = self.old()
        with mock.patch.object(storage, "create_new", side_effect=ValueError("no space")):
            self.refused("no space", image, 0)
        with mock.patch.object(storage.os, "link", side_effect=OSError("not supported")):
            self.refused("жёсткие ссылки", image, 0)
        with mock.patch.object(storage, "connect", side_effect=[storage.connect(self.path), OSError("unreadable")]):
            self.refused("не прошла проверку.*unreadable", image, 1)
        check = storage.check_database
        with mock.patch.object(storage, "check_database", side_effect=[None, DamagedDatabase("copy is damaged")]):
            self.refused("не прошла проверку.*copy is damaged", image, 2)
        self.assertIs(storage.check_database, check)
        publish = storage.publish
        with mock.patch.object(storage, "publish", lambda path, data: publish(path, data[:-1] + b"x")):
            self.refused("не прошла проверку", image, 3)
        with mock.patch.object(storage, "sync_folder", side_effect=OSError("no sync")):
            self.refused("не прошла проверку.*no sync", image, 4)
        with mock.patch.object(storage, "publish", lambda path, data: publish(path, data[:96] + b"\0" * 4 + data[100:])):
            self.refused("копия отличается", image, 5)  # a complete database, but not this one

    def test_existing_copy_is_never_replaced(self):
        image = self.old()
        with mock.patch.object(storage.secrets, "token_hex", return_value="0" * 8), \
                mock.patch.object(storage, "datetime", mock.Mock(wraps=storage.datetime)) as clock:
            clock.now.return_value = datetime(2026, 1, 1)
            taken = self.folder / "atm-v1-backup-20260101-000000-00000000.db"
            taken.write_bytes(b"theirs")
            self.refused("только что создала", image, 1)
            self.assertEqual(taken.read_bytes(), b"theirs")

    def after_the_copy(self, action):
        """Do something when the copy is complete and verified, before anything is changed."""
        back_up = storage.Attempt.back_up

        def then(attempt, version):
            back_up(attempt, version)
            action()

        return mock.patch.object(storage.Attempt, "back_up", then)

    def test_change_during_the_copying_is_noticed(self):
        image = self.old()

        def interfere():
            with open(self.path, "r+b") as file:  # a program that ignores locks
                file.seek(40)
                file.write(b"\0\0\0\x09")

        def check(name: str) -> None:
            done = migrate_database(self.path)
            self.assertEqual((done.outcome, done.verified, done.copy, done.counts), (Outcome.UNKNOWN, True, Copy.EQUAL, ()))
            self.assertRegex("; ".join(done.problems), "изменилась во время.*ATM базу не изменил")
            self.assertEqual(done.backup.read_bytes(), image)

        with self.after_the_copy(interfere):
            check("content")
        self.assertEqual(storage.number(self.path.read_bytes(), 60), 1)
        self.path.write_bytes(image)
        for suffix in storage.SIDECARS:
            with self.subTest(suffix), self.after_the_copy(lambda: self.beside(suffix).write_bytes(b"theirs")):
                check(suffix)
                self.assertEqual((self.path.read_bytes(), self.beside(suffix).read_bytes()), (image, b"theirs"))
                self.beside(suffix).unlink()

    def test_other_windows_cannot_write_during_the_migration(self):
        self.old()
        answers = []
        code = ("import sqlite3, sys\n"
                "try: sqlite3.connect(sys.argv[1], timeout=0, isolation_level=None).execute('BEGIN IMMEDIATE')\n"
                "except sqlite3.OperationalError as error: print(error)")

        def ask():
            answers.append(subprocess.run([sys.executable, "-B", "-c", code, str(self.path)], capture_output=True,
                                          text=True, timeout=60).stdout.strip())

        with self.after_the_copy(ask):
            self.assertIs(migrate_database(self.path).outcome, Outcome.SUCCESS)
        self.assertEqual(answers, ["database is locked"])

    def test_files_next_to_the_database_come_first(self):
        image = self.old()
        self.beside("-journal").write_bytes(b"")
        for action in (Store, migrate_database):
            with self.assertRaises(NeedsRecovery):
                action(self.path)
        found = recover_database(self.path)  # recovery does not change the version
        self.assertEqual(self.path.read_bytes(), image)
        with self.assertRaises(NeedsMigration):
            Store(found.path)

    def test_damaged_database_is_not_migrated(self):
        self.old()
        self.raw("UPDATE tasks SET title = x'41' WHERE id = 1")
        self.refused("в поле title не текст", self.path.read_bytes(), 0)

    def broken_commit(self, fault: str):
        connect, first = storage.connect, []

        def faulty(path):
            db = connect(path)
            if first:
                return db
            first.append(db)
            return Faulty(db, {1: fault})

        return mock.patch.object(storage, "connect", faulty)

    def test_error_of_commit_is_resolved_from_the_file(self):
        image = self.old()
        with self.broken_commit("lost"):
            done = migrate_database(self.path)
        self.assertEqual((done.outcome, done.verified, done.copy, done.problems),
                         (Outcome.FAILED, True, Copy.EQUAL, ("OperationalError: disk I/O error",)))
        self.assertEqual((self.path.read_bytes(), done.backup.read_bytes()), (image, image))
        with self.assertRaises(NeedsMigration):
            Store(self.path)
        with self.broken_commit("saved"):
            done = migrate_database(self.path)
        self.assertEqual((done.outcome, done.problems), (Outcome.SUCCESS, ("OperationalError: disk I/O error",)))
        self.assertEqual(done.backup.read_bytes(), image)
        self.open()
        self.assertEqual(self.content(self.path), self.content(done.backup))

    def test_error_of_commit_that_cannot_be_resolved_names_the_copy(self):
        image = self.old()
        with self.broken_commit("saved"), mock.patch.object(storage, "sidecars", side_effect=lambda path: (
                ["atm.db-journal"] if path == self.path and storage.number(path.read_bytes(), 60) == 3 else [])):
            done = migrate_database(self.path)
        self.assertEqual((done.outcome, done.copy, done.counts), (Outcome.UNKNOWN, Copy.EQUAL, ()))
        self.assertEqual(done.backup.read_bytes(), image)
        self.open()  # it had in fact worked

    def test_process_that_dies_at_the_commit(self):
        code = ("import sys\nfrom pathlib import Path\nfrom atm_app import store\n"
                "from tests.test_operations import Faulty\nconnect, first = store.connect, []\n"
                "def faulty(path):\n    db = connect(path)\n    if first: return db\n    first.append(1)\n"
                "    return Faulty(db, {1: sys.argv[2]})\n"
                "store.connect = faulty\nstore.migrate_database(Path(sys.argv[1]))")
        for fault in ("die before", "die after"):
            with self.subTest(fault):
                self.path = self.folder / "atm.db"
                image = self.old()
                content = self.content(self.path)
                ended = subprocess.run([sys.executable, "-B", "-c", code, str(self.path), fault], cwd=APP, timeout=60)
                self.assertEqual(ended.returncode, 7)
                (backup,) = self.backups()
                self.assertEqual(backup.read_bytes(), image)
                if fault == "die before":
                    self.assertEqual(self.path.read_bytes(), image)
                    with self.assertRaises(NeedsRecovery):  # of the change that was not committed
                        Store(self.path)
                    self.path = recover_database(self.path).path
                    migrate_database(self.path)
                self.open()
                self.assertEqual(self.content(self.path), content)
                self.store.close()


class NoticeTest(FileCase):
    NAME = f"{NOTICE}{'0' * 32}.txt"

    def setUp(self) -> None:
        super().setUp()
        self.store.create_project("Чужой")
        self.store.close()
        self.place = self.folder / "place"
        self.place.mkdir()
        self.outside = self.folder / "outside"
        self.outside.mkdir()
        (self.outside / "text.txt").write_bytes(b"old\r\n")
        (self.outside / "other.db").write_bytes(self.path.read_bytes())
        self.expected = os.stat(self.place)

    def everything(self) -> dict[str, bytes]:
        """Every regular file below the folder. Links are not followed."""
        return {str(each.relative_to(self.folder)): each.read_bytes() for each in self.folder.rglob("*")
                if each.is_file() and not each.is_symlink()}

    def objects(self) -> dict:
        """Everything that may already have the name."""
        text, other = self.outside / "text.txt", self.outside / "other.db"

        def junction(path: Path, missing: bool = False) -> None:
            import _winapi
            target = self.outside / "gone" if missing else self.outside
            target.mkdir(exist_ok=True)
            _winapi.CreateJunction(str(target), str(path))
            if missing:
                target.rmdir()

        def readonly(path: Path) -> None:
            path.write_bytes(b"theirs")
            path.chmod(0o400)
            self.addCleanup(lambda: path.exists() and path.chmod(0o600))

        kinds = {
            "text": lambda path: path.write_bytes(b"theirs\n"), "empty": lambda path: path.touch(),
            "database": lambda path: path.write_bytes(other.read_bytes()), "read-only": readonly,
            "hard link": lambda path: os.link(other, path), "folder": lambda path: path.mkdir(),
            "link to a file": lambda path: os.symlink(text, path),
            "link to a database": lambda path: os.symlink(other, path),
            "link to a folder": lambda path: os.symlink(self.outside, path, target_is_directory=True),
            "link to nothing": lambda path: os.symlink(self.outside / "missing.txt", path),
            **({"junction": junction, "junction to nothing": lambda path: junction(path, True)}
               if sys.platform == "win32" else {"pipe": os.mkfifo}),
        }
        if sys.platform == "win32":  # each of these needs a right, so each has a test of its own: WindowsLinkTest
            kinds = {name: make for name, make in kinds.items() if not name.startswith("link")}
        return kinds

    def remove(self, path: Path) -> None:
        if sys.platform == "win32" and not path.is_symlink() and path.exists():
            path.chmod(0o600)
        try:
            path.unlink()
        except OSError:
            path.rmdir()

    def test_nothing_that_exists_is_opened_followed_or_changed(self):
        path = self.place / self.NAME
        for name, make in self.objects().items():
            with self.subTest(name):
                make(path)
                before = self.everything()
                with self.assertRaises((FileExistsError, PermissionError)):
                    create_new(self.place, self.NAME, self.expected)
                with mock.patch.object(storage.secrets, "token_hex", return_value="0" * 32), \
                        self.assertRaises((FileExistsError, PermissionError)):
                    write_notice(self.place, self.expected, "текст")
                self.assertEqual(self.everything(), before)
                self.assertEqual([each.name for each in self.place.iterdir()], [self.NAME])
                self.remove(path)
        other = Store(self.outside / "other.db")
        self.assertEqual(len(other.projects()), 1)
        other.close()

    def test_taken_name_is_left_and_another_one_is_used(self):
        (self.place / self.NAME).write_bytes(b"theirs")
        with mock.patch.object(storage.secrets, "token_hex", side_effect=["0" * 32, "1" * 32]):
            path = write_notice(self.place, self.expected, "текст \ud800")
        self.assertEqual(path.name, f"{NOTICE}{'1' * 32}.txt")
        self.assertEqual(path.read_text(encoding="utf-8"), "текст \\ud800")
        self.assertEqual((self.place / self.NAME).read_bytes(), b"theirs")
        with mock.patch.object(storage.secrets, "token_hex", return_value="0" * 32) as names, \
                self.assertRaises(FileExistsError):
            write_notice(self.place, self.expected, "x")
        self.assertEqual(names.call_count, storage.NOTICE_ATTEMPTS)

    def test_one_of_many_processes_gets_the_name(self):
        code = ("import os, sys\nfrom pathlib import Path\nfrom atm_app.store import create_new\n"
                "folder = Path(sys.argv[1])\nexpected = os.stat(folder)\nprint('ready', flush=True)\n"
                "for name in range(30):\n    sys.stdin.readline()\n"
                "    try:\n        with create_new(folder, str(name), expected) as file: file.write(sys.argv[2].encode())\n"
                "        print('created', flush=True)\n"
                "    except (FileExistsError, PermissionError): print('refused', flush=True)")
        children = [subprocess.Popen([sys.executable, "-B", "-c", code, str(self.place), str(number) * 50], cwd=APP,
                                     text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE) for number in range(5)]
        for each in children:
            self.assertEqual(each.stdout.readline(), "ready\n")
        for name in range(30):
            for each in children:
                each.stdin.write("\n")
                each.stdin.flush()
            answers = [each.stdout.readline().strip() for each in children]
            self.assertEqual(sorted(answers), ["created"] + ["refused"] * 4)
        for each in children:
            each.communicate(timeout=60)
        for name in range(30):
            self.assertRegex((self.place / str(name)).read_text(), r"^(\d)\1{49}$")

    def test_replaced_folder_is_noticed_before_any_text_is_written(self):
        self.place.rmdir()
        if sys.platform == "win32":
            import _winapi
            _winapi.CreateJunction(str(self.outside), str(self.place))
        else:
            os.symlink(self.outside, self.place)
        before = self.everything()
        with self.assertRaisesRegex(OSError, "заменена другой"):
            write_notice(self.place, self.expected, "текст")
        after = self.everything()
        self.assertEqual({name: after.pop(name) for name in before}, before)
        # Through a junction the same file is listed under both folders
        created = {(self.folder / name).resolve(): data for name, data in after.items()}
        self.assertEqual(list(created.values()), [b""] if sys.platform == "win32" else [])
        self.remove(self.place)

    @unittest.skipIf(sys.platform == "win32", "NOT RUN: it would have to change the permissions of a folder")
    def test_folder_without_permission(self):
        self.place.chmod(0o555)
        code = ("import os, sys\nfrom pathlib import Path\nfrom atm_app.store import write_notice\n"
                "folder = Path(sys.argv[1])\nif not os.geteuid(): os.seteuid(65534)\n"
                "try: write_notice(folder, os.stat(folder), 'x')\nexcept PermissionError: print('refused')")
        self.folder.chmod(0o755)
        answer = subprocess.run([sys.executable, "-B", "-c", code, str(self.place)], cwd=APP, text=True,
                                capture_output=True, timeout=60)
        self.assertEqual(answer.stdout, "refused\n", answer.stderr)
        self.assertEqual(list(self.place.iterdir()), [])
        with self.assertRaises(FileNotFoundError):
            write_notice(self.folder / "missing", self.expected, "x")

    def test_every_failed_step_is_reported(self):
        before = self.everything()

        class Broken:
            def __init__(self, file, step):
                self.file, self.step = file, step

            def __enter__(self):
                return self

            def __exit__(self, *error):
                self.file.close()
                self.fail("close")

            def fail(self, step):
                if step == self.step:
                    raise OSError(step)

            def write(self, data):
                self.file.write(data[:5])
                self.fail("write")

            def flush(self):
                self.file.flush()
                self.fail("flush")

            def fileno(self):
                return self.file.fileno()

        for step in ("write", "flush", "close"):
            with self.subTest(step), mock.patch.object(
                    storage, "create_new", lambda *args: Broken(create_new(*args), step)), \
                    self.assertRaisesRegex(OSError, step):
                write_notice(self.place, self.expected, "текст")
        for name in ("fsync", "sync_folder"):
            with self.subTest(name), mock.patch.object(storage, "sync_folder"), \
                    mock.patch.object(storage.os if name == "fsync" else storage, name, side_effect=OSError("no sync")), \
                    self.assertRaisesRegex(OSError, "no sync"):
                write_notice(self.place, self.expected, "текст")
        after = self.everything()
        self.assertEqual({name: after.pop(name) for name in before}, before)
        self.assertEqual(len(after), 5)  # partial files stay

    def test_names_of_notices_are_not_given_to_databases(self):
        for name in (f"{NOTICE}x.db", f"{NOTICE.upper()}x.db", self.NAME):
            with self.subTest(name), self.no_sqlite(), self.assertRaisesRegex(ValueError, "заняты под уведомления"):
                create_database(self.folder / name)


@unittest.skipUnless(sys.platform == "win32", "NOT RUN: Windows links. Links on Linux are in NoticeTest")
class WindowsLinkTest(unittest.TestCase):
    """C2R1-05. Each kind of link has its own result. A skipped one was NOT RUN: it proves nothing.

    Making the link is the only step that needs a right. If Windows refuses it, nothing is done to get around that.
    """
    NAME = f"{NOTICE}{'0' * 32}.txt"

    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name).resolve()
        self.outside, self.place = self.folder / "outside", self.folder / "place"
        self.outside.mkdir()
        self.place.mkdir()
        self.database = self.place / "atm.db"
        create_database(self.database)
        store = Store(self.database)
        store.create_project("Свой")
        store.close()

    def files(self) -> dict[str, bytes]:
        return {str(each.relative_to(self.folder)): each.read_bytes() for each in self.folder.rglob("*")
                if not each.is_symlink() and each.is_file() and not each.name.startswith(NOTICE)}

    def check(self, target: Path, folder: bool = False) -> None:
        link = self.place / self.NAME
        try:
            os.symlink(target, link, target_is_directory=folder)
        except OSError as error:
            if getattr(error, "winerror", 0) == 1314:
                self.skipTest(f"NOT RUN: {error}")
            raise
        self.addCleanup(link.rmdir if folder else link.unlink)
        before, listed = self.files(), sorted(self.outside.iterdir())
        store = Store(self.database)
        self.addCleanup(store.close)
        with mock.patch.object(storage.secrets, "token_hex", return_value="0" * 32), \
                self.assertRaises((FileExistsError, PermissionError)):
            store.notice("текст")
        with mock.patch.object(storage.secrets, "token_hex", side_effect=["0" * 32, "1" * 32]):
            path = store.notice("текст")
        self.assertEqual((path.name, path.read_text(encoding="utf-8")), (f"{NOTICE}{'1' * 32}.txt", "текст"))
        self.assertTrue(link.is_symlink())
        self.assertEqual((self.files(), sorted(self.outside.iterdir())), (before, listed))
        self.assertEqual(len(store.snapshot().projects), 1)

    def test_link_to_an_ordinary_file(self):
        (self.outside / "text.txt").write_bytes(b"old\r\n")
        self.check(self.outside / "text.txt")

    def test_link_to_a_valid_database(self):
        create_database(self.outside / "other.db")
        self.check(self.outside / "other.db")
        other = Store(self.outside / "other.db")
        self.addCleanup(other.close)
        self.assertEqual(other.snapshot().projects, [])

    def test_link_to_a_folder(self):
        (self.outside / "text.txt").write_bytes(b"old\r\n")
        self.check(self.outside, True)

    def test_link_to_a_missing_target(self):
        self.check(self.outside / "missing.txt")
        self.assertFalse((self.outside / "missing.txt").exists())


if __name__ == "__main__":
    unittest.main()

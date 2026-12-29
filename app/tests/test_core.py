"""Core without a window: scenario, persistence, transitions and failures."""
import ast
import contextlib
import ctypes
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

from atm_app import store as storage
from atm_app.model import SIMULATED, TRANSITIONS, InvalidTransition, State, Status
from atm_app.service import Service
from atm_app.simulator import ClaudeSimulator
from atm_app.store import (SCHEMA, SCHEMA_V1, SIDECARS, DamagedDatabase, NeedsMigration, NeedsRecovery, OpenOperation,
                           Store, create_database, migrate_database, recover_database)

APP = Path(__file__).resolve().parent.parent


class Fake(ClaudeSimulator):
    """Returns or raises a prepared outcome and counts the calls."""

    def __init__(self, outcome: object) -> None:
        self.outcome, self.calls = outcome, 0

    def run(self, task):
        self.calls += 1
        if isinstance(self.outcome, BaseException):
            raise self.outcome
        return self.outcome


class CoreCase(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name).resolve()
        self.path = self.folder / "atm.db"
        waiting = mock.patch.object(storage, "SIDECAR_WAIT", 0)
        waiting.start()
        self.addCleanup(waiting.stop)
        self.open()
        self.addCleanup(lambda: self.store.close())

    def open(self, simulator=None) -> None:
        if not self.path.exists():
            self.assertEqual(create_database(self.path), [])
        self.store = Store(self.path)
        self.service = Service(self.store, simulator)

    def reopen(self, simulator=None) -> None:
        self.store.close()
        self.open(simulator)

    def new_task(self, project: str = "Проект") -> int:
        return self.store.create_task(self.store.create_project(project).id, "Задача", "Описание").id

    def assigned(self, simulator=None) -> int:
        task = self.new_task()
        self.service = Service(self.store, simulator)
        self.service.assign(task)
        return task

    def path_of(self, task: int) -> list[str]:
        return [event.to_status.value for event in self.store.events(task)]

    def files(self) -> dict[str, bytes]:
        return {each.name: each.read_bytes() for each in self.folder.iterdir() if each.is_file()}

    def raw(self, *statements: str) -> None:
        """Change the database file directly, like another program that uses SQLite."""
        db = sqlite3.connect(self.path)
        try:
            for statement in statements:
                db.execute(statement)
            db.commit()
        finally:
            db.close()

    def leave_running(self, task: int) -> None:
        """As after a crash during a simulation, when the user has already had its outcome closed."""
        self.store.change(task, Status.RUNNING, "test")
        self.store.settle()

    def corrupt(self, *statements: str) -> None:
        """Change the file behind ATM's back and put the history triggers back, so that only the data is wrong."""
        triggers = [sql for sql in SCHEMA if "TRIGGER" in sql]
        self.raw("PRAGMA ignore_check_constraints = ON", "BEGIN", *(f"DROP TRIGGER {sql.split()[2]}" for sql in triggers),
                 *statements, *triggers)


class ScenarioTest(CoreCase):
    def test_whole_scenario_survives_a_restart(self):
        project = self.store.create_project("Демо")
        task = self.store.create_task(project.id, "Первая", "Синтетическое описание")
        self.assertIs(task.status, Status.CREATED)
        self.assertIs(self.service.assign(task.id).status, Status.ASSIGNED)
        done = self.service.simulate(task.id)
        self.assertIs(done.status, Status.COMPLETED)
        self.assertTrue(done.result.startswith(SIMULATED))
        events = self.store.events(task.id)
        self.assertEqual(self.path_of(task.id), ["created", "assigned", "running", "completed"])
        self.assertEqual([event.from_status for event in events], [None] + [event.to_status for event in events[:-1]])
        times = [event.at for event in events]
        self.assertEqual(times, sorted(times))
        self.assertTrue(all(datetime.fromisoformat(at).utcoffset() == timedelta(0) for at in times))
        self.assertEqual((done.created_at, done.updated_at), (times[0], times[-1]))
        self.reopen()
        self.assertEqual(self.store.projects(), [project])
        self.assertEqual(self.store.tasks(project.id), [done])
        self.assertEqual(self.store.events(task.id), events)

    def test_simulator_is_deterministic(self):
        task = self.store.task(self.new_task())
        self.assertEqual(ClaudeSimulator().run(task), ClaudeSimulator().run(task))

    def test_nothing_runs_until_simulate_is_called(self):
        simulator = Fake(SIMULATED)
        task = self.assigned(simulator)
        self.reopen(simulator)
        self.store.task(task), self.store.events(task)
        self.assertEqual(simulator.calls, 0)
        self.service.simulate(task)
        self.assertEqual(simulator.calls, 1)
        with self.assertRaises(InvalidTransition):
            self.service.simulate(task)
        self.assertEqual(simulator.calls, 1)

    def test_tasks_belong_to_their_project(self):
        first, second = self.new_task("Один"), self.new_task("Два")
        one, two = self.store.projects()
        self.assertEqual([[task.id for task in self.store.tasks(each.id)] for each in (one, two)], [[first], [second]])

    def test_wrong_input_changes_nothing(self):
        project = self.store.create_project("  Проект \n один ")
        self.assertEqual(project.name, "Проект один")
        for name in ("", "  ", "Проект один"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.store.create_project(name)
        with self.assertRaises(ValueError):
            self.store.create_task(project.id, " \n", "")
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.create_task(999, "Без проекта", "")
        self.assertEqual((len(self.store.projects()), self.store.tasks(project.id)), (1, []))


class TransitionTest(CoreCase):
    ROUTES = {Status.CREATED: (), Status.ASSIGNED: (Status.ASSIGNED,),
              Status.RUNNING: (Status.ASSIGNED, Status.RUNNING),
              **{end: (Status.ASSIGNED, Status.RUNNING, end)
                 for end in (Status.COMPLETED, Status.FAILED, Status.INTERRUPTED)}}

    def move(self, task: int, to: Status):
        fields = {Status.ASSIGNED: {"assignee": "claude-simulator"}, Status.COMPLETED: {"result": SIMULATED},
                  Status.FAILED: {"error": "e"}}
        return self.store.change(task, to, "test", **fields.get(to, {}))

    def test_every_pair_of_statuses(self):
        for start, route in self.ROUTES.items():
            for target in Status:
                with self.subTest(start=start.value, target=target.value):
                    self.store.settle()
                    task = self.new_task(f"{start.value} {target.value}")
                    for step in route:
                        self.move(task, step)
                    before = self.store.task(task), self.store.events(task)
                    if target in TRANSITIONS[start]:
                        self.assertIs(self.move(task, target).status, target)
                        self.assertEqual(len(self.store.events(task)), len(before[1]) + 1)
                    else:
                        with self.assertRaises(InvalidTransition):
                            self.move(task, target)
                        self.assertEqual((self.store.task(task), self.store.events(task)), before)

    def test_state_and_event_are_written_together_or_not_at_all(self):
        task = self.new_task()
        before = self.store.task(task), self.store.events(task)
        with mock.patch.object(self.store, "_add_event", side_effect=sqlite3.OperationalError("disk")):
            with self.assertRaises(sqlite3.OperationalError):
                self.service.assign(task)
            with self.assertRaises(sqlite3.OperationalError):
                self.store.create_task(1, "Вторая", "")
        self.assertEqual((self.store.task(task), self.store.events(task)), before)
        self.assertEqual(len(self.store.tasks(1)), 1)

    def test_second_window_cannot_repeat_a_run(self):
        task = self.assigned()
        other = Store(self.path)
        self.addCleanup(other.close)
        self.service.simulate(task)
        with self.assertRaises(InvalidTransition):
            Service(other).simulate(task)
        self.assertEqual(self.path_of(task), ["created", "assigned", "running", "completed"])


class FailureTest(CoreCase):
    def test_simulator_error_or_unmarked_result_fails_the_task(self):
        for number, outcome in enumerate((RuntimeError("сбой"), RuntimeError("\ud800"), "no marker", None, "",
                                          SIMULATED + "\ud800")):
            with self.subTest(outcome=repr(outcome)):
                task = self.new_task(str(number))
                service = Service(self.store, Fake(outcome))
                service.assign(task)
                failed = service.simulate(task)
                self.assertIs(failed.status, Status.FAILED)
                self.assertIsNone(failed.result)
                self.assertTrue(failed.error)
                self.assertEqual(self.path_of(task)[-1], "failed")

    def test_ctrl_c_marks_the_task_interrupted(self):
        task = self.assigned(Fake(KeyboardInterrupt()))
        with self.assertRaises(KeyboardInterrupt):
            self.service.simulate(task)
        self.assertIs(self.store.task(task).status, Status.INTERRUPTED)

    def test_unsaved_result_is_not_a_success(self):
        task, change = self.assigned(), self.store.change

        def broken(task_id, to, *args, **fields):
            if to is Status.COMPLETED:
                raise sqlite3.OperationalError("disk full")
            return change(task_id, to, *args, **fields)

        with mock.patch.object(self.store, "change", side_effect=broken), self.assertRaises(sqlite3.OperationalError):
            self.service.simulate(task)
        self.assertIs(self.store.task(task).status, Status.RUNNING)

    def test_unsaved_outcome_says_that_the_run_was_recorded(self):
        task, change = self.assigned(), self.store.change

        def broken(task_id, to, *args, **fields):
            if to in (Status.COMPLETED, Status.FAILED):
                raise sqlite3.OperationalError("disk full")
            return change(task_id, to, *args, **fields)

        with mock.patch.object(self.store, "change", side_effect=broken), \
                self.assertRaises(sqlite3.OperationalError) as caught:
            self.service.simulate(task)
        self.assertEqual(caught.exception.__notes__, ["Запуск симуляции записан, но запись её итога не подтверждена"])

    def test_killed_application_leaves_the_task_running_until_the_user_decides(self):
        task = self.assigned()
        self.store.close()
        code = ("import os, sys\nfrom pathlib import Path\nfrom atm_app.service import Service\n"
                "from atm_app.store import Store\n"
                "class Killed:\n    name = 'claude-simulator'\n    def run(self, task): os._exit(7)\n"
                "Service(Store(Path(sys.argv[1])), Killed()).simulate(int(sys.argv[2]))")
        ended = subprocess.run([sys.executable, "-B", "-c", code, str(self.path), str(task)], cwd=APP, timeout=60)
        self.assertEqual(ended.returncode, 7)
        self.open()
        self.assertIs(self.store.task(task).status, Status.RUNNING)
        with self.assertRaises(InvalidTransition):
            self.service.simulate(task)
        with self.assertRaises(OpenOperation):  # its outcome may still be on the way, as far as the database knows
            self.service.mark_interrupted(task)
        (outcome,) = [each for each in self.store.snapshot().operations if not each.settled]
        self.store.adopt(outcome)
        self.store.settle()
        self.assertIs(self.store.recent[outcome.token].state, State.ABANDONED)
        self.assertIs(self.service.mark_interrupted(task).status, Status.INTERRUPTED)
        self.assertIsNone(self.store.task(task).result)


class DatabaseTest(CoreCase):
    def test_history_cannot_be_changed_through_sql(self):
        self.new_task()
        for sql in ("UPDATE events SET note = 'x'", "DELETE FROM events",
                    "INSERT OR REPLACE INTO events SELECT id, task_id, at, from_status, to_status, 'x' FROM events"):
            with self.subTest(sql=sql), self.assertRaises(sqlite3.IntegrityError):
                self.store._db.execute(sql)

    def test_database_refuses_an_unmarked_or_missing_result(self):
        for result, error in ((None, ValueError), ("real work", sqlite3.IntegrityError)):
            with self.subTest(result=result):
                task = self.new_task(str(result))
                self.service.assign(task)
                self.store.change(task, Status.RUNNING, "test")
                if result is None:  # the store refuses it first, so the database is asked directly
                    with self.assertRaisesRegex(sqlite3.IntegrityError, "CHECK"):
                        self.raw("BEGIN", "DROP TRIGGER tasks_update_authorized", "DROP TRIGGER tasks_update_row",
                                 "UPDATE tasks SET status = 'completed' WHERE status = 'running'")
                with self.assertRaises(error):
                    self.store.change(task, Status.COMPLETED, "test", result=result)
                self.assertIs(self.store.task(task).status, Status.RUNNING)
                self.store.settle()

    def test_foreign_files_are_refused_and_not_changed(self):
        text, foreign = self.path.with_name("text.db"), self.path.with_name("foreign.db")
        text.write_text("not a database " * 100)
        db = sqlite3.connect(foreign)
        db.execute("CREATE TABLE other(x)")
        db.commit()
        db.close()
        for path in (text, foreign):
            with self.subTest(path=path.name):
                before = path.read_bytes()
                with self.assertRaises((ValueError, sqlite3.DatabaseError)):
                    Store(path)
                self.assertEqual(path.read_bytes(), before)

    def test_changed_databases_are_refused(self):
        for name, statement in (("version", "PRAGMA user_version = 4"), ("schema", "DROP TRIGGER events_no_delete"),
                                ("schema of operations", "DROP TRIGGER events_insert_authorized"),
                                ("index", "DROP INDEX operations_one_intent"),
                                ("history", "UPDATE tasks SET status = 'assigned', assignee = 'x'")):
            with self.subTest(name):
                self.path = self.path.with_name(f"{name}.db")
                self.reopen()
                self.new_task()
                self.store.close()
                (self.corrupt if name == "history" else self.raw)(statement)
                with self.assertRaises(ValueError):
                    Store(self.path)


class CommitTest(CoreCase):
    def test_no_write_reads_anything_after_commit(self):
        """A read after COMMIT could fail and make a saved change look like a failed one."""
        simulator = Fake(SIMULATED)
        self.service = Service(self.store, simulator)
        statements = []
        self.store._db.set_trace_callback(statements.append)
        for number, action in enumerate((
                lambda: self.store.create_project("П"), lambda: self.store.create_task(1, "З", ""),
                lambda: self.service.assign(1), lambda: self.service.simulate(1))):
            with self.subTest(number):
                statements.clear()
                self.assertIsNotNone(action())
                self.assertEqual(statements[0], "BEGIN IMMEDIATE")
                self.assertEqual(statements[-1], "COMMIT")
                for before, after in zip(statements, statements[1:]):
                    if before == "COMMIT":
                        self.assertEqual(after, "BEGIN IMMEDIATE")
        self.store._db.set_trace_callback(None)
        self.assertEqual(simulator.calls, 1)
        self.assertEqual(self.path_of(1), ["created", "assigned", "running", "completed"])

    def test_error_before_commit_saves_nothing(self):
        self.store.create_project("П")
        with mock.patch.object(self.store, "task", side_effect=sqlite3.OperationalError("read")):
            with self.assertRaises(sqlite3.OperationalError):
                self.store.create_task(1, "З", "")
        self.assertEqual(self.store.tasks(1), [])


class SnapshotTest(CoreCase):
    def test_change_between_two_reads_cannot_mix_old_and_new_data(self):
        task = self.assigned()
        other = Store(self.path)
        self.addCleanup(other.close)
        other._db.execute("PRAGMA busy_timeout = 0")
        # In one process on Linux, closing any descriptor of the file drops the reader's lock. Windows are processes
        other._check_files = lambda: None
        read, attempts = self.store.events, []

        def events(task_id):
            try:
                Service(other).simulate(task)
                attempts.append("changed")
            except sqlite3.OperationalError as error:  # the reader's transaction holds the change back
                attempts.append(str(error))
            return read(task_id)

        with mock.patch.object(self.store, "events", events):
            shown = self.store.snapshot(1, task)
        self.assertEqual(attempts, ["database is locked"])
        self.assertIs(shown.task.status, Status.ASSIGNED)
        self.assertIs(shown.events[-1].to_status, Status.ASSIGNED)
        with self.assertRaises(OpenOperation):  # its intent was refused at COMMIT and has not been settled yet
            Service(other).simulate(task)
        other.settle()
        Service(other).simulate(task)
        shown = self.store.snapshot(1, task)
        self.assertIs(shown.task.status, Status.COMPLETED)
        self.assertIs(shown.events[-1].to_status, Status.COMPLETED)

    def test_selection_that_does_not_exist_is_empty(self):
        self.new_task("Один")
        self.new_task("Два")
        for project, task in ((None, None), (None, 1), (99, 1), (1, 2), (1, 99)):
            with self.subTest(project=project, task=task):
                shown = self.store.snapshot(project, task)
                self.assertEqual((len(shown.projects), shown.task, shown.events), (2, None, []))
                self.assertEqual(len(shown.tasks), 1 if project == 1 else 0)


class HistoryTest(CoreCase):
    """Events are numbered across the whole database, so numbers inside one task may have gaps."""

    def interleave(self) -> None:
        """Three tasks in two projects, changed in turns through two connections, with refusals and a rollback."""
        other = Store(self.path)
        for name in ("Один", "Два"):
            self.store.create_project(name)
        self.store.create_task(1, "a", ""), other.create_task(2, "b", ""), self.store.create_task(1, "c", "")
        mine, theirs = Service(self.store, Fake(RuntimeError("сбой"))), Service(other)
        mine.assign(3), theirs.assign(1), theirs.simulate(1)
        with self.assertRaises(InvalidTransition):
            mine.simulate(1)
        add = self.store._add_event

        def late_error(*values):
            add(*values)
            raise sqlite3.OperationalError("after the event was inserted")

        with mock.patch.object(self.store, "_add_event", late_error), self.assertRaises(sqlite3.OperationalError):
            self.store.create_task(1, "rolled back", "")
        theirs.assign(2), mine.simulate(3)
        other.change(2, Status.RUNNING, "test")
        with self.assertRaises(OpenOperation):  # the outcome belongs to the window that has started the simulation
            mine.mark_interrupted(2)
        other.settle(), mine.mark_interrupted(2)
        other.close()

    def test_transitions_match_an_independent_list(self):
        self.assertEqual({(before.value, after.value) for before, targets in TRANSITIONS.items() for after in targets},
                         {("created", "assigned"), ("assigned", "running"), ("running", "completed"),
                          ("running", "failed"), ("running", "interrupted")})

    def test_interleaved_history_is_valid(self):
        self.interleave()
        self.reopen()
        self.assertEqual([[event.id for event in self.store.events(task)] for task in (1, 2, 3)],
                         [[1, 5, 6, 7], [2, 8, 11, 12], [3, 4, 9, 10]])
        self.assertEqual([self.path_of(task)[-1] for task in (1, 2, 3)], ["completed", "interrupted", "failed"])
        for project, task in ((1, 1), (2, 2), (1, 3)):
            self.assertEqual(self.store.snapshot(project, task).task.id, task)

    def test_every_status_can_be_reopened(self):
        for number, route in enumerate(TransitionTest.ROUTES.values()):
            task = self.new_task(str(number))
            for step in route:
                TransitionTest.move(self, task, step)
            self.store.settle()
        self.reopen()
        self.assertEqual([self.store.task(number + 1).status for number in range(6)], list(TransitionTest.ROUTES))

    def test_clock_set_back_is_not_corruption(self):
        with mock.patch("atm_app.store.now", side_effect=["2026-01-02T00:00:00.000000+00:00"] * 2
                        + ["2026-01-01T00:00:00.000000+00:00"]):
            self.service.assign(self.new_task())
        self.reopen()

    def test_database_written_by_t1_opens(self):
        path = self.path.with_name("t1 #1?.db" if os.name == "posix" else "t1 #1%20.db")
        db = sqlite3.connect(path)
        db.executescript((Path(__file__).parent / "t1_database.sql").read_text(encoding="utf-8"))
        db.close()
        with self.assertRaises(NeedsMigration):
            Store(path)
        migrate_database(path)
        store = Store(path)
        self.addCleanup(store.close)
        self.assertEqual([task.status.value for project in store.projects() for task in store.tasks(project.id)],
                         ["completed", "failed", "running", "created"])

    def test_corrupted_histories_are_refused_and_not_changed(self):
        insert = "INSERT INTO events(id, task_id, at, from_status, to_status, note) VALUES"
        at = "2026-01-01T00:00:00.000000+00:00"
        cases = {
            "unknown previous status": ("UPDATE events SET from_status = 'bogus' WHERE id = 6", "событие #6"),
            "empty previous status": ("UPDATE events SET from_status = '' WHERE id = 1", "событие #1"),
            "unknown status": ("UPDATE events SET to_status = 'bogus' WHERE id = 6", "событие #6"),
            "malformed first event": ("UPDATE events SET from_status = 'created' WHERE id = 1", "событие #1"),
            "wrong first status": ("UPDATE events SET to_status = 'assigned' WHERE id = 1", "событие #1"),
            "missing previous status": ("UPDATE events SET from_status = NULL WHERE id = 6", "событие #6"),
            "broken chain": ("UPDATE events SET from_status = 'created' WHERE id = 6", "событие #6"),
            "forbidden transition": ("UPDATE events SET to_status = 'completed' WHERE id = 5", "событие #5"),
            "event after the end": (f"{insert}(13, 1, '{at}', 'completed', 'completed', 'x')", "событие #13"),
            "same last status, impossible path": (f"{insert}(13, 1, '{at}', 'created', 'completed', 'x')",
                                                  "событие #13"),
            "event moved to another task": ("UPDATE events SET task_id = 3 WHERE id = 5", "задача #1"),
            "missing first event": ("DELETE FROM events WHERE id = 1", "номера"),
            "missing middle event": ("DELETE FROM events WHERE id = 6", "номера"),
            "missing last event": ("DELETE FROM events WHERE id = 12", "задача #2"),
            "missing history": ("DELETE FROM events", "нет ни одного события"),
            "missing task with its history": ("DELETE FROM events WHERE task_id = 1; DELETE FROM tasks WHERE id = 1",
                                              "номера"),
            "other task status": ("UPDATE tasks SET status = 'running', result = NULL WHERE id = 1", "задача #1"),
            "unreadable time": ("UPDATE events SET at = 'yesterday' WHERE id = 6", "событие #6"),
            "time without a zone": ("UPDATE events SET at = '2026-01-01T00:00:00' WHERE id = 6", "событие #6"),
            "other creation time": (f"UPDATE tasks SET created_at = '{at}' WHERE id = 1", "задача #1"),
            "other update time": (f"UPDATE tasks SET updated_at = '{at}' WHERE id = 1", "задача #1"),
        }
        self.interleave()
        self.store.close()
        good = self.path.read_bytes()
        for name, (sql, place) in cases.items():
            with self.subTest(name):
                self.path.write_bytes(good)
                self.corrupt(*sql.split("; "))
                before = self.path.read_bytes()
                with self.assertRaisesRegex(ValueError, f"повреждены.*{place}"):
                    Store(self.path)
                self.assertEqual(self.path.read_bytes(), before)

    def test_history_corrupted_while_open_is_not_shown(self):
        task = self.assigned()
        self.corrupt("INSERT INTO events(task_id, at, from_status, to_status, note)"
                     " SELECT task_id, at, 'running', to_status, 'x' FROM events WHERE id = 2")
        with self.assertRaisesRegex(DamagedDatabase, "повреждены"):
            self.store.snapshot(1, task)


class IntegrityTest(CoreCase):
    """T3-01: damage anywhere stops every read and every write."""

    GAP = "UPDATE events SET id = 90 WHERE id = (SELECT max(id) FROM events)"

    def prepare(self) -> None:
        """Task 1 is created, 2 assigned, 3 running. Task 4 is the one that gets damaged; its event comes last."""
        self.store.create_project("П")
        for number in range(3):
            self.store.create_task(1, str(number), "")
        self.service.assign(2), self.service.assign(3), self.leave_running(3)
        self.store.create_task(1, "victim", "")

    def writes(self) -> dict:
        return {
            "project": lambda: self.store.create_project("Новый"),
            "task": lambda: self.store.create_task(1, "Новая", ""),
            "assign": lambda: self.service.assign(1),
            "start": lambda: self.service.simulate(2),
            "interrupt": lambda: self.service.mark_interrupted(3),
        }

    def test_damage_outside_the_selected_task_stops_every_read_and_write(self):
        cases = {"other task": ("UPDATE events SET from_status = 'running' WHERE task_id = 4", "задача #4, событие #7"),
                 "global gap": (self.GAP, "общая история")}
        for name, (sql, place) in cases.items():
            self.store.close()
            self.path = self.folder / f"{name}.db"
            self.open()
            self.prepare()
            self.service._simulator = simulator = Fake(SIMULATED)
            good = self.path.read_bytes()
            self.corrupt(sql)
            before = self.files()
            for action, write in {**self.writes(), "refresh": lambda: self.store.snapshot(1, 1)}.items():
                with self.subTest(damage=name, action=action):
                    for _ in range(2):  # a refusal must not wear off
                        with self.assertRaisesRegex(DamagedDatabase, place):
                            write()
                    self.assertEqual(self.files(), before)
            self.assertEqual(simulator.calls, 0)
            with self.subTest(damage=name, action="repaired outside ATM"):
                db = sqlite3.connect(self.path)
                source = sqlite3.connect(":memory:")
                source.deserialize(good)
                source.backup(db)
                db.close(), source.close()
                self.assertEqual(self.store.snapshot(1, 1).task.id, 1)
                self.assertIs(self.service.assign(1).status, Status.ASSIGNED)

    def test_damage_during_a_run_leaves_the_result_unsaved(self):
        for name, outcome in (("result", SIMULATED), ("error", RuntimeError("сбой")), ("ctrl-c", KeyboardInterrupt())):
            with self.subTest(name):
                self.store.close()
                self.path = self.folder / f"{name}.db"
                self.open()
                self.prepare()
                case = self

                class Damaging(Fake):
                    def run(self, task):
                        case.corrupt("UPDATE events SET from_status = 'running' WHERE task_id = 4")
                        return super().run(task)

                self.service = Service(self.store, Damaging(outcome))
                self.store.forget_settled()
                kind = KeyboardInterrupt if name == "ctrl-c" else DamagedDatabase
                with self.assertRaises(kind) as caught:
                    self.service.simulate(2)
                self.assertIn("Запуск симуляции записан", caught.exception.__notes__[-1])
                self.assertEqual([each.state for each in self.store.recent.values()], [State.APPLIED, State.INTENT])
                self.assertEqual(self.path_of(2), ["created", "assigned", "running"])

    def test_whole_database_is_checked_under_the_write_lock_before_the_first_change(self):
        self.prepare()
        for name, write in self.writes().items():
            with self.subTest(name):
                statements = []
                self.store._db.set_trace_callback(statements.append)
                write()
                self.store._db.set_trace_callback(None)
                for start in (i for i, sql in enumerate(statements) if sql == "BEGIN IMMEDIATE"):
                    one = statements[start:statements.index("COMMIT", start)]
                    change = next(i for i, sql in enumerate(one) if sql.startswith(("INSERT", "UPDATE")))
                    for check in ("PRAGMA application_id", "PRAGMA integrity_check(1)", "PRAGMA foreign_key_check",
                                  "SELECT * FROM events ORDER BY id"):
                        self.assertLess(one.index(check), change)

    def test_another_writer_cannot_slip_in_between_the_check_and_the_change(self):
        self.prepare()
        check, attempts = storage.check_database, []
        other = sqlite3.connect(self.path, timeout=0, isolation_level=None)
        self.addCleanup(other.close)

        def checked(db):
            check(db)
            try:
                other.execute("BEGIN IMMEDIATE")
            except sqlite3.OperationalError as error:
                attempts.append(str(error))

        with mock.patch.object(storage, "check_database", checked):
            self.service.assign(1)
        self.assertEqual(attempts, ["database is locked"] * 2)


class DiagnosticsTest(CoreCase):
    """T3-02 and text fields: the message names the record."""

    def check_refused(self, place: str, *sql: str) -> None:
        """While open: reading and writing. Then at the next start, without a changed byte."""
        good = self.path.read_bytes()
        self.corrupt(*sql)
        before = self.files()
        for action in (lambda: self.store.snapshot(1, 1), lambda: self.store.create_project("Новый"),
                       lambda: self.service.assign(1), lambda: Store(self.path)):
            with self.assertRaisesRegex(DamagedDatabase, place) as caught:
                action()
            if "событие" not in place:
                self.assertNotIn("событие", str(caught.exception))
            self.assertEqual(self.files(), before)
        self.store.close()
        self.path.write_bytes(good)
        self.open()

    def test_unknown_task_status_names_the_task(self):
        self.new_task()
        self.store.create_task(1, "Вторая", "")
        self.check_refused("задача #2: в поле status неизвестное состояние$", "UPDATE tasks SET status = 'bogus' WHERE id = 2")
        self.check_refused("задача #3: в поле status неизвестное состояние$",
                           "INSERT INTO tasks SELECT 3, project_id, title, description, 'x', 'bogus', result, error,"
                           " created_at, updated_at FROM tasks WHERE id = 2")

    def test_bytes_in_a_text_field_name_the_record(self):
        self.new_task()
        fields = {"projects": ("проект #1", "name created_at"),
                  "tasks": ("задача #1", "title description assignee status result error created_at updated_at"),
                  "events": ("задача #1, событие #1", "at from_status to_status note")}
        for table, (place, names) in fields.items():
            for name in names.split():
                with self.subTest(table=table, field=name):
                    self.check_refused(f"{place}: в поле {name} не текст", f"UPDATE {table} SET {name} = x'41'")


class FileCase(CoreCase):
    @contextlib.contextmanager
    def no_sqlite(self):
        """SQLite may be used in memory only. Afterwards every file must be as it was."""
        real, before = sqlite3.connect, self.files()

        def connect(target, *args, **kwargs):
            self.assertEqual(target, ":memory:", "SQLite was given a path")
            return real(target, *args, **kwargs)

        with mock.patch.object(storage.sqlite3, "connect", connect):
            yield
        self.assertEqual(self.files(), before)

    def beside(self, suffix: str) -> Path:
        return self.path.with_name(self.path.name + suffix)

    def fresh(self) -> None:
        """An empty folder and no open database."""
        self.store.close()
        for each in self.folder.iterdir():
            each.unlink()

    def foreign(self, *statements: str) -> bytes:
        """A valid database of another program. It has been written to, so its change counter is not zero."""
        path = self.folder / "other program"
        db = sqlite3.connect(path)
        for statement in statements or ("CREATE TABLE other(x)",):
            db.execute(statement)
        db.commit()
        db.close()
        image = path.read_bytes()
        path.unlink()
        self.assertGreater(storage.number(image, 24), 0)
        return image

    def crash(self, path: Path, mode: str = "delete") -> None:
        """A real process dies: in the middle of a transaction, or in WAL mode right after a commit."""
        code = ("import os, sqlite3, sys\n"
                "db = sqlite3.connect(sys.argv[1], isolation_level=None)\n"
                "db.execute('PRAGMA cache_size = 2')\n"
                "db.execute('PRAGMA journal_mode = ' + sys.argv[2])\n"
                "db.execute('BEGIN IMMEDIATE')\n"
                "db.execute('PRAGMA user_version = 3')\n"  # puts page 1 in the journal, as every real COMMIT does
                "db.create_function('atm_writer', -1, lambda *row: token)\n"
                "db.create_function('atm_row', -1, lambda *row: 1)\n"
                "for i in range(400):\n"
                "    token, name = f'{i:032x}', f'{i}' + 'y' * 900\n"
                "    db.execute('INSERT INTO operations(token, kind, subject, state) VALUES(?, ?, ?, ?)',\n"
                "               (token, 'project', name[:79] + chr(0x2026), 'intent'))\n"
                "    new = db.execute('INSERT INTO projects(name, created_at) VALUES(?, ?)',\n"
                "                     (name, '2026-01-01T00:00:00.000000+00:00')).lastrowid\n"
                "    db.execute('UPDATE operations SET state = ?, project_id = ? WHERE token = ?',\n"
                "               ('applied', new, token))\n"
                "if sys.argv[2] == 'wal': db.execute('COMMIT')\n"
                "os._exit(7)")
        ended = subprocess.run([sys.executable, "-B", "-c", code, str(path), mode], timeout=60)
        self.assertEqual(ended.returncode, 7)

    def other_process(self, code: str, *args: object) -> str:
        """Let another program act on the files. Returns the name of its error, or nothing."""
        code = f"import os, sys\ntry:\n    {code}\nexcept OSError as error:\n    print(type(error).__name__)"
        return subprocess.run([sys.executable, "-B", "-c", code, *map(str, args)], capture_output=True, text=True,
                              timeout=60, check=True).stdout.strip()


class CreationTest(FileCase):
    """T3-04. Hooks put another program's action at one exact place; they do not prove that there are no others."""

    def test_new_database_is_created_in_one_run_and_opened_in_the_next(self):
        self.fresh()
        real = sqlite3.connect
        with mock.patch.object(storage.sqlite3, "connect", side_effect=real) as connect:
            self.assertEqual(create_database(self.path), [])
        self.assertEqual([call.args for call in connect.call_args_list], [(":memory:",)])
        self.assertEqual(list(self.files()), ["atm.db"])
        self.assertEqual(storage.number(self.path.read_bytes(), 24), 0)
        self.open()
        self.new_task()

    def test_missing_file_is_not_created_by_opening(self):
        self.fresh()
        with self.no_sqlite(), self.assertRaises(FileNotFoundError):
            Store(self.path)
        self.assertEqual(self.files(), {})

    def test_empty_file_is_always_refused(self):
        for suffix in ("", *SIDECARS):
            with self.subTest(suffix):
                self.fresh()
                self.path.touch()
                if suffix:
                    self.beside(suffix).write_bytes(b"leftover")
                for action in (Store, recover_database):
                    with self.no_sqlite(), self.assertRaisesRegex(ValueError, "файл базы пуст"):
                        action(self.path)

    def test_files_next_to_a_missing_or_new_database_are_kept(self):
        for suffix in SIDECARS:
            with self.subTest(suffix):
                self.fresh()
                self.beside(suffix).write_bytes(bytes(range(256)) * 4)
                with self.no_sqlite(), self.assertRaisesRegex(ValueError, f"atm.db{suffix}"):
                    create_database(self.path)
                self.beside(suffix).rename(self.folder / "moved")
                create_database(self.path)
                (self.folder / "moved").rename(self.beside(suffix))
                for action in (Store, recover_database):
                    with self.no_sqlite(), self.assertRaisesRegex(ValueError, f"ещё нет данных.*atm.db{suffix}"):
                        action(self.path)

    def hooked(self, place: str, act):
        """Do act at this place of the creation."""
        module, name, late = {"before the temporary file": (storage.secrets, "token_hex", False),
                              "while it is written": (storage.os, "fsync", False),
                              "before the link": (storage.os, "link", False),
                              "after the link": (storage.os, "link", True)}[place]
        real = getattr(module, name)

        def hook(*args):
            if not late:
                act()
            result = real(*args)
            if late:
                act()
            return result

        return mock.patch.object(module, name, hook)

    def test_file_that_takes_the_name_first_is_kept(self):
        foreign = self.foreign()
        for place in ("before the temporary file", "while it is written", "before the link"):
            for data in (b"", foreign):
                with self.subTest(place=place, size=len(data)):
                    self.fresh()
                    with self.hooked(place, lambda: self.path.write_bytes(data)), \
                            self.assertRaisesRegex(ValueError, "только что создала"):
                        create_database(self.path)
                    self.assertEqual(self.files(), {"atm.db": data})
                    with self.no_sqlite(), self.assertRaises(ValueError):
                        Store(self.path)

    def test_name_taken_by_another_process_is_kept(self):
        self.fresh()
        write = "open(sys.argv[1], 'wb').write(b'theirs')"
        with self.hooked("before the link", lambda: self.other_process(write, self.path)), \
                self.assertRaisesRegex(ValueError, "только что создала"):
            create_database(self.path)
        self.assertEqual(self.files(), {"atm.db": b"theirs"})

    def test_journal_that_appears_during_creation_is_kept_and_reported(self):
        for place in ("before the temporary file", "while it is written", "before the link", "after the link"):
            for suffix in SIDECARS:
                with self.subTest(place=place, suffix=suffix):
                    self.fresh()
                    with self.hooked(place, lambda: self.beside(suffix).write_bytes(b"theirs" * 99)):
                        self.assertEqual(create_database(self.path), [f"atm.db{suffix}"])
                    self.assertEqual(self.beside(suffix).read_bytes(), b"theirs" * 99)
                    self.assertEqual(set(self.files()), {"atm.db", f"atm.db{suffix}"})
                    with self.no_sqlite(), self.assertRaisesRegex(ValueError, "ещё нет данных"):
                        Store(self.path)

    def test_replacement_before_the_next_run_is_refused(self):
        for data in (b"", self.foreign()):
            with self.subTest(size=len(data)):
                self.fresh()
                create_database(self.path)
                self.path.write_bytes(data)
                with self.no_sqlite(), self.assertRaises(ValueError):
                    Store(self.path)

    def test_disk_without_hard_links_is_refused_without_a_trace(self):
        self.fresh()
        with mock.patch.object(storage.os, "link", side_effect=OSError("not supported")), \
                self.assertRaisesRegex(ValueError, "жёсткие ссылки"):
            create_database(self.path)
        self.assertEqual(self.files(), {})

    def test_link_never_replaces_a_file_on_this_system(self):
        source = self.folder / "source"
        source.write_bytes(b"new")
        for data in (b"", b"theirs"):
            with self.subTest(size=len(data)):
                target = self.folder / f"target {len(data)}"
                target.write_bytes(data)
                with self.assertRaises(FileExistsError):
                    os.link(source, target)
                self.assertEqual(target.read_bytes(), data)

    def test_only_one_of_many_processes_creates_the_database(self):
        code = ("import sys\nfrom pathlib import Path\nfrom atm_app.store import create_database\n"
                "print('ready', flush=True)\nsys.stdin.readline()\n"
                "try: create_database(Path(sys.argv[1])); print('created')\n"
                "except ValueError: print('refused')")
        for number in range(3):
            with self.subTest(number):
                self.fresh()
                started = [subprocess.Popen([sys.executable, "-B", "-c", code, str(self.path)], cwd=APP, text=True,
                                            stdin=subprocess.PIPE, stdout=subprocess.PIPE) for _ in range(6)]
                for each in started:
                    self.assertEqual(each.stdout.readline(), "ready\n")
                for each in started:
                    each.stdin.write("\n")
                    each.stdin.flush()
                results = [each.communicate(timeout=60)[0].strip() for each in started]
                self.assertEqual(sorted(results), ["created"] + ["refused"] * 5)
                self.assertEqual(list(self.files()), ["atm.db"])
                self.open()


class OpeningTest(FileCase):
    """T3-04: ATM recognizes the file itself, before SQLite."""

    def test_unrecognized_files_never_reach_sqlite(self):
        self.new_task()
        self.store.close()
        good = self.path.read_bytes()

        def patched(offset: int, data: bytes) -> bytes:
            return good[:offset] + data + good[offset + len(data):]

        cases = {
            "foreign database": self.foreign(),
            "ATM's tables and version without its mark": self.foreign("PRAGMA user_version = 1", *SCHEMA_V1),
            "version 0": patched(60, bytes(4)), "version 4": patched(60, bytes([0, 0, 0, 4])),
            "huge version": patched(60, b"\xff" * 4),
            "short": good[:99], "one byte": b"S", "wrong beginning": patched(0, b"sqlite"),
            "text": b"not a database " * 1000, "page size 0": patched(16, bytes(2)),
            "page size 1000": patched(16, bytes([3, 232])), "unknown mode": patched(18, b"\3\3"),
            "header only": good[:100], "cut inside a page": good[:-1], "cut at a page": good[:-4096],
        }
        self.assertEqual(storage.page_size(good), 4096)
        for name, data in cases.items():
            for suffix in ("", *SIDECARS):
                with self.subTest(name, suffix=suffix):
                    self.fresh()
                    self.path.write_bytes(data)
                    if suffix:
                        self.beside(suffix).write_bytes(b"theirs" * 99)
                    with self.no_sqlite():
                        with self.assertRaises((ValueError, NeedsRecovery)) as caught:
                            Store(self.path)
                        if isinstance(caught.exception, NeedsRecovery):  # its mark is right, only the end is missing
                            self.assertTrue(name.startswith(("header", "cut")) and suffix)
                        with self.assertRaises(ValueError):
                            recover_database(self.path)

    def test_only_a_regular_file_is_opened(self):
        folder = self.folder / "folder.db"
        folder.mkdir()
        paths = [folder]
        if hasattr(os, "mkfifo"):
            paths.append(self.folder / "pipe.db")
            os.mkfifo(paths[-1])
        for path in paths:
            with self.subTest(path.name), self.no_sqlite(), self.assertRaisesRegex(ValueError, "не обычный файл"):
                Store(path)

    def interfere(self, late: bool, act):
        """Act after ATM has checked the file: before SQLite opens it, or right after that and before any SQL."""
        real = storage.connect

        def connect(path):
            if not late:
                act()
            db = real(path)
            if late:
                act()
            return db

        return mock.patch.object(storage, "connect", connect)

    def test_change_between_the_check_and_the_first_sql_is_noticed(self):
        self.new_task()
        self.store.close()
        good, foreign = self.path.read_bytes(), self.foreign()
        for late in (False, True):
            for suffix in SIDECARS:
                with self.subTest(late=late, appears=suffix):
                    self.fresh()
                    self.path.write_bytes(good)
                    with self.interfere(late, lambda: self.beside(suffix).write_bytes(b"theirs" * 99)), \
                            self.assertRaisesRegex(ValueError, "другая программа изменила"):
                        Store(self.path)
                    self.assertEqual(self.files(), {"atm.db": good, f"atm.db{suffix}": b"theirs" * 99})
            with self.subTest(late=late, overwritten=True):
                self.fresh()
                self.path.write_bytes(good)
                with self.interfere(late, lambda: self.path.write_bytes(foreign)), \
                        self.assertRaisesRegex(ValueError, "другая программа изменила"):
                    Store(self.path)
                self.assertEqual(self.files(), {"atm.db": foreign})

    def test_replaced_database_is_noticed_or_the_system_forbids_replacing(self):
        self.new_task()
        self.store.close()
        good, foreign = self.path.read_bytes(), self.foreign()
        for late in (False, True):
            for data in (foreign, good):  # an exact copy is another file too
                with self.subTest(late=late, copy=data == good):
                    self.fresh()
                    self.path.write_bytes(good)
                    (self.folder / "new").write_bytes(data)
                    errors = []
                    replace = "os.replace(sys.argv[1], sys.argv[2])"
                    with self.interfere(late, lambda: errors.append(
                            self.other_process(replace, self.folder / "new", self.path))):
                        if sys.platform == "win32":
                            Store(self.path).close()
                            self.assertEqual(errors, ["PermissionError"])
                            self.assertEqual(self.files(), {"atm.db": good, "new": data})
                        else:
                            with self.assertRaisesRegex(ValueError, "другая программа изменила"):
                                Store(self.path)
                            self.assertEqual(errors, [""])
                            self.assertEqual(self.files(), {"atm.db": data})

    def test_what_the_system_guarantees_while_the_database_is_open(self):
        """Another process against the descriptor of SQLite alone. Pins the limits of the protection as well."""
        self.new_task()
        (self.folder / "new").write_bytes(b"theirs")
        moved = self.folder / "moved"
        if sys.platform == "win32":
            for code in ("os.replace(sys.argv[2], sys.argv[1])", "os.rename(sys.argv[1], sys.argv[3])",
                         "os.remove(sys.argv[1])"):
                with self.subTest(code):
                    self.assertEqual(self.other_process(code, self.path, self.folder / "new", moved), "PermissionError")
            self.assertEqual(len(self.store.snapshot().projects), 1)
        else:
            self.assertEqual(self.other_process("os.rename(sys.argv[1], sys.argv[2])", self.path, moved), "")
            shutil.copyfile(moved, self.path)
            before = self.files()
            for action in (self.store.snapshot, lambda: self.store.create_project("Новый")):
                with self.assertRaisesRegex(ValueError, "заменён другим"):
                    action()
            self.assertEqual(self.files(), before)
        # Nothing stops another program from writing into the database or next to it
        self.assertEqual(self.other_process("open(sys.argv[1], 'r+b').write(b'theirs')", self.path), "")
        self.assertEqual(self.other_process("open(sys.argv[1], 'wb').write(b'theirs')", self.beside("-journal")), "")
        with self.assertRaises(ValueError):
            self.store.snapshot()
        self.assertEqual(self.beside("-journal").read_bytes(), b"theirs")

    def test_file_that_appears_between_two_operations_stops_the_next_one(self):
        self.new_task()
        for suffix in SIDECARS:
            self.beside(suffix).write_bytes(b"theirs" * 99)
            before = self.files()
            for action in (self.store.snapshot, lambda: self.store.create_project("Новый")):
                with self.subTest(suffix), self.assertRaisesRegex(ValueError, f"atm.db{suffix}"):
                    action()
            self.assertEqual(self.files(), before)
            self.beside(suffix).unlink()
        self.store.create_project("Новый")

    def test_limitation_journal_planted_after_the_last_check_is_processed_by_sqlite(self):
        """The accepted remaining risk, not a protection: ATM cannot prevent this with the standard library."""
        self.new_task()
        old = self.folder / "old.db"
        shutil.copyfile(self.path, old)
        self.crash(old)
        journal = Path(f"{old}-journal").read_bytes()
        check = Store._check_files

        def planted(store):
            check(store)
            self.beside("-journal").write_bytes(journal)

        for moment in ("at the start", "during the session"):
            with self.subTest(moment):
                if not self.store.projects()[1:]:
                    self.store.create_project("Потеряется")
                if moment == "at the start":
                    self.store.close()
                with mock.patch.object(Store, "_check_files", planted):
                    if moment == "at the start":
                        self.open()
                    else:
                        self.store.snapshot()
                self.assertFalse(self.beside("-journal").exists())
                self.assertEqual(len(self.store.projects()), 1)

    def test_write_in_another_window_is_waited_for(self):
        """The journal of a live write disappears while ATM waits, so nothing is refused and no recovery offered."""
        self.new_task()
        for action in (self.store.snapshot, lambda: Store(self.path).close()):
            self.beside("-journal").write_bytes(b"live")
            with mock.patch.object(storage, "SIDECAR_WAIT", 60), mock.patch.object(
                    storage.time, "sleep", lambda seconds: self.beside("-journal").unlink()):
                action()

    def test_database_switched_to_wal_during_the_session_is_not_used(self):
        self.new_task()
        self.raw("PRAGMA journal_mode = WAL")
        with self.assertRaisesRegex(ValueError, "режим WAL"):
            self.store.snapshot()


class RecoveryTest(FileCase):
    """T3-04: only a private copy is recovered, and the result becomes a new file."""

    def setUp(self) -> None:
        super().setUp()
        self.new_task()

    def recover(self, projects: int) -> None:
        self.store.close()
        before = self.files()
        with self.assertRaises(NeedsRecovery):
            Store(self.path)
        found = recover_database(self.path)
        self.assertEqual((found.projects, found.tasks, found.events), (projects, 1, 1))
        after = self.files()
        image = after.pop(found.path.name)
        self.assertRegex(found.path.name, r"^atm-restored-\d{8}-\d{6}\.db$")
        self.assertEqual(after, before)
        self.assertEqual(image[18:20], b"\1\1")
        store = Store(found.path)
        try:
            self.assertEqual(len(store.projects()), projects)
            store.create_project("После восстановления")
        finally:
            store.close()  # Windows does not delete an open file

    def refuse(self, reason: str) -> None:
        self.store.close()
        before = self.files()
        with self.assertRaises(NeedsRecovery):
            Store(self.path)
        with self.assertRaisesRegex(ValueError, reason):
            recover_database(self.path)
        self.assertEqual(self.files(), before)

    def test_interrupted_transaction_is_rolled_back_in_the_new_file(self):
        self.store.close()
        self.crash(self.path)
        self.assertTrue(self.beside("-journal").read_bytes().startswith(storage.JOURNAL_MAGIC))
        self.recover(1)

    def test_committed_wal_changes_reach_the_new_file(self):
        self.store.close()
        self.crash(self.path, "wal")
        self.assertEqual(set(self.files()), {"atm.db", "atm.db-wal", "atm.db-shm"})
        self.recover(401)

    def test_wal_database_without_other_files_is_converted(self):
        self.store.close()
        self.raw("PRAGMA journal_mode = WAL")
        self.assertEqual(list(self.files()), ["atm.db"])
        self.recover(1)

    def test_journal_that_sqlite_ignores_does_not_block_recovery(self):
        for suffix, data in (("-journal", b""), ("-journal", bytes(600))):
            with self.subTest(suffix, size=len(data)):
                self.fresh()
                self.open()
                self.new_task()
                self.beside(suffix).write_bytes(data)
                self.recover(1)

    def crashed_copy(self, mode: str) -> Path:
        """Another ATM database with an older state, killed while it was written."""
        with tempfile.TemporaryDirectory() as folder:
            other = Path(folder) / "other.db"
            shutil.copyfile(self.path, other)
            self.crash(other, mode)
            return Path(f"{other}-{'wal' if mode == 'wal' else 'journal'}").read_bytes()

    def test_files_of_another_database_are_refused(self):
        journal, wal = self.crashed_copy("delete"), self.crashed_copy("wal")
        for number in range(20):
            self.store.create_project(str(number))
        self.store.close()
        self.beside("-journal").write_bytes(journal)
        self.refuse("другой базе")
        self.beside("-journal").unlink()
        self.beside("-wal").write_bytes(wal)
        self.refuse("эта база его не использует")
        self.beside("-wal").unlink()
        self.raw("PRAGMA journal_mode = WAL")
        self.beside("-wal").write_bytes(wal)
        self.refuse("другой базе")

    def test_files_that_sqlite_did_not_write_are_refused(self):
        journal = self.crashed_copy("delete")
        for name, suffix, data, reason in (
                ("garbage", "-journal", b"theirs" * 99, "не похож на журнал"),
                ("another file", "-journal", journal + b"name" + storage.JOURNAL_MAGIC, "ссылается на другой файл")):
            with self.subTest(name):
                self.beside(suffix).write_bytes(data)
                self.refuse(reason)
        self.beside("-journal").unlink()
        for suffix in ("-wal", "-shm"):  # an empty file is not the same as none
            for data in (b"", b"theirs" * 99):
                with self.subTest(suffix, size=len(data)):
                    self.beside(suffix).write_bytes(data)
                    with self.assertRaises(NeedsRecovery):
                        Store(self.path)
                    self.refuse(f"файл {suffix}, но эта база его не использует")
                    self.beside(suffix).unlink()
        self.raw("PRAGMA journal_mode = WAL")
        self.beside("-wal").write_bytes(b"theirs" * 99)
        self.refuse("не похож на журнал")
        self.beside("-wal").write_bytes(b"")  # SQLite itself leaves one when everything is already in the database
        self.recover(1)

    def test_change_while_the_files_are_read_is_noticed(self):
        self.store.close()
        self.crash(self.path)
        read, before = storage.read_all, self.files()

        def reading(path):
            files = read(path)
            self.beside("-journal").write_bytes(b"theirs")
            return files

        with mock.patch.object(storage, "read_all", reading), self.assertRaisesRegex(ValueError, "другая программа"):
            recover_database(self.path)
        self.assertEqual(self.files(), {**before, "atm.db-journal": b"theirs"})

    def test_existing_file_is_not_replaced_by_the_result(self):
        self.store.close()
        self.crash(self.path)
        link = os.link

        def taken(source, target):
            Path(target).write_bytes(b"theirs")
            link(source, target)

        before = self.files()
        with mock.patch.object(storage.os, "link", taken), self.assertRaisesRegex(ValueError, "только что создала"):
            recover_database(self.path)
        after = self.files()
        self.assertEqual({name: after.pop(name) for name in before}, before)
        self.assertEqual(list(after.values()), [b"theirs"])

    def test_damaged_history_is_not_recovered(self):
        self.store.close()
        self.corrupt("UPDATE events SET from_status = 'running'")
        self.beside("-journal").write_bytes(b"")
        self.refuse("событие #1")


class PlaceTest(FileCase):
    """T3-04: only tested file systems. The answers of the system are simulated, except for the current disk."""

    def refused(self, reason: str) -> None:
        for action in (Store, recover_database, create_database):
            with self.no_sqlite(), self.assertRaisesRegex(ValueError, reason):
                action(self.path if action is not create_database else self.folder / "new.db")

    def test_current_disk_is_accepted(self):
        self.assertEqual(storage.file_system(self.folder), {"win32": "NTFS", "linux": "ext4"}[sys.platform])

    def test_other_file_systems_are_refused(self):
        for kind in ("exFAT", "FAT32", "ReFS", "btrfs", "nfs4", "сетевой", "съёмный", "неизвестный", ""):
            with self.subTest(kind), mock.patch.object(storage, "file_system", return_value=kind):
                self.refused(f"Этот диск: {kind}")
        with mock.patch.object(storage, "file_system", side_effect=OSError("no answer")):
            self.refused("определить не удалось")
        with mock.patch.object(storage.sys, "platform", "darwin"):
            self.refused("Этот диск: darwin")

    def test_answers_of_windows_are_understood(self):
        class Kernel:
            kind, name, known = 3, "NTFS", 1

            def GetVolumePathNameW(self, folder, volume, size):
                volume.value = "X:\\"
                return 1

            def GetDriveTypeW(self, volume):
                return self.kind

            def GetVolumeInformationW(self, volume, *others):
                others[-2].value = self.name
                return self.known

        kernel = Kernel()
        with mock.patch.object(ctypes, "WinDLL", create=True, new=lambda *args, **kwargs: kernel), \
                mock.patch.object(ctypes, "get_last_error", create=True, new=lambda: 5), \
                mock.patch.object(ctypes, "WinError", create=True, new=lambda code: OSError(code, "refused")):
            self.assertEqual(storage.windows_file_system(self.folder), "NTFS")
            for kernel.kind, expected in ((0, "неизвестный"), (1, "неизвестный"), (2, "съёмный"), (4, "сетевой"),
                                          (5, "CD-ROM"), (6, "RAM-диск")):
                self.assertEqual(storage.windows_file_system(self.folder), expected)
            kernel.kind, kernel.name = 3, "exFAT"
            self.assertEqual(storage.windows_file_system(self.folder), "exFAT")
            kernel.known = 0
            with self.assertRaises(OSError):
                storage.windows_file_system(self.folder)

    @unittest.skipUnless(sys.platform == "linux", "Linux permissions")
    def test_folder_open_to_others_is_refused(self):
        self.addCleanup(self.folder.chmod, 0o700)
        for mode in (0o770, 0o707, 0o777):
            with self.subTest(oct(mode)):
                self.folder.chmod(mode)
                self.refused("должна принадлежать вам")
        self.folder.chmod(0o700)
        with mock.patch.object(storage.os, "geteuid", return_value=os.geteuid() + 1):
            self.refused("должна принадлежать вам")


class BoundaryTest(unittest.TestCase):
    def test_application_imports_no_network_process_or_thread_modules(self):
        """A new import must be added here on purpose."""
        allowed = {"argparse", "collections", "contextlib", "ctypes", "dataclasses", "datetime", "enum", "io",
                   "msvcrt", "os", "pathlib", "re", "secrets", "sqlite3", "stat", "sys", "tempfile", "time", "tkinter", "traceback", "typing"}
        files = {"close", "fstat", "fsync", "geteuid", "link", "lstat", "major", "minor", "open", "path", "stat",
                 "stat_result", "O_CLOEXEC", "O_CREAT", "O_DIRECTORY", "O_EXCL", "O_NOFOLLOW", "O_RDONLY",
                 "O_WRONLY"}  # nothing can start
        for path in (APP / "atm_app").glob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                names = [alias.name for alias in node.names] if isinstance(node, ast.Import) else (
                    [node.module] if isinstance(node, ast.ImportFrom) and not node.level else [])
                for name in names:
                    self.assertIn(name.split(".")[0], allowed, path.name)
                if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "os":
                    self.assertIn(node.attr, files, path.name)
                if isinstance(node, ast.Name):
                    self.assertNotIn(node.id, {"eval", "exec", "compile", "__import__"}, path.name)


if __name__ == "__main__":
    unittest.main()

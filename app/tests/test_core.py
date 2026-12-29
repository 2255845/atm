"""Core without a window: scenario, persistence, transitions and failures."""
import ast
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

from atm_app.model import SIMULATED, TRANSITIONS, InvalidTransition, Status
from atm_app.service import Service
from atm_app.simulator import ClaudeSimulator
from atm_app.store import SCHEMA, SIDECARS, EmptyDatabase, Store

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
        self.path = Path(folder.name) / "atm.db"
        self.open()
        self.addCleanup(lambda: self.store.close())

    def open(self, simulator=None) -> None:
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

    def raw(self, *statements: str) -> None:
        """Change the closed database file directly."""
        self.store.close()
        db = sqlite3.connect(self.path)
        for statement in statements:
            db.execute(statement)
        db.commit()
        db.close()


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
        self.assertEqual(caught.exception.__notes__, ["Запуск симуляции записан, но её итог не сохранён"])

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
        task = self.assigned()
        self.store.change(task, Status.RUNNING, "test")
        for result in (None, "real work"):
            with self.subTest(result=result), self.assertRaises(sqlite3.IntegrityError):
                self.store.change(task, Status.COMPLETED, "test", result=result)
        self.assertIs(self.store.task(task).status, Status.RUNNING)

    def test_empty_file_becomes_a_new_database_only_when_confirmed(self):
        empty = self.path.with_name("empty.db")
        empty.touch()
        with self.assertRaises(EmptyDatabase):
            Store(empty)
        self.assertEqual(empty.read_bytes(), b"")
        store = Store(empty, confirmed_empty=True)
        self.addCleanup(store.close)
        self.assertEqual(store.projects(), [])

    def test_leftover_sqlite_files_stop_a_new_database(self):
        for suffix in SIDECARS:
            for exists in (True, False):
                for confirmed in (False, True):
                    with self.subTest(suffix=suffix, exists=exists, confirmed=confirmed), \
                            tempfile.TemporaryDirectory() as folder:
                        path = Path(folder) / "atm.db"
                        if exists:
                            path.touch()
                        path.with_name(path.name + suffix).write_bytes(bytes(range(256)) * 4)
                        before = {each.name: each.read_bytes() for each in Path(folder).iterdir()}
                        with self.assertRaisesRegex(ValueError, f"atm.db{suffix}"):
                            Store(path, confirmed_empty=confirmed)
                        self.assertEqual({each.name: each.read_bytes() for each in Path(folder).iterdir()}, before)

    def test_confirmation_never_replaces_an_existing_database(self):
        task = self.new_task()
        self.store.close()
        self.store = Store(self.path, confirmed_empty=True)
        self.assertEqual(self.store.task(task).title, "Задача")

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
        for name, statement in (("version", "PRAGMA user_version = 2"), ("schema", "DROP TRIGGER events_no_delete"),
                                ("history", "UPDATE tasks SET status = 'assigned', assignee = 'x'")):
            with self.subTest(name):
                self.path = self.path.with_name(f"{name}.db")
                self.reopen()
                self.new_task()
                self.raw(statement)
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

    def corrupt(self, *statements: str) -> None:
        """Change the file behind ATM's back and put the history triggers back, so that only the data is wrong."""
        triggers = [sql for sql in SCHEMA if "TRIGGER" in sql]
        self.raw("PRAGMA ignore_check_constraints = ON", *(f"DROP TRIGGER {sql.split()[2]}" for sql in triggers),
                 *statements, *triggers)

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
        other.change(2, Status.RUNNING, "test"), mine.mark_interrupted(2)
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
        self.reopen()
        self.assertEqual([self.store.task(number + 1).status for number in range(6)], list(TransitionTest.ROUTES))

    def test_clock_set_back_is_not_corruption(self):
        with mock.patch("atm_app.store.now", side_effect=["2026-01-02T00:00:00.000000+00:00"] * 2
                        + ["2026-01-01T00:00:00.000000+00:00"]):
            self.service.assign(self.new_task())
        self.reopen()

    def test_database_written_by_t1_opens(self):
        path = self.path.with_name("t1.db")
        db = sqlite3.connect(path)
        db.executescript((Path(__file__).parent / "t1_database.sql").read_text(encoding="utf-8"))
        db.close()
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
                with self.assertRaisesRegex(ValueError, f"повреждена.*{place}"):
                    Store(self.path)
                self.assertEqual(self.path.read_bytes(), before)

    def test_history_corrupted_while_open_is_not_shown(self):
        task = self.assigned()
        db = sqlite3.connect(self.path)
        db.execute("INSERT INTO events(task_id, at, from_status, to_status, note)"
                   " SELECT task_id, at, 'running', to_status, 'x' FROM events WHERE id = 2")
        db.commit()
        db.close()
        with self.assertRaisesRegex(ValueError, "повреждена"):
            self.store.snapshot(1, task)


class BoundaryTest(unittest.TestCase):
    def test_application_imports_no_network_process_or_thread_modules(self):
        """A new import must be added here on purpose."""
        allowed = {"argparse", "collections", "contextlib", "dataclasses", "datetime", "enum", "pathlib", "sqlite3",
                   "tkinter", "traceback"}
        for path in (APP / "atm_app").glob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                names = [alias.name for alias in node.names] if isinstance(node, ast.Import) else (
                    [node.module] if isinstance(node, ast.ImportFrom) and not node.level else [])
                for name in names:
                    self.assertIn(name.split(".")[0], allowed, path.name)
                if isinstance(node, ast.Name):
                    self.assertNotIn(node.id, {"eval", "exec", "compile", "__import__"}, path.name)


if __name__ == "__main__":
    unittest.main()

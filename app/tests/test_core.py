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
from atm_app.store import Store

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
    ROUTES = {Status.CREATED: (), Status.ASSIGNED: (Status.ASSIGNED,), Status.RUNNING: (Status.ASSIGNED, Status.RUNNING),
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

    def test_empty_file_becomes_a_new_database(self):
        empty = self.path.with_name("empty.db")
        empty.touch()
        store = Store(empty)
        self.addCleanup(store.close)
        self.assertEqual(store.projects(), [])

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

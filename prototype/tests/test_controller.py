import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from atm_proto import controller as controller_module
from atm_proto.controller import Controller, allowed, headline
from atm_proto.models import InvalidTransition, Role, Status


class ControllerTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.path = self.folder / "atm.db"
        self.controller = Controller()
        self.addCleanup(self.controller.close)

    def ready(self, role: str = "claude", availability: str = "available"):
        self.controller.open(self.path, create=True)
        if availability:
            self.controller.record_quota(role, availability, "", False)
        return self.controller.create_task("Task", "Synthetic", role)

    def status(self, task) -> Status:
        return self.controller.store.get_task(task.id).status

    def test_open_never_creates_and_create_never_replaces(self):
        with self.assertRaises(FileNotFoundError):
            self.controller.open(self.path, create=False)
        self.assertFalse(self.path.exists())
        self.path.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            self.controller.open(self.path, create=True)
        self.assertEqual(self.path.read_bytes(), b"keep")

    def test_refused_file_is_unchanged_and_the_current_database_stays_open(self):
        task = self.ready()
        foreign, text, empty = (self.folder / name for name in ("foreign.db", "text.db", "empty.db"))
        db = sqlite3.connect(foreign)
        db.execute("CREATE TABLE other(x)")
        db.commit()
        db.close()
        text.write_text("not a database " * 100)
        empty.touch()
        for path in (foreign, text, empty):
            with self.subTest(path=path.name):
                before = path.read_bytes()
                with self.assertRaises((ValueError, sqlite3.DatabaseError)):
                    self.controller.open(path, create=False)
                self.assertEqual(path.read_bytes(), before)
                self.assertEqual(self.controller.path, self.path)
                self.assertEqual(self.controller.tasks(), [task])
        with self.assertRaises(sqlite3.OperationalError):
            self.controller.open(self.folder / "missing" / "new.db", create=True)
        self.assertFalse((self.folder / "missing").exists())

    def damaged(self, name: str, *statements: str) -> Path:
        """An ATM database with one finished task, changed afterwards by raw SQL."""
        path, other = self.folder / f"{name}.db", Controller()
        other.open(path, create=True)
        other.record_quota("claude", "available", "", False)
        other.dispatch(other.create_task("Damaged", "", "claude").id)
        other.close()
        db = sqlite3.connect(path)
        for statement in statements:
            db.execute(statement)
        db.commit()
        db.close()
        return path

    def test_incomplete_database_is_refused_before_switching(self):
        task = self.ready()
        quota = self.controller.orchestrator.quota(Role.CLAUDE)
        guards = [f"DROP TRIGGER events_no_{name}" for name in ("update", "delete", "replace")]
        restore = "CREATE TRIGGER events_no_update BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT, 'events are " \
                  "append-only'); END"
        cases = {
            "no events": ["DROP TABLE events"],
            "events without details": [*guards, "ALTER TABLE events DROP COLUMN details"],
            "events in another shape": ["DROP TABLE events", "CREATE TABLE events(id, task_id, at, from_status, "
                                                             "to_status, details)"],
            "no tasks": ["PRAGMA foreign_keys = OFF", "DROP TABLE tasks"],
            "no update guard": [guards[0]], "no delete guard": [guards[1]], "no replace guard": [guards[2]],
            "guard that does nothing": [guards[0], "CREATE TRIGGER events_no_update BEFORE UPDATE ON events "
                                                   "BEGIN SELECT 1; END"],
            "extra trigger": ["CREATE TRIGGER extra AFTER INSERT ON tasks BEGIN SELECT 1; END"],
            "unreadable details": [guards[0], "UPDATE events SET details = 'not json'", restore],
            "unknown event status": [guards[0], "UPDATE events SET to_status = 'other'", restore],
            "unknown task role": ["UPDATE tasks SET role = 'other'"],
            "history without its last event": [
                guards[1], "DELETE FROM events WHERE to_status = 'completed'", "CREATE TRIGGER events_no_delete BEFORE "
                "DELETE ON events BEGIN SELECT RAISE(ABORT, 'events are append-only'); END"],
        }
        rows = {"unreadable details": "JSONDecodeError", "unknown event status": "'other' is not a valid Status",
                "unknown task role": "'other' is not a valid Role", "history without its last event": "event history"}
        for name, statements in cases.items():
            with self.subTest(case=name):
                path = self.damaged(name, *statements)
                before = path.read_bytes()
                with self.assertRaisesRegex(ValueError, f"damaged or incomplete.*{rows.get(name, 'schema')}"):
                    self.controller.open(path, create=False)
                self.assertEqual(path.read_bytes(), before)
                path.rename(path.with_suffix(".closed"))  # Windows refuses this while the file is still open
                self.assertEqual(self.controller.path, self.path)
                self.assertIs(self.controller.orchestrator.quota(Role.CLAUDE), quota)
                self.assertIn("new -> queued", self.controller.details(task.id))
        self.assertIn("completed", self.controller.dispatch(task.id))

    def test_healthy_database_is_opened_without_changing_it(self):
        path = self.damaged("healthy")
        before = path.read_bytes()
        self.controller.open(path, create=False)
        self.assertEqual([task.status for task in self.controller.tasks()], [Status.COMPLETED])
        self.controller.close()
        self.assertEqual(path.read_bytes(), before)

    def test_nothing_works_without_a_database(self):
        self.assertEqual(self.controller.tasks(), [])
        self.assertEqual(self.controller.quota_text(Role.CLAUDE), "no database open")
        for action in (lambda: self.controller.create_task("Task", "", "claude"),
                       lambda: self.controller.dispatch("x"),
                       lambda: self.controller.record_quota("claude", "available", "", False)):
            with self.assertRaisesRegex(RuntimeError, "database first"):
                action()

    def test_task_needs_a_title_and_an_explicit_emulator(self):
        self.controller.open(self.path, create=True)
        for title, role in (("Task", ""), ("Task", "other"), ("  ", "claude")):
            with self.subTest(title=title, role=role), self.assertRaises(ValueError):
                self.controller.create_task(title, "", role)
        self.assertEqual(self.controller.tasks(), [])

    def test_each_task_goes_to_its_own_emulator(self):
        self.controller.open(self.path, create=True)
        for role in Role:
            self.controller.record_quota(role.value, "available", "", False)
            task = self.controller.create_task("Task", "", role.value)
            self.assertIn(f"{role.value} emulator finished the task: completed", self.controller.dispatch(task.id))
            self.assertIn(f"Result: [EMULATED {role.value}]", self.controller.details(task.id))

    def test_blocked_task_needs_a_new_observation_and_a_requeue(self):
        for availability, reason in (("", "WAITING_FOR_QUOTA_POLICY"), ("unknown", "WAITING_FOR_QUOTA_POLICY"),
                                     ("confirmed_exhausted", "CONFIRMED_EXHAUSTED"),
                                     ("suspected_exhausted", "SUSPECTED_EXHAUSTED")):
            with self.subTest(availability=availability):
                self.path = self.folder / f"{availability or 'none'}.db"
                task = self.ready("codex", availability)
                self.assertIn(f"Dispatch blocked: {reason}", self.controller.dispatch(task.id))
                self.assertEqual(headline(self.controller.store.get_task(task.id)), f"PAUSED - {reason}")
                self.controller.record_quota("codex", "available", "", False)
                self.assertIs(self.status(task), Status.PAUSED)
                with self.assertRaises(InvalidTransition):
                    self.controller.dispatch(task.id)
                self.controller.requeue(task.id)
                self.assertIs(self.status(task), Status.QUEUED)
                self.controller.dispatch(task.id)
                self.assertIs(self.status(task), Status.COMPLETED)

    def test_reopening_forgets_quota_but_keeps_tasks(self):
        task = self.ready()
        self.assertTrue(self.controller.quota_text(Role.CLAUDE).startswith("available; recorded "))
        self.controller.open(self.path, create=False)
        self.assertEqual(self.controller.quota_text(Role.CLAUDE), "unknown (no observation supplied)")
        self.assertEqual(self.controller.tasks(), [task])
        self.assertIn("WAITING_FOR_QUOTA_POLICY", self.controller.dispatch(task.id))

    def test_reset_time_is_never_guessed_and_its_reliability_is_shown(self):
        self.ready()
        for text in ("tomorrow", "2030-01-31", "2030-01-31T18:00"):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "UTC offset"):
                self.controller.record_quota("claude", "confirmed_exhausted", text, True)
        with self.assertRaisesRegex(ValueError, "needs a reset time"):
            self.controller.record_quota("claude", "confirmed_exhausted", "", True)
        self.assertIn("available", self.controller.quota_text(Role.CLAUDE))
        for reset, reliable, expected in (
                ("", False, "Recovery time unknown"),
                ("2999-01-31T18:00+02:00", False, "2999-01-31 16:00:00 UTC, NOT marked reliable; at last refresh: "),
                ("2999-01-31T18:00+02:00", True, "marked reliable; at last refresh: Reset in "),
                ("2020-01-01T00:00+00:00", True, "Reset time reached; availability not confirmed")):
            with self.subTest(reset=reset, reliable=reliable):
                self.controller.record_quota("claude", "confirmed_exhausted", reset, reliable)
                self.assertIn(expected, self.controller.quota_text(Role.CLAUDE))
        task = self.controller.create_task("Task", "", "claude")
        self.assertIn("Dispatch blocked", self.controller.dispatch(task.id))  # the reset time has passed

    def test_countdown_is_rounded_only_after_the_expiry_check(self):
        task, start = self.ready(), datetime(2026, 1, 1, 12, tzinfo=timezone.utc)
        self.controller.open(self.path, create=False)  # forget the observation made at the real current time
        reached = "Reset time reached; availability not confirmed"
        with mock.patch.object(controller_module, "datetime", wraps=datetime) as clock:
            clock.now.return_value = start
            self.controller.record_quota("claude", "confirmed_exhausted", "2026-01-01T12:00:00.500000+00:00", True)
            for microseconds, expected in ((0, "Reset in 0:00:01"), (250_000, "Reset in 0:00:01"),
                                           (499_999, "Reset in 0:00:01"), (500_000, reached), (750_000, reached)):
                with self.subTest(microseconds=microseconds):
                    clock.now.return_value = start + timedelta(microseconds=microseconds)
                    text = self.controller.quota_text(Role.CLAUDE)
                    self.assertTrue(text.endswith(f"at last refresh: {expected}"), text)
                    self.assertIn("reset time 2026-01-01 12:00:00.500000 UTC, marked reliable", text)
        self.assertIn("Dispatch blocked: CONFIRMED_EXHAUSTED", self.controller.dispatch(task.id))
        self.controller.record_quota("claude", "available", "", False)
        self.assertIs(self.status(task), Status.PAUSED)
        self.controller.requeue(task.id)
        self.assertIn("completed", self.controller.dispatch(task.id))

    def test_quota_needs_explicit_choices(self):
        self.ready(availability="")
        for role, availability in (("", "available"), ("claude", "")):
            with self.assertRaisesRegex(ValueError, "choose"):
                self.controller.record_quota(role, availability, "", False)
        self.assertIn("unknown", self.controller.quota_text(Role.CLAUDE))

    def test_finished_tasks_allow_no_action(self):
        done, cancelled = self.ready(), self.controller.create_task("Other", "", "claude")
        self.controller.dispatch(done.id)
        self.controller.cancel(cancelled.id)
        for task in (done, cancelled):
            self.assertEqual(allowed(self.controller.store.get_task(task.id)), frozenset())
            before = self.controller.details(task.id)
            for action in (self.controller.dispatch, self.controller.requeue, self.controller.cancel):
                with self.assertRaises(InvalidTransition):
                    action(task.id)
            self.assertEqual(self.controller.details(task.id), before)

    def test_details_show_the_whole_history(self):
        task = self.ready(availability="")
        self.controller.dispatch(task.id)
        text = self.controller.details(task.id)
        for part in (task.id, "Synthetic", "Pause reason: WAITING_FOR_QUOTA_POLICY", "new -> queued",
                     "queued -> paused", "no observation supplied"):
            self.assertIn(part, text)

import sqlite3
import tempfile
import unittest
from pathlib import Path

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

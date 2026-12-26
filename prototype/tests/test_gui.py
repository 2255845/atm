"""Uses a hidden window. Skipped when no display is available."""
import contextlib
import importlib
import io
import sqlite3
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest import mock

from atm_proto import gui
from atm_proto.controller import Controller
from atm_proto.models import Status
from atm_proto.store import Store


class GuiTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "atm.db"
        try:
            root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"no display: {error}")
        root.withdraw()
        self.app = gui.App(root, Controller())
        self.addCleanup(self.app.close)
        errors = contextlib.redirect_stderr(io.StringIO())
        errors.__enter__()
        self.addCleanup(errors.__exit__, None, None, None)

    def enabled(self) -> set[Status]:
        return {status for status, button in self.app.buttons.items() if not button.instate(["disabled"])}

    def new_task(self, title: str = "Task", role: str = "claude") -> None:
        self.app.title.set(title)
        self.app.role.set(role)
        self.app.create_button.invoke()

    def quota(self, availability: str) -> None:
        self.app.quota_role.set("claude")
        self.app.availability.set(availability)
        self.app.quota_button.invoke()

    def feedback(self) -> str:
        return self.app.feedback.cget("text")

    def test_banner_and_quota_labels(self):
        texts = []

        def collect(widget):
            with contextlib.suppress(tk.TclError):
                texts.append(str(widget.cget("text")))
            for child in widget.winfo_children():
                collect(child)

        collect(self.app.root)
        self.assertIn("SIMULATION ONLY \u2014 CLAUDE/CODEX ARE EMULATORS; NO REAL AGENTS OR PROVIDER ACCOUNTS ARE "
                      "CONNECTED.", texts)
        self.assertTrue(any(text.startswith("SIMULATED QUOTA") for text in texts))
        self.assertIn(gui.QUOTA_NOTE, texts)

    def test_buttons_follow_the_task_through_block_requeue_and_completion(self):
        self.assertEqual(self.enabled(), set())
        self.app.open_database(self.path, create=True)
        self.new_task('Odd {title} "quoted" \\ [x] $y')
        self.assertEqual(self.app.table.set(self.app.selected(), "title"), 'Odd {title} "quoted" \\ [x] $y')
        self.assertEqual(self.enabled(), {Status.RUNNING, Status.CANCELLED})
        self.app.buttons[Status.RUNNING].invoke()
        self.assertEqual(self.app.headline.cget("text"), "PAUSED - WAITING_FOR_QUOTA_POLICY")
        self.assertEqual(self.enabled(), {Status.QUEUED, Status.CANCELLED})
        self.quota("available")
        self.assertEqual(self.app.headline.cget("text"), "PAUSED - WAITING_FOR_QUOTA_POLICY")
        self.app.buttons[Status.QUEUED].invoke()
        self.app.buttons[Status.RUNNING].invoke()
        self.assertEqual(self.app.headline.cget("text"), "COMPLETED")
        self.assertEqual(self.enabled(), set())
        self.assertIn("running -> completed", self.app.details.get("1.0", "end"))

    def test_real_mode_is_shown_as_disabled_and_cannot_be_started(self):
        self.app.open_database(self.path, create=True)
        self.assertTrue(self.app.real_button.instate(["disabled"]))
        self.new_task()
        with mock.patch("subprocess.Popen", side_effect=AssertionError("a program was started")):
            self.app.real_button.invoke()
        for text in ("REAL launch blocked, nothing was started", "disabled", "not authorized", "quota is unknown"):
            self.assertIn(text, self.feedback())
        self.assertEqual(self.app.headline.cget("text"), "QUEUED")
        self.assertIn("REAL MODE: DISABLED", gui.MODE)

    def test_cancel_asks_first(self):
        self.app.open_database(self.path, create=True)
        self.new_task()
        for answer, expected in ((False, "QUEUED"), (True, "CANCELLED")):
            with mock.patch.object(gui.messagebox, "askyesno", return_value=answer) as ask:
                self.app.buttons[Status.CANCELLED].invoke()
            ask.assert_called_once()
            self.assertEqual(self.app.headline.cget("text"), expected)
        self.assertEqual(self.enabled(), set())

    def test_cancel_uses_the_confirmed_task_even_if_the_selection_changes(self):
        self.app.open_database(self.path, create=True)
        self.new_task("Confirmed")
        confirmed = self.app.selected()
        self.new_task("Other")
        other = self.app.selected()
        for answer, expected in ((False, Status.QUEUED), (True, Status.CANCELLED)):
            with self.subTest(answer=answer):
                self.app.select(confirmed)

                def change_selection(*args, **options):
                    self.app.select(other)
                    return answer

                with mock.patch.object(gui.messagebox, "askyesno", side_effect=change_selection) as ask:
                    self.app.buttons[Status.CANCELLED].invoke()
                self.assertIn("Confirmed", ask.call_args.args[1])
                self.assertIn(confirmed, ask.call_args.args[1])
                self.assertEqual(ask.call_args.kwargs["default"], "no")
                self.assertIs(self.app.controller.store.get_task(confirmed).status, expected)
                self.assertIs(self.app.controller.store.get_task(other).status, Status.QUEUED)

    def test_failed_history_load_leaves_the_details_read_only_and_empty(self):
        self.app.open_database(self.path, create=True)
        self.new_task()
        error = sqlite3.OperationalError("no such table: events")
        with mock.patch.object(self.app.controller, "details", side_effect=error):
            self.app.table.event_generate("<<TreeviewSelect>>")
            self.app.root.update()
        self.assertIn("ERROR - OperationalError: no such table: events", self.feedback())
        self.assertEqual(self.app.details.cget("state"), "disabled")
        self.assertEqual(self.app.details.get("1.0", "end-1c"), "")
        self.assertEqual(self.app.headline.cget("text"), "The task could not be read")
        self.assertEqual(self.enabled(), set())

    def test_refused_database_keeps_the_window_on_the_current_one(self):
        self.app.open_database(self.path, create=True)
        self.new_task()
        self.quota("available")
        other = self.path.with_name("damaged.db")
        Store(other).close()
        db = sqlite3.connect(other)
        db.execute("DROP TABLE events")
        db.close()
        self.app.open_database(other, create=False)
        self.assertIn("ERROR - ValueError: damaged or incomplete", self.feedback())
        self.assertEqual(self.app.database.cget("text"), str(self.path))
        self.app.buttons[Status.RUNNING].invoke()
        self.assertEqual(self.app.headline.cget("text"), "COMPLETED")

    def test_errors_are_shown_and_input_is_kept(self):
        self.new_task("Before opening")
        self.assertIn("ERROR - RuntimeError: open or create a database first", self.feedback())
        self.app.open_database(self.path, create=True)
        self.new_task("No emulator", role="")
        self.assertIn("ERROR - ValueError: choose", self.feedback())
        self.assertEqual(self.app.title.get(), "No emulator")
        self.quota("")
        self.assertIn("ERROR - ValueError: choose", self.feedback())
        self.assertEqual(self.app.table.get_children(), ())

    def test_change_made_elsewhere_is_reported_and_reloaded(self):
        self.app.open_database(self.path, create=True)
        self.new_task()
        self.app.controller.store.cancel(self.app.selected())
        self.app.buttons[Status.RUNNING].invoke()
        self.assertIn("ERROR - InvalidTransition", self.feedback())
        self.assertEqual(self.app.headline.cget("text"), "CANCELLED")


class ImportTest(unittest.TestCase):
    def test_import_opens_no_window(self):
        with mock.patch.object(tk, "Tk", side_effect=AssertionError("a window was opened")):
            importlib.reload(gui)

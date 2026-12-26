"""Uses a hidden window. Skipped when no display is available."""
import contextlib
import importlib
import io
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest import mock

from atm_proto import gui
from atm_proto.controller import Controller
from atm_proto.models import Status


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

    def test_cancel_asks_first(self):
        self.app.open_database(self.path, create=True)
        self.new_task()
        for answer, expected in ((False, "QUEUED"), (True, "CANCELLED")):
            with mock.patch.object(gui.messagebox, "askyesno", return_value=answer) as ask:
                self.app.buttons[Status.CANCELLED].invoke()
            ask.assert_called_once()
            self.assertEqual(self.app.headline.cget("text"), expected)
        self.assertEqual(self.enabled(), set())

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

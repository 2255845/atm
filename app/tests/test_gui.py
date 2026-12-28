"""Drives the real window through its own buttons. Skipped without tkinter or a display."""
import contextlib
import io
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

try:
    import tkinter as tk
except ImportError:
    raise unittest.SkipTest("tkinter is not installed")

from atm_app import gui
from atm_app.model import SIMULATED, Status
from atm_app.service import Service
from atm_app.store import Store


class GuiTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "atm.db"
        self.app = None
        self.start()
        self.addCleanup(lambda: self.app.close())
        errors = contextlib.redirect_stderr(io.StringIO())
        errors.__enter__()
        self.addCleanup(errors.__exit__, None, None, None)

    def start(self) -> None:
        """Start the application, closing the previous window first."""
        if self.app:
            self.app.close()
        try:
            root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"no display: {error}")
        self.app = gui.App(root, Service(Store(self.path)), self.path)
        root.update()

    def click(self, button) -> None:
        button.invoke()
        self.app.root.update()

    def enabled(self) -> set[Status]:
        return {status for status, button in self.app.buttons.items() if not button.instate(["disabled"])}

    def new_project(self, name: str = "Демо") -> None:
        self.app.project_name.set(name)
        self.click(self.app.project_button)

    def new_task(self, title: str = "Задача", description: str = "Описание") -> None:
        self.app.task_title.set(title)
        self.app.description.insert("1.0", description)
        self.click(self.app.task_button)

    def feedback(self) -> str:
        return self.app.feedback.cget("text")

    def card(self) -> tuple:
        history = [self.app.history.item(row, "values") for row in self.app.history.get_children()]
        return self.app.headline.cget("text"), self.app.card.get("1.0", "end-1c"), history

    def test_whole_scenario_survives_a_restart(self):
        self.new_project()
        self.new_task('Odd {title} "quoted" \\ [x] $y')
        self.assertEqual(self.enabled(), {Status.ASSIGNED})
        self.click(self.app.buttons[Status.ASSIGNED])
        self.assertEqual(self.enabled(), {Status.RUNNING})
        self.click(self.app.buttons[Status.RUNNING])
        self.assertEqual(self.enabled(), set())
        headline, text, history = before = self.card()
        self.assertIn('Odd {title} "quoted" \\ [x] $y', headline)
        self.assertIn(SIMULATED, text)
        self.assertEqual([row[1].split()[-1] for row in history], ["created", "assigned", "running", "completed"])
        self.assertTrue(all(row[0] for row in history))
        self.start()
        self.assertEqual(self.app.tasks.selection(), ())
        self.app.tasks.selection_set(self.app.tasks.get_children()[0])
        self.app.root.update()
        self.assertEqual(self.card(), before)

    def test_banner_is_visible_and_everything_fits_at_the_smallest_size(self):
        root = self.app.root
        for size in ("1100x700", "900x600"):
            with self.subTest(size=size):
                root.geometry(size)
                root.update()
                banners = [each for each in root.winfo_children()
                           if isinstance(each, tk.Label) and each.cget("text") == gui.BANNER]
                self.assertEqual(gui.BANNER,
                                 "SIMULATION ONLY — NO REAL AGENTS OR PROVIDER ACCOUNTS ARE CONNECTED.")
                self.assertEqual(len(banners), 1)
                for widget in (*banners, self.app.project_button, self.app.task_button, *self.app.buttons.values(),
                               self.app.card, self.app.history, self.app.tasks, self.app.feedback):
                    left, top = widget.winfo_rootx() - root.winfo_rootx(), widget.winfo_rooty() - root.winfo_rooty()
                    self.assertTrue(widget.winfo_viewable(), widget)
                    self.assertGreaterEqual(min(left, top), 0, widget)
                    self.assertLessEqual(left + widget.winfo_width(), root.winfo_width(), widget)
                    self.assertLessEqual(top + widget.winfo_height(), root.winfo_height(), widget)
                    if widget not in (self.app.card, self.app.history, self.app.tasks):
                        self.assertGreaterEqual(widget.winfo_width(), widget.winfo_reqwidth(), widget)

    def test_opening_a_card_changes_nothing(self):
        self.new_project()
        self.new_task("Первая")
        self.click(self.app.buttons[Status.ASSIGNED])
        self.new_task("Вторая")
        with mock.patch.object(self.app.store, "change", side_effect=AssertionError("a task was changed")):
            for item in self.app.tasks.get_children() * 2:
                self.app.tasks.selection_set(item)
                self.app.root.update()
        self.assertEqual([task.status for task in self.app.store.tasks(1)], [Status.ASSIGNED, Status.CREATED])

    def test_selecting_a_project_shows_only_its_tasks(self):
        self.new_project("Один")
        self.new_task("A")
        self.new_project("Два")
        self.assertEqual(self.app.tasks.get_children(), ())
        self.assertEqual(self.app.headline.cget("text"), "Задача не выбрана")
        self.app.projects.selection_set("1")
        self.app.root.update()
        self.assertEqual(len(self.app.tasks.get_children()), 1)

    def test_errors_are_shown_and_input_is_kept(self):
        self.new_task("Без проекта")
        self.assertIn("ОШИБКА: сначала", self.feedback())
        self.assertEqual(self.app.task_title.get(), "Без проекта")
        self.new_project()
        self.new_project()
        self.assertIn("уже есть", self.feedback())

    def test_failed_simulation_is_not_shown_as_success(self):
        self.new_project()
        self.new_task()
        self.click(self.app.buttons[Status.ASSIGNED])
        with mock.patch("atm_app.simulator.ClaudeSimulator.run", side_effect=RuntimeError("сбой")):
            self.click(self.app.buttons[Status.RUNNING])
        headline, text, _ = self.card()
        self.assertIn("Ошибка", headline)
        self.assertIn("RuntimeError: сбой", text)
        self.assertNotIn(SIMULATED, text)
        self.assertEqual(self.enabled(), set())

    def test_task_left_running_can_only_be_marked_interrupted(self):
        self.new_project()
        self.new_task()
        self.click(self.app.buttons[Status.ASSIGNED])
        self.app.store.change(1, Status.RUNNING, "test")
        self.start()
        self.app.tasks.selection_set("1")
        self.app.root.update()
        self.assertEqual(self.enabled(), {Status.INTERRUPTED})
        self.click(self.app.buttons[Status.INTERRUPTED])
        self.assertIn("Прервана", self.card()[0])

    def test_change_made_in_another_window_is_reported_and_reloaded(self):
        self.new_project()
        self.new_task()
        Service(self.app.store).assign(1)
        self.click(self.app.buttons[Status.ASSIGNED])
        self.assertIn("InvalidTransition", self.feedback())
        self.assertEqual(self.enabled(), {Status.RUNNING})

    def test_unreadable_task_leaves_an_empty_card(self):
        self.new_project()
        self.new_task()
        with mock.patch.object(self.app.store, "events", side_effect=sqlite3.OperationalError("broken")):
            self.app.tasks.event_generate("<<TreeviewSelect>>")
            self.app.root.update()
        self.assertIn("broken", self.feedback())


class MainTest(unittest.TestCase):
    def test_main_creates_the_database_and_opens_the_window(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "atm.db"
            seen = []

            def loop(root, *args):
                root.update()
                seen.append(root.title())
                root.tk.call(*root.tk.splitlist(root.protocol("WM_DELETE_WINDOW")))

            try:
                tk.Tk().destroy()
            except tk.TclError as error:
                self.skipTest(f"no display: {error}")
            with mock.patch("sys.argv", ["atm_app", str(path)]), mock.patch.object(tk.Tk, "mainloop", loop):
                gui.main()
            self.assertEqual(len(seen), 1)
            self.assertTrue(path.exists())

    def test_refused_database_is_reported(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "text.db"
            path.write_text("not a database " * 100)
            with mock.patch("sys.argv", ["atm_app", str(path)]), \
                    mock.patch.object(gui.messagebox, "showerror") as shown:
                try:
                    with self.assertRaises(SystemExit):
                        gui.main()
                except tk.TclError as error:
                    self.skipTest(f"no display: {error}")
            shown.assert_called_once()


if __name__ == "__main__":
    unittest.main()

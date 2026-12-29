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
    from tkinter import font
except ImportError:
    raise unittest.SkipTest("tkinter is not installed")

from atm_app import gui
from atm_app.model import SIMULATED, Status
from atm_app.service import Service
from atm_app.simulator import ClaudeSimulator
from atm_app.store import SIDECARS, Store

LONG = ("Очень длинное название с пробелами " * 12 + "НеразрывноеСлово" * 25 + " 🙂👩‍💻 e\u0301 漢字 " + "конец")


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

    def start(self, scaling: float | None = None) -> None:
        """Start the application, closing the previous window first."""
        if self.app:
            self.app.close()
        try:
            root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"no display: {error}")
        if scaling:
            root.tk.call("tk", "scaling", scaling)
            for name in font.names(root):  # the standard fonts were measured before the scaling was changed
                named = font.nametofont(name, root)
                named.configure(size=named.cget("size"))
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

    @staticmethod
    def shown(text: tk.Text) -> str:
        return text.get("1.0", "end-1c")

    def feedback(self) -> str:
        return self.shown(self.app.feedback)

    def card(self) -> tuple:
        """Headline, card text and history as (time and transition, note) pairs."""
        lines = self.shown(self.app.history).splitlines()
        return self.app.headline.cget("text"), self.shown(self.app.card), list(zip(lines[::2], lines[1::2]))

    def rows(self, sql: str) -> list[tuple]:
        """Read the file through a separate connection, so that the application's own reads are not trusted."""
        db = sqlite3.connect(self.path)
        try:
            return db.execute(sql).fetchall()
        finally:
            db.close()

    def stored(self) -> tuple:
        return self.rows("SELECT * FROM projects"), self.rows("SELECT * FROM tasks"), self.rows("SELECT * FROM events")

    def unreadable(self, name: str = "projects"):
        """From now on one of the reads behind a screen refresh fails. Writing still works."""
        return mock.patch.object(self.app.store, name, side_effect=sqlite3.OperationalError("read failed"))

    def assert_empty_and_locked(self) -> None:
        self.assertEqual((self.app.projects.get_children(), self.app.tasks.get_children()), ((), ()))
        self.assertEqual(self.card(), ("Нет данных", "", []))
        for button in (self.app.project_button, self.app.task_button, *self.app.buttons.values()):
            self.assertTrue(button.instate(["disabled"]), button.cget("text"))
        self.assertFalse(self.app.refresh_button.instate(["disabled"]))

    def test_whole_scenario_survives_a_restart(self):
        self.new_project()
        self.new_task('Odd {title} "quoted" \\ [x] $y')
        self.assertEqual(self.enabled(), {Status.ASSIGNED})
        self.click(self.app.buttons[Status.ASSIGNED])
        self.assertEqual(self.enabled(), {Status.RUNNING})
        self.click(self.app.buttons[Status.RUNNING])
        self.assertEqual(self.enabled(), set())
        headline, text, history = before = self.card()
        self.assertIn("Завершена (симуляция)", headline)
        self.assertIn('Odd {title} "quoted" \\ [x] $y', text)
        self.assertIn(SIMULATED, text)
        self.assertEqual([row[0].split()[-1] for row in history], ["created", "assigned", "running", "completed"])
        self.assertTrue(all(row[0][:4].strip() and row[1] for row in history))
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
                    if widget not in (self.app.card, self.app.history, self.app.tasks, self.app.feedback):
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
        self.assert_empty_and_locked()

    # R1-01: the change is committed, then the screen cannot be refreshed

    def check_saved_once(self, button, handler, refill, before: tuple, added: tuple[int, int, int]) -> None:
        """Press the button while reading is broken, repeat the action in every way, then recover."""
        refill()
        with self.unreadable():
            self.click(button)
            self.assertTrue(self.feedback().startswith("СОХРАНЕНО: "), self.feedback())
            self.assertIn("экран обновить не удалось: OperationalError: read failed", self.feedback())
            self.assertNotIn("не сохранено", self.feedback())
            self.assert_empty_and_locked()
            after = self.stored()
            self.assertEqual(tuple(len(new) - len(old) for new, old in zip(after, before)), added)
            refill()  # the same input again, so that nothing but the application itself prevents a duplicate
            self.click(button)
            handler()
            self.app.root.update()
            self.assertIn("ничего не сделано", self.feedback())
            self.click(self.app.refresh_button)
            self.assertIn("базу прочитать не удалось", self.feedback())
            self.assert_empty_and_locked()
        self.assertEqual(self.stored(), after)
        self.click(self.app.refresh_button)
        self.assertEqual(self.feedback(), "Экран обновлён.")
        self.assertEqual(self.stored(), after)

    def test_saved_project_is_not_repeated_after_a_failed_refresh(self):
        self.check_saved_once(self.app.project_button, self.app.create_project,
                              lambda: self.app.project_name.set("Демо"), self.stored(), (1, 0, 0))
        self.assertEqual(self.app.projects.item("1", "values"), ("Демо",))

    def test_saved_task_is_not_repeated_after_a_failed_refresh(self):
        self.new_project()

        def refill():
            self.assertEqual(self.app.task_title.get(), "")  # cleared by the first, committed action
            self.app.task_title.set("Задача")
            self.app.description.insert("1.0", "Описание")

        self.check_saved_once(self.app.task_button, self.app.create_task, refill, self.stored(), (0, 1, 1))
        self.assertIn("Задача", self.card()[1])
        self.assertEqual(self.enabled(), {Status.ASSIGNED})

    def test_saved_assignment_and_run_are_not_repeated_after_a_failed_refresh(self):
        self.new_project()
        self.new_task()
        self.check_saved_once(self.app.buttons[Status.ASSIGNED], lambda: self.app.act(self.app.service.assign),
                              lambda: None, self.stored(), (0, 0, 1))
        self.assertEqual(self.enabled(), {Status.RUNNING})
        run = ClaudeSimulator.run
        with mock.patch.object(ClaudeSimulator, "run", autospec=True, side_effect=run) as simulator:
            self.check_saved_once(self.app.buttons[Status.RUNNING], lambda: self.app.act(self.app.service.simulate),
                                  lambda: None, self.stored(), (0, 0, 2))
        simulator.assert_called_once()
        self.assertEqual(self.rows("SELECT to_status FROM events ORDER BY id"),
                         [("created",), ("assigned",), ("running",), ("completed",)])
        self.assertIn(SIMULATED, self.card()[1])

    def test_unsaved_task_is_reported_as_unsaved_and_can_be_repeated(self):
        self.new_project()
        before = self.stored()
        with mock.patch.object(self.app.store, "_add_event", side_effect=sqlite3.OperationalError("disk full")):
            self.new_task()
        self.assertEqual(self.feedback(), "ОШИБКА: не сохранено: OperationalError: disk full")
        self.assertEqual((self.app.task_title.get(), self.shown(self.app.description)), ("Задача", "Описание"))
        self.assertEqual(self.stored(), before)
        self.click(self.app.task_button)
        self.assertEqual([len(table) for table in self.stored()], [1, 1, 1])

    def test_unsaved_result_is_reported_with_the_recorded_run(self):
        self.new_project()
        self.new_task()
        self.click(self.app.buttons[Status.ASSIGNED])
        change = self.app.store.change

        def broken(task_id, to, *args, **fields):
            if to is Status.COMPLETED:
                raise sqlite3.OperationalError("disk full")
            return change(task_id, to, *args, **fields)

        with mock.patch.object(self.app.store, "change", side_effect=broken):
            self.click(self.app.buttons[Status.RUNNING])
        self.assertIn("Запуск симуляции записан, но её итог не сохранён", self.feedback())
        self.assertEqual(self.enabled(), {Status.INTERRUPTED})

    def test_report_about_a_saved_change_survives_a_later_read_error(self):
        self.new_project()
        self.app.task_title.set("Задача")
        self.app.task_button.invoke()
        with self.unreadable():
            self.app.root.update()  # Tk now reports the new selection, and the application reads again
        self.assertIn("Задача #1 создана", self.feedback())

    # R1-02: no stale data after a failed read

    def test_failed_read_empties_the_window_at_every_stage(self):
        self.new_project("Один")
        self.new_task("A")
        self.new_project("Два")
        self.new_task("B")
        for name in ("projects", "tasks", "events"):
            for action in ("another project", "refresh"):
                with self.subTest(read=name, action=action):
                    self.app.load(2, 2)
                    self.app.root.update()
                    self.assertIn("B", self.card()[1])
                    with self.unreadable(name):
                        if action == "refresh":
                            self.click(self.app.refresh_button)
                        elif name == "events":
                            continue  # another project opens without a task, so no history is read
                        else:
                            self.app.projects.selection_set("1")
                            self.app.root.update()
                        self.assertIn("read failed", self.feedback())
                        self.assert_empty_and_locked()
                    self.click(self.app.refresh_button)
                    self.assertEqual(len(self.app.projects.get_children()), 2)
                    self.assertEqual(len(self.app.tasks.get_children()), 1)

    def test_both_errors_are_shown_and_the_first_one_comes_first(self):
        self.new_project()
        self.new_task()
        with mock.patch.object(self.app.store, "_add_event", side_effect=sqlite3.OperationalError("first")), \
                self.unreadable():
            self.click(self.app.buttons[Status.ASSIGNED])
        self.assertRegex(self.feedback(), "(?s)^ОШИБКА: не сохранено.*first.*read failed")
        self.assert_empty_and_locked()

    def test_unreadable_database_at_start_can_be_refreshed(self):
        self.new_project()
        with mock.patch.object(Store, "projects", side_effect=sqlite3.OperationalError("read failed")):
            self.start()
            self.assertIn("read failed", self.feedback())
            self.assert_empty_and_locked()
        self.click(self.app.refresh_button)
        self.assertEqual(len(self.app.projects.get_children()), 1)

    # R1-03: long text

    def test_long_unicode_text_is_complete_and_reachable_at_every_size(self):
        self.new_project(LONG + " проект")
        self.new_task(LONG + " задача", "Описание " * 300 + "последнее слово")
        with mock.patch.object(ClaudeSimulator, "run", side_effect=RuntimeError(LONG)):
            self.click(self.app.buttons[Status.ASSIGNED])
            self.click(self.app.buttons[Status.RUNNING])
        note = "Событие " + LONG
        self.app.store.create_task(1, "Вторая", "")
        self.app.store.change(2, Status.ASSIGNED, note, assignee="claude-simulator")
        for scaling in (1.0, 96 / 72, 1.5, 2.0):
            self.start(scaling)
            for task, parts in ((1, (LONG + " проект", LONG + " задача", "последнее слово", "RuntimeError: " + LONG)),
                                (2, (LONG + " проект",))):
                self.app.load(1, task)
                for size in ((1100, 700), (900, 600)):
                    with self.subTest(scaling=scaling, task=task, size=size):
                        root = self.app.root
                        root.geometry("{}x{}".format(*size))
                        root.update()
                        for part in parts:
                            self.assertIn(part, self.shown(self.app.card))
                        if task == 2:
                            self.assertIn(note, self.shown(self.app.history))
                        for text in (self.app.card, self.app.history, self.app.feedback):
                            self.assertEqual(text.xview(), (0.0, 1.0))  # wrapped, nothing is beyond the right edge
                            for index in ("1.0", "end-1c"):
                                text.see(index)
                                root.update()
                                self.assertIsNotNone(text.bbox(index) or text.bbox(f"{index} -1c"), (text, index))
                            self.assertGreater(text.winfo_height(), 2 * font.Font(root, text.cget("font")).metrics(
                                "linespace"))
                        for widget in (self.app.project_button, self.app.task_button, self.app.refresh_button,
                                       self.app.card, self.app.history, self.app.feedback, *self.app.buttons.values()):
                            right = widget.winfo_rootx() - root.winfo_rootx() + widget.winfo_width()
                            bottom = widget.winfo_rooty() - root.winfo_rooty() + widget.winfo_height()
                            self.assertTrue(widget.winfo_viewable())
                            self.assertLessEqual(right, root.winfo_width())
                            self.assertLessEqual(bottom, root.winfo_height())
                        for button in (self.app.project_button, self.app.task_button, *self.app.buttons.values()):
                            self.assertGreaterEqual(button.winfo_width(), button.winfo_reqwidth())
                            self.assertGreaterEqual(button.winfo_height(), button.winfo_reqheight())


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

    def run_main(self, path: Path, answer: bool | None = None) -> tuple[mock.Mock, mock.Mock, int]:
        """Start the application on this path. Returns the question, the error box and the number of opened windows."""
        opened = []

        def loop(root, *args):
            root.update()
            opened.append(root.state())
            root.tk.call(*root.tk.splitlist(root.protocol("WM_DELETE_WINDOW")))

        try:
            tk.Tk().destroy()
        except tk.TclError as error:
            self.skipTest(f"no display: {error}")
        with mock.patch("sys.argv", ["atm_app", str(path)]), mock.patch.object(tk.Tk, "mainloop", loop), \
                mock.patch.object(gui.messagebox, "askyesno", return_value=answer) as asked, \
                mock.patch.object(gui.messagebox, "showerror") as failed, contextlib.suppress(SystemExit):
            gui.main()
        self.assertIn(opened, ([], ["normal"]))
        return asked, failed, len(opened)

    def test_empty_file_is_used_only_after_an_informed_yes(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "atm.db"
            path.touch()
            asked, failed, windows = self.run_main(path, False)
            self.assertEqual((windows, path.read_bytes(), list(Path(folder).iterdir())), (0, b"", [path]))
            asked.assert_called_once()
            failed.assert_not_called()
            self.assertEqual(asked.call_args.kwargs["default"], "no")
            self.assertIn(str(path), asked.call_args.args[1])
            self.assertIn("могли быть потеряны", asked.call_args.args[1])
            asked, failed, windows = self.run_main(path, True)
            self.assertEqual((asked.call_count, failed.call_count, windows), (1, 0, 1))
            asked, failed, windows = self.run_main(path)
            self.assertEqual((asked.call_count, failed.call_count, windows), (0, 0, 1))

    def test_leftover_sqlite_file_is_reported_without_a_question(self):
        for suffix in SIDECARS:
            with self.subTest(suffix), tempfile.TemporaryDirectory() as folder:
                path, leftover = Path(folder) / "atm.db", Path(folder) / f"atm.db{suffix}"
                path.touch()
                leftover.write_bytes(b"leftover" * 100)
                asked, failed, windows = self.run_main(path, True)
                self.assertEqual((asked.call_count, failed.call_count, windows), (0, 1, 0))
                self.assertIn(leftover.name, failed.call_args.args[1])
                self.assertEqual((path.read_bytes(), leftover.read_bytes()), (b"", b"leftover" * 100))
                self.assertEqual(len(list(Path(folder).iterdir())), 2)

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

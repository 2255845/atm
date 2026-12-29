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
from atm_app import store as storage
from atm_app.model import SIMULATED, Kind, State, Status
from atm_app.service import Service
from atm_app.simulator import ClaudeSimulator
from atm_app.store import NOTICE, SCHEMA, SCHEMA_V1, SIDECARS, Store, create_database

from .test_operations import Faulty

LONG = ("Очень длинное название с пробелами " * 12 + "НеразрывноеСлово" * 25 + " 🙂👩‍💻 e\u0301 漢字 " + "конец")


class WindowCase(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name).resolve() / "atm.db"
        waiting = mock.patch.object(storage, "SIDECAR_WAIT", 0)
        waiting.start()
        self.addCleanup(waiting.stop)
        create_database(self.path)
        self.app = None
        self.start()
        self.addCleanup(lambda: self.app.close())
        errors = contextlib.redirect_stderr(io.StringIO())
        errors.__enter__()
        self.addCleanup(errors.__exit__, None, None, None)

    def start(self, scaling: float | None = None, mapped: bool = False) -> None:
        """Start the application, closing the previous window first. mapped: the empty window is on the screen before."""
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
        if mapped:
            root.update()
        self.app = gui.App(root, Service(Store(self.path)), self.path)
        root.update()

    def show(self, project: int | None, task: int | None) -> None:
        self.app.wanted = project, task
        self.app.reload()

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

    def outside(self, *statements: str) -> None:
        """Change the data behind ATM's back, but leave the structure as it was."""
        triggers = [sql for sql in SCHEMA if "TRIGGER" in sql]
        db = sqlite3.connect(self.path)
        for sql in ("PRAGMA ignore_check_constraints = ON", *(f"DROP TRIGGER {sql.split()[2]}" for sql in triggers),
                    *statements, *triggers):
            db.execute(sql)
        db.commit()
        db.close()

    def unreadable(self, name: str = "projects"):
        """From now on one of the reads behind a screen refresh fails. Writing still works."""
        return mock.patch.object(self.app.store, name, side_effect=sqlite3.OperationalError("read failed"))

    def assert_empty_and_locked(self) -> None:
        self.assertEqual((self.app.projects.get_children(), self.app.tasks.get_children()), ((), ()))
        self.assertEqual(self.card(), ("Нет данных", "", []))
        for button in (self.app.project_button, self.app.task_button, *self.app.buttons.values()):
            self.assertTrue(button.instate(["disabled"]), button.cget("text"))
        self.assertFalse(self.app.refresh_button.instate(["disabled"]))


class GuiTest(WindowCase):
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
        self.assertIn("ОШИБКА: не сохранено: сначала", self.feedback())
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
        self.click(self.app.settle_button)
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
            self.assertIn("Но экран обновить не удалось: OperationalError: read failed", self.feedback())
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
            self.assertTrue(self.feedback().startswith("СОХРАНЕНО: "), self.feedback())
            self.assert_empty_and_locked()
        self.assertEqual(self.stored(), after)
        self.click(self.app.refresh_button)
        self.assertTrue(self.feedback().startswith("СОХРАНЕНО: "), self.feedback())
        self.assertNotIn("не удалось", self.feedback())
        self.assertEqual((self.app.project_name.get(), self.app.task_title.get(), self.app.read_description()),
                         ("", "", ""))
        self.assertEqual(self.stored(), after)

    def test_saved_project_is_not_repeated_after_a_failed_refresh(self):
        self.check_saved_once(self.app.project_button, self.app.create_project,
                              lambda: self.app.project_name.set("Демо"), self.stored(), (1, 0, 0))
        self.assertEqual(self.app.projects.item("1", "values"), ("Демо",))

    def test_saved_task_is_not_repeated_after_a_failed_refresh(self):
        self.new_project()

        def refill():
            self.app.task_title.set("Задача")
            self.app.description.delete("1.0", "end")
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
        self.assertEqual(self.feedback(), "СОХРАНЕНО: запуск задачи #1. Итог не сохранён. "
                                          "Причина: OperationalError: disk full")
        self.assertEqual(self.enabled(), {Status.INTERRUPTED})

    def test_report_about_a_saved_change_survives_a_later_read_error(self):
        self.new_project()
        self.app.task_title.set("Задача")
        self.app.task_button.invoke()
        with self.unreadable():
            self.app.root.update()  # Tk now reports the new selection, and the application reads again
        self.assertIn("СОХРАНЕНО: задача #1 создана", self.feedback())

    # R1-02: no stale data after a failed read

    def test_failed_read_empties_the_window_at_every_stage(self):
        self.new_project("Один")
        self.new_task("A")
        self.new_project("Два")
        self.new_task("B")
        for name in ("projects", "tasks", "events"):
            for action in ("another project", "refresh"):
                with self.subTest(read=name, action=action):
                    self.show(2, 2)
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
                self.show(1, task)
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


class ActionCase(WindowCase):
    """The windows are real. The errors are not: they are put at exact places."""

    ACTIONS = ("project", "task", "assign", "run", "failed run", "interrupt")

    def setUp(self) -> None:
        super().setUp()
        dialog = mock.patch.object(gui.messagebox, "showerror")
        self.dialog = dialog.start()
        self.addCleanup(dialog.stop)
        self.count = 0

    def notices(self) -> list[Path]:
        return sorted(self.path.parent.glob(f"{NOTICE}*"))

    @staticmethod
    def inject(*args, **kwargs):
        raise tk.TclError("injected")

    def prepare(self, action: str):
        """A new project and, if needed, a task in the right state. Returns the button, its handler and new rows."""
        app, store, self.count = self.app, self.app.store, self.count + 1
        project = store.create_project(f"Проект {self.count}").id
        task = None
        if action not in ("project", "task"):
            task = store.create_task(project, "Задача", "").id
            if action != "assign":
                store.change(task, Status.ASSIGNED, "test", assignee="claude-simulator")
            if action == "interrupt":
                store.change(task, Status.RUNNING, "test")
        self.show(project, task)
        app.root.update()
        self.assertFalse(app.locked)
        app.rows.clear()  # so that every list is drawn again and every injected error is reached
        service = app.service
        return {
            "project": (app.project_button, app.create_project, (1, 0, 0)),
            "task": (app.task_button, app.create_task, (0, 1, 1)),
            "assign": (app.buttons[Status.ASSIGNED], lambda: app.act(service.assign), (0, 0, 1)),
            "run": (app.buttons[Status.RUNNING], lambda: app.act(service.simulate), (0, 0, 2)),
            "failed run": (app.buttons[Status.RUNNING], lambda: app.act(service.simulate), (0, 0, 2)),
            "interrupt": (app.buttons[Status.INTERRUPTED], lambda: app.act(service.mark_interrupted), (0, 0, 1)),
        }[action]

    def fill(self, action: str) -> None:
        if action == "project":
            self.app.project_name.set(f"Новый {self.count}")
        if action == "task":
            self.app.task_title.set("Новая")
            self.app.description.delete("1.0", "end")
            self.app.description.insert("1.0", "Описание")

    def fields(self) -> tuple[str, str, str]:
        return self.app.project_name.get(), self.app.task_title.get(), self.app.read_description()

    def faults(self, action: str) -> dict[str, list[tuple[object, str]]]:
        """Every step of a refresh after COMMIT, in order. Each one is a method that will fail."""
        app = self.app
        fields = {"project": {"project name": [(app.project_name, "set")]},
                  "task": {"title": [(app.task_title, "set")], "description": [(app.description, "delete")]}}
        return {
            "first step, reading": [(app.store, "snapshot")],
            **fields.get(action, {}),
            "project list, clearing": [(app.projects, "delete")], "project list": [(app.projects, "insert")],
            "project selection": [(app.projects, "selection_set")],
            **({} if action == "project" else {"task list": [(app.tasks, "insert")],
                                               "task selection": [(app.tasks, "selection_set")]}),
            "headline": [(app.headline, "configure")], "card": [(app.card, "insert")],
            "history": [(app.history, "insert")], "window title": [(app.root, "title")],
            "message": [(app.feedback, "insert")], "message colour": [(app.feedback, "configure")],
            **{f"button {number}": [(button, "state")] for number, button in enumerate(
                (app.project_button, app.task_button, *app.buttons.values()))},
            "message and title": [(app.feedback, "insert"), (app.root, "title")],
        }

    @contextlib.contextmanager
    def broken(self, places: list[tuple[object, str]]):
        with contextlib.ExitStack() as stack:
            mocks = [stack.enter_context(mock.patch.object(*place, side_effect=self.inject)) for place in places]
            yield
            for each in mocks:
                each.assert_called()

    def counts(self) -> tuple[int, ...]:
        return tuple(len(table) for table in self.stored())

    def assert_told_as_saved(self) -> None:
        """Through whichever channel worked."""
        texts = [self.feedback(), self.app.root.wm_title(), *(call.args[1] for call in self.dialog.call_args_list)]
        self.assertTrue(any(text.startswith("СОХРАНЕНО: ") for text in texts), texts)
        self.assertFalse(any("не сохранено" in text for text in texts), texts)

    def try_everything(self, button, handler) -> None:
        """No way may lead to a second write. Buttons are enabled by force: their look must not matter."""
        app = self.app
        app.create_project(), app.create_task()
        for action in (app.service.assign, app.service.simulate, app.service.mark_interrupted):
            app.act(action)
        handler()
        if not isinstance(button.state, mock.Mock):
            button.state(["!disabled"])
            with mock.patch.object(app, "write", side_effect=app.write) as write:
                button.invoke()  # what a mouse click ends with
                app.root.tk.call("ttk::button::activate", button)  # what the space key calls
                self.assertEqual(write.call_count, 2)
            button.state(["disabled"])
        app.root.update()


class LockTest(ActionCase):
    """T3-03: after COMMIT the window stays locked until it has shown the saved state completely."""

    def test_error_at_any_step_after_commit(self):
        run = ClaudeSimulator.run
        for action in self.ACTIONS:
            for name in self.faults(action):
                with self.subTest(action=action, error=name):
                    button, handler, added = self.prepare(action)
                    self.dialog.reset_mock()
                    before = self.counts()
                    self.fill(action)
                    outcome = RuntimeError("сбой") if action == "failed run" else run
                    with mock.patch.object(ClaudeSimulator, "run", autospec=True, side_effect=outcome) as simulator:
                        with self.broken(self.faults(action)[name]):
                            self.click(button)
                            self.assertTrue(self.app.locked)
                            self.assert_told_as_saved()
                            after = self.stored()
                            self.assertEqual(tuple(b - a for a, b in zip(before, self.counts())), added)
                            self.try_everything(button, handler)
                            self.assertTrue(self.app.locked)
                            self.app.rows.clear()
                            self.click(self.app.refresh_button)  # the first recovery fails too
                            self.assertTrue(self.app.locked)
                            self.assert_told_as_saved()
                            self.try_everything(button, handler)
                            self.assertEqual(self.stored(), after)
                        self.click(self.app.refresh_button)
                        self.assertEqual(simulator.call_count, int("run" in action))
                    self.assertFalse(self.app.locked)
                    self.assertTrue(self.feedback().startswith("СОХРАНЕНО: "), self.feedback())
                    self.assertNotIn("не удалось", self.feedback())
                    self.assertEqual(self.app.root.title(), gui.TITLE)
                    self.assertEqual(self.fields(), ("", "", ""))
                    self.assertEqual(self.stored(), after)
                    self.assertEqual(len(self.app.projects.get_children()), len(after[0]))
                    self.assertEqual(self.notices(), [])
                    self.app.project_name.set(f"После {self.count}")
                    self.click(self.app.project_button)
                    self.assertEqual(self.counts()[0], len(after[0]) + 1)

    def test_all_channels_of_the_window_fail(self):
        for writable in (True, False):
            for action in self.ACTIONS:
                with self.subTest(action=action, writable=writable):
                    button, handler, added = self.prepare(action)
                    before = self.counts()
                    self.fill(action)
                    self.dialog.side_effect = self.inject
                    failure = contextlib.nullcontext() if writable else mock.patch.object(
                        storage, "create_new", side_effect=PermissionError("refused"))
                    errors = io.StringIO()
                    with failure, contextlib.redirect_stderr(errors), \
                            self.broken([(self.app.feedback, "insert"), (self.app.root, "title")]):
                        self.click(button)
                        self.assertTrue(self.app.locked)
                        self.assertTrue(self.app.report.saved)
                        after = self.stored()
                        self.assertEqual(tuple(b - a for a, b in zip(before, self.counts())), added)
                        self.click(self.app.refresh_button)
                        self.try_everything(button, handler)
                        self.assertTrue(self.app.locked)
                        self.assertEqual(self.stored(), after)
                    self.dialog.side_effect = None
                    self.dialog.assert_called()
                    self.assertEqual("Файл с этим сообщением не сохранён" in errors.getvalue(), not writable)
                    if writable:
                        (notice,) = self.notices()  # the second failure had nothing new to tell
                        text = notice.read_text(encoding="utf-8")
                        self.assertIn(f"База: {self.path}\n", text)
                        self.assertRegex(text, rf"(?m)^СОХРАНЕНО: .* \(операция [0-9a-f]{{8}}\)$")
                        self.assertNotIn("не сохранено", text)
                        notice.unlink()
                    else:
                        self.assertEqual(self.notices(), [])
                    self.click(self.app.refresh_button)
                    self.assertFalse(self.app.locked)
                    self.assertTrue(self.feedback().startswith("СОХРАНЕНО: "))
                    self.assertEqual(self.stored(), after)

    def test_nested_calls_cannot_write(self):
        """Tk may call a handler from inside a write, a refresh or an open dialog."""
        for action in self.ACTIONS:
            for place in ("write", "refresh", "dialog"):
                with self.subTest(action=action, place=place):
                    button, handler, added = self.prepare(action)
                    before, calls = self.counts(), []
                    self.fill(action)

                    def nested() -> None:
                        if not calls:
                            calls.append(self.app.locked)
                            handler(), self.app.create_project(), self.app.create_task()
                            self.app.refresh(), self.app.open_selected()

                    with contextlib.ExitStack() as stack:
                        if place == "write":
                            check = storage.check_database
                            stack.enter_context(mock.patch.object(
                                storage, "check_database", lambda db: (check(db), nested())))
                        elif place == "refresh":
                            insert = self.app.card.insert
                            stack.enter_context(mock.patch.object(
                                self.app.card, "insert", lambda *values: (insert(*values), nested())))
                        else:
                            self.dialog.side_effect = lambda *args, **kwargs: nested()
                            stack.enter_context(self.broken([(self.app.feedback, "insert"), (self.app.root, "title")]))
                        self.click(button)
                    self.dialog.side_effect = None
                    self.assertEqual(calls, [True])
                    self.assertEqual(tuple(b - a for a, b in zip(before, self.counts())), added)
                    self.assertEqual(self.app.locked, place == "dialog")
                    self.click(self.app.refresh_button)
                    self.assertFalse(self.app.locked)

    def test_selection_does_not_unlock(self):
        self.prepare("project")
        self.fill("project")
        with self.broken([(self.app.headline, "configure")]):
            self.click(self.app.project_button)
        self.app.projects.insert("", "end", iid="1", values=("x",))
        self.app.projects.selection_set("1")
        self.app.root.update()
        self.assertTrue(self.app.locked)
        self.assertTrue(self.feedback().startswith("СОХРАНЕНО: "))

    def test_text_changed_by_the_user_is_kept(self):
        self.prepare("task")
        self.fill("task")
        with self.broken([(self.app.store, "snapshot")]):
            self.click(self.app.task_button)
            self.app.task_title.set("Следующая")
        self.click(self.app.refresh_button)
        self.assertEqual(self.fields(), ("", "Следующая", ""))

    def test_double_click_saves_once(self):
        self.new_project()
        self.new_task()
        for button, before in ((self.app.buttons[Status.ASSIGNED], 1), (self.app.buttons[Status.RUNNING], 2)):
            self.app.root.update()
            button.event_generate("<Enter>")
            for _ in range(2):
                button.event_generate("<ButtonPress-1>", x=5, y=5)
                button.event_generate("<ButtonRelease-1>", x=5, y=5)
            self.app.root.update()
            self.assertEqual(self.counts()[2], before + (1 if before == 1 else 2))

    def test_ctrl_c_and_unexpected_errors_lock_the_window(self):
        self.prepare("project")
        self.fill("project")
        with mock.patch.object(self.app.store, "snapshot", side_effect=KeyboardInterrupt):
            self.click(self.app.project_button)
        self.assertTrue(self.app.locked)
        self.assertTrue(self.feedback().startswith("СОХРАНЕНО: "), self.feedback())
        after = self.stored()
        self.app.create_project()
        self.assertEqual(self.stored(), after)
        self.click(self.app.refresh_button)
        self.assertEqual((self.app.locked, self.fields()), (False, ("", "", "")))

        def surprise():
            raise RuntimeError("неожиданно")

        self.app.root.after_idle(surprise)
        self.app.root.update()
        self.assertTrue(self.app.locked)
        self.assertIn("неожиданно", self.feedback())
        self.assert_empty_and_locked()
        self.click(self.app.refresh_button)
        self.assertFalse(self.app.locked)

    def test_error_reported_by_tk_during_a_refresh_is_not_overlooked(self):
        self.prepare("project")
        insert = self.app.card.insert
        with mock.patch.object(self.app.card, "insert", lambda *values: (
                insert(*values), self.app.busy and values[1] and self.app.fail(tk.TclError("injected")))):
            self.click(self.app.refresh_button)
        self.assertTrue(self.app.locked)
        self.click(self.app.refresh_button)
        self.assertFalse(self.app.locked)

    def test_ctrl_c_during_the_run_is_recorded_and_told(self):
        button, _, _ = self.prepare("run")
        with mock.patch.object(ClaudeSimulator, "run", side_effect=KeyboardInterrupt):
            self.click(button)
        self.assertTrue(self.app.locked)
        self.assertRegex(self.feedback(), r"^СОХРАНЕНО: задача #\d+: прервана")
        self.click(self.app.refresh_button)
        self.assertIn("Прервана", self.card()[0])

    def test_unsaved_result_cannot_lead_to_a_second_run(self):
        button, handler, _ = self.prepare("run")
        before, change = self.counts(), self.app.store.change

        def broken(task_id, to, *args, **fields):
            if to is Status.COMPLETED:
                raise sqlite3.OperationalError("disk full")
            return change(task_id, to, *args, **fields)

        with mock.patch.object(self.app.store, "change", side_effect=broken), \
                self.broken([(self.app.history, "insert")]):
            self.click(button)
            self.assertRegex(self.feedback(), r"^СОХРАНЕНО: запуск задачи #\d+\. Итог не сохранён\..*disk full")
            self.try_everything(button, handler)
        self.click(self.app.refresh_button)
        self.assertEqual(self.enabled(), {Status.INTERRUPTED})
        handler()
        self.assertEqual(self.counts()[2] - before[2], 1)

    def test_error_before_commit_keeps_the_text_and_can_be_repeated(self):
        for action in ("project", "task"):
            with self.subTest(action):
                button, _, added = self.prepare(action)
                before = self.counts()
                self.fill(action)
                fields = self.fields()
                with mock.patch.object(storage, "check_database", side_effect=sqlite3.OperationalError("disk full")):
                    self.click(button)
                    self.assertTrue(self.app.locked)
                    self.assertTrue(self.feedback().startswith("ОШИБКА: не сохранено: "), self.feedback())
                    self.click(self.app.refresh_button)
                    self.assertTrue(self.app.locked)
                self.assertEqual((self.counts(), self.fields()), (before, fields))
                self.click(self.app.refresh_button)
                self.assertFalse(self.app.locked)
                self.assertTrue(self.feedback().startswith("ОШИБКА: не сохранено: "), self.feedback())
                self.click(button)
                self.assertEqual(tuple(b - a for a, b in zip(before, self.counts())), added)
                self.assertEqual(self.notices(), [])

    def test_damage_in_another_task_stops_every_button(self):
        victim = self.app.store.create_task(self.app.store.create_project("Чужой").id, "Другая", "").id
        for action in self.ACTIONS:
            last = "(SELECT max(id) FROM events)"
            for name, damage, repair, place in (
                    ("history", f"UPDATE events SET from_status = 'running' WHERE task_id = {victim}",
                     f"UPDATE events SET from_status = NULL WHERE task_id = {victim}", f"задача #{victim}, событие #1"),
                    ("gap", f"UPDATE events SET id = id + 1 WHERE id = {last}",
                     f"UPDATE events SET id = id - 1 WHERE id = {last}", "общая история")):
                with self.subTest(action=action, damage=name):
                    button, handler, added = self.prepare(action)
                    self.fill(action)
                    before = self.counts()
                    self.outside(damage)
                    self.click(button)
                    self.assertRegex(self.feedback(), f"^ОШИБКА: не сохранено: .*{place}")
                    self.assert_empty_and_locked()
                    self.try_everything(button, handler)
                    self.click(self.app.refresh_button)
                    self.assertTrue(self.app.locked)
                    self.assertEqual(self.counts(), before)
                    self.outside(repair)
                    self.click(self.app.refresh_button)
                    self.assertFalse(self.app.locked)
                    self.click(button)
                    self.assertEqual(tuple(b - a for a, b in zip(before, self.counts())), added)


class UncertainTest(ActionCase):
    """R3-03a and R3-03b, through the buttons. COMMITs fail at exact places: see Faulty."""

    COMMITS = {"project": 2, "task": 2, "assign": 2, "run": 3, "failed run": 3, "interrupt": 2}

    def each(self, body) -> None:
        for action, commits in self.COMMITS.items():
            for number in range(1, commits + 1):
                for fault in ("saved", "lost"):
                    with self.subTest(action=action, commit=number, fault=fault):
                        button, handler, _ = self.prepare(action)
                        self.fill(action)
                        body(action, number if fault == "saved" else number - 1, {number: fault}, button, handler)

    def press(self, button, faults: dict[int, str]) -> None:
        real = self.app.store._db
        self.app.store._db = Faulty(real, faults)
        self.click(button)
        self.app.store._db = real

    @staticmethod
    def added(action: str, last: int) -> tuple[int, int, int]:
        """New rows if the COMMITs up to this one have worked."""
        return (0, 0, 0) if last < 2 else {"project": (1, 0, 0), "task": (0, 1, 1)}.get(action, (0, 0, last - 1))

    def check_added(self, before: tuple[int, ...], added: tuple[int, ...]) -> None:
        self.assertEqual(tuple(b - a for a, b in zip(before, self.counts())), added)

    def check_answer(self, action: str, last: int) -> None:
        """The exact answer is on the screen, and only what is not saved can be repeated."""
        self.assertFalse(self.app.locked)
        text = self.feedback()
        self.assertNotIn("НЕИЗВЕСТНО", text)
        if last < 2:
            self.assertTrue(text.startswith("ОШИБКА: не сохранено"), text)
        elif last == self.COMMITS[action]:
            self.assertTrue(text.startswith("СОХРАНЕНО: "), text)
            self.assertNotRegex(text, "(?i)не сохран")
        else:
            self.assertRegex(text, r"^СОХРАНЕНО: запуск задачи #\d+\. Итог не сохранён\.")
            self.assertEqual(self.enabled(), {Status.INTERRUPTED})

    def test_uncertain_commit_is_answered_at_once(self):
        def body(action, last, faults, button, handler) -> None:
            before, fields = self.counts(), self.fields()
            outcome = {"side_effect": RuntimeError("сбой")} if action == "failed run" else {"return_value": SIMULATED}
            with mock.patch.object(ClaudeSimulator, "run", **outcome) as simulator:
                self.press(button, faults)
            self.check_answer(action, last)
            self.assertIn("disk I/O error", self.feedback())
            self.check_added(before, self.added(action, last))
            self.assertEqual(simulator.call_count, int("run" in action and max(faults) == 3))
            self.assertEqual(self.fields(), fields if last < 2 else ("", "", ""))
            handler()  # the same once more
            self.app.root.update()
            self.check_added(before, self.added(action, self.COMMITS[action]) if last < 2 else self.added(action, last))

        self.each(body)

    def test_nothing_is_possible_while_the_answer_is_missing(self):
        def body(action, last, faults, button, handler) -> None:
            before, settle = self.counts(), self.app.store.settle
            with mock.patch.object(self.app.store, "settle", side_effect=sqlite3.OperationalError("still broken")):
                self.press(button, faults)
                for _ in range(2):
                    self.assertTrue(self.app.locked)
                    self.check_added(before, self.added(action, last))
                    text = self.feedback()
                    self.assertIn("Не повторяйте это действие, в том числе в другом окне", text)
                    self.assertTrue(self.app.report.saved)  # so that a notice can be written
                    self.assertNotIn("ОШИБКА", text)
                    if max(faults) > 1:
                        self.assertRegex(text, r"НЕИЗВЕСТНО, сохранено ли: .*\. Не повторяйте это действие")
                        self.assertNotIn("не сохранено", text)
                    else:  # C2R1-01: the change was not sent, but nobody knows whether the intent is there
                        self.assertRegex(text, r"^НЕИЗВЕСТНО, записано ли намерение: .*Само изменение не начиналось")
                    if max(faults) == 3:
                        self.assertRegex(text, r"^СОХРАНЕНО: запуск задачи #\d+\. НЕИЗВЕСТНО, сохранено ли: итог")
                    self.try_everything(button, handler)
                    self.check_added(before, self.added(action, last))
                    self.click(self.app.refresh_button)
            self.assertEqual(self.app.store.settle, settle)
            self.click(self.app.refresh_button)
            self.check_answer(action, last)
            self.check_added(before, self.added(action, last))

        self.each(body)

    def test_rolled_back_change_with_an_open_intent_is_not_called_finished(self):
        """The change is known to be undone, but the intent is still open."""
        button, _, _ = self.prepare("task")
        self.fill("task")
        before = self.counts()
        with mock.patch.object(self.app.store, "_add_event", side_effect=sqlite3.OperationalError("disk I/O error")), \
                mock.patch.object(self.app.store, "settle", side_effect=sqlite3.OperationalError("still broken")):
            self.click(button)
            self.assertTrue(self.app.locked)
            self.assertRegex(self.feedback(), "^НЕ ЗАВЕРШЕНО: создание задачи.*Изменение не сохранено, но операция ещё "
                                              "открыта. Не повторяйте")
            self.try_everything(button, lambda: None)
        self.click(self.app.refresh_button)
        self.assertTrue(self.feedback().startswith("ОШИБКА: не сохранено"), self.feedback())
        self.check_added(before, (0, 0, 0))
        self.assertEqual(self.fields()[1], "Новая")

    def test_unknown_first_commit_without_any_channel_and_after_a_restart(self):
        """C2R1-01: both ends of the first COMMIT, a fence that fails again and again, and no Tk channel at all."""
        for fault in ("saved", "lost"):
            with self.subTest(fault):
                button, handler, _ = self.prepare("task")
                self.fill("task")
                before = self.counts()
                self.dialog.side_effect = self.inject
                with self.broken([(self.app.feedback, "insert"), (self.app.root, "title")]):
                    self.press(button, {1: fault, 2: "lost", 3: "lost", 4: "lost", 5: "lost"})
                    self.assertTrue(self.app.locked)
                self.dialog.side_effect = None
                (notice,) = self.notices()
                text = notice.read_text(encoding="utf-8")
                self.assertRegex(text, r"(?m)^НЕИЗВЕСТНО, записано ли намерение \(само изменение не начиналось\): создание "
                                       "задачи «Новая»")
                self.assertIn("Не повторяйте", text)
                notice.unlink()
                handler()
                self.check_added(before, (0, 0, 0))
                self.start()  # the answer is in the database
                self.check_added(before, (0, 0, 0))
                self.assertEqual("НЕ ЗАВЕРШЕНО: создание задачи «Новая»" in self.feedback(), fault == "saved")
                self.assertEqual(self.app.task_button.instate(["disabled"]), fault == "saved")
                if fault == "saved":
                    self.click(self.app.settle_button)
                    self.assertIn("ОШИБКА: не сохранено", self.feedback())
                self.assertFalse(self.app.locked)
                self.fill("task")
                self.click(self.app.task_button)
                self.check_added(before, (0, 1, 1))

    def leave_results(self, count: int = 5, intent: bool = True) -> list[str]:
        """Finished projects that nobody has been told about, and one open task."""
        self.app.close()
        self.app = None
        store = Store(self.path)
        store.create_project("Известный")
        store.acknowledge(list(store.recent))
        names = [f"Проект №{number}" for number in range(count)]
        for each in names:
            store.create_project(each)
        if intent:
            store._intend(Kind.TASK, "Открытая", lambda: None, 1)
        store.close()
        return names

    def flags(self) -> list[tuple[str, int]]:
        with contextlib.closing(sqlite3.connect(self.path)) as db:
            return db.execute("SELECT state, acknowledged FROM operations WHERE id > 1 ORDER BY id").fetchall()

    def check_results(self, names: list[str]) -> None:
        text = self.feedback()
        for each in names:
            self.assertRegex(text, f"(?m)^СОХРАНЕНО: проект #\\d+ создан: {each}$")
        self.assertRegex(text, r"^Сообщений: 6\..*\nНЕ ЗАВЕРШЕНО: создание задачи «Открытая»")  # the open one is first

    def test_every_result_is_shown_before_it_is_acknowledged(self):
        """C2R1-03."""
        names = self.leave_results()
        self.start()
        self.check_results(names)
        self.assertEqual(self.flags(), [("applied", 1)] * 5 + [("intent", 0)])
        self.app.projects.selection_set(self.app.projects.get_children()[0])
        self.app.root.update()  # Tk asks for a refresh by itself, and the text must stay readable
        self.check_results(names)
        top, bottom = self.app.feedback.yview() or (0, 0)
        if (top, bottom) != (0, 0):
            self.assertLess(bottom, 1)  # it scrolls
            self.app.feedback.see("end")
            self.app.root.update()
            self.assertEqual(self.app.feedback.yview()[1], 1)
        self.click(self.app.refresh_button)
        self.assertNotIn("Проект №", self.feedback())
        self.assertIn("НЕ ЗАВЕРШЕНО", self.feedback())
        self.start()
        self.assertNotIn("Проект №", self.feedback())
        self.assertIn("НЕ ЗАВЕРШЕНО", self.feedback())
        self.click(self.app.settle_button)
        self.assertEqual(self.flags(), [("applied", 1)] * 5 + [("abandoned", 1)])

    def test_nothing_is_acknowledged_while_the_window_is_hidden(self):
        names = self.leave_results()
        root = tk.Tk()
        root.withdraw()
        self.app = gui.App(root, Service(Store(self.path)), self.path)
        root.update()
        self.check_results(names)
        self.assertEqual(self.flags(), [("applied", 0)] * 5 + [("intent", 0)])
        root.deiconify()
        root.update()
        self.check_results(names)
        self.assertEqual(self.flags(), [("applied", 1)] * 5 + [("intent", 0)])

    def test_failure_during_the_start_loses_no_result(self):
        names = self.leave_results()
        for step in ("first", "second"):
            for part in ("draw", "say", "enable"):
                with self.subTest(step, part=part):
                    calls, real = [], getattr(gui.App, part)

                    def failing(app, *args):
                        calls.append(1)
                        if len(calls) >= (1 if step == "first" else 2):
                            raise tk.TclError("no window")
                        return real(app, *args)

                    with mock.patch.object(gui.App, part, failing):
                        self.start(mapped=True)
                        self.assertTrue(self.app.locked)
                    self.assertEqual(self.flags(), [("applied", 0)] * 5 + [("intent", 0)])
        self.start()
        self.check_results(names)
        self.assertEqual(self.flags(), [("applied", 1)] * 5 + [("intent", 0)])

    def test_only_the_text_on_the_screen_counts(self):
        """If the field does not hold the message, nothing in it has been shown."""
        self.leave_results(intent=False)
        put = gui.App.put

        def cut(widget, text):
            put(widget, text[:40])

        with mock.patch.object(gui.App, "put", staticmethod(cut)):
            self.start()
            self.assertFalse(self.app.locked)
        self.assertEqual(self.flags(), [("applied", 0)] * 5)
        self.start()
        self.assertEqual(self.flags(), [("applied", 1)] * 5)

    def test_text_changed_while_the_answer_is_missing_is_kept(self):
        button, _, _ = self.prepare("task")
        self.fill("task")
        with mock.patch.object(self.app.store, "settle", side_effect=sqlite3.OperationalError("still broken")):
            self.press(button, {2: "saved"})
        self.app.task_title.set("Следующая")
        self.click(self.app.refresh_button)
        self.assertEqual(self.fields(), ("", "Следующая", ""))

    def test_unknown_outcome_reaches_a_notice_and_no_existing_file(self):
        """The names that T3 used, as a text and as another ATM database."""
        button, _, _ = self.prepare("task")
        self.fill("task")
        old = self.path.with_name("atm.db-saved.txt")
        other = self.path.with_name("other.db")
        create_database(other)
        store = Store(other)
        store.create_project("Чужой")
        store.close()
        for data in (b"theirs\r\n", other.read_bytes()):
            with self.subTest(size=len(data)):
                old.write_bytes(data)
                self.dialog.side_effect = self.inject
                with self.broken([(self.app.feedback, "insert"), (self.app.root, "title")]), mock.patch.object(
                        self.app.store, "settle", side_effect=sqlite3.OperationalError("still broken")):
                    self.press(button, {2: "saved"})
                    self.click(self.app.refresh_button)
                    self.assertTrue(self.app.locked)
                (notice,) = self.notices()
                self.assertIn("НЕИЗВЕСТНО, сохранено ли: создание задачи «Новая»", notice.read_text(encoding="utf-8"))
                self.assertEqual(old.read_bytes(), data)
                notice.unlink()
                self.dialog.side_effect = None
                self.click(self.app.refresh_button)
                self.assertFalse(self.app.locked)
                self.fill("task")
        store = Store(old)
        self.assertEqual(len(store.projects()), 1)
        store.close()

    def test_open_operation_of_another_run_blocks_until_it_is_settled(self):
        for action in ("project", "task", "outcome"):
            with self.subTest(action):
                self.prepare("run")
                before = self.counts()
                store = self.app.store
                if action == "outcome":
                    store.change(self.app.task.id, Status.RUNNING, "test")
                else:
                    store._intend(Kind(action), "Прошлая", lambda: None, 1 if action == "task" else None)
                self.start()
                self.assertFalse(self.app.locked)  # the data can be read
                self.app.projects.selection_set(self.app.projects.get_children()[0])
                self.app.root.update()
                self.assertTrue(self.app.tasks.get_children())
                self.app.tasks.selection_set(self.app.tasks.get_children()[0])
                self.app.root.update()
                self.assertIn("Задача", self.card()[1])
                self.assertRegex(self.feedback(), "НЕ ЗАВЕРШЕНО: .*Не повторяйте это действие")
                self.assertEqual("СОХРАНЕНО: запуск задачи" in self.feedback(), action == "outcome")
                self.assertEqual(self.enabled(), set())
                self.assertTrue(self.app.project_button.instate(["disabled"]))
                self.assertFalse(self.app.settle_button.instate(["disabled"]))
                stored = self.stored()
                for button in (self.app.project_button, self.app.task_button, *self.app.buttons.values()):
                    self.fill("project"), self.fill("task")
                    self.try_everything(button, lambda: None)
                self.click(self.app.refresh_button)
                self.assertIn("НЕ ЗАВЕРШЕНО", self.feedback())
                self.assertEqual(self.stored(), stored)
                with mock.patch.object(self.app.store, "settle", side_effect=sqlite3.OperationalError("busy")):
                    self.click(self.app.settle_button)
                self.assertTrue(self.app.locked)
                self.assertIn("НЕ ЗАВЕРШЕНО", self.feedback())
                self.assertIn("Не повторяйте", self.feedback())
                self.click(self.app.refresh_button)
                self.assertFalse(self.app.locked)
                self.assertTrue(self.app.settle_button.instate(["disabled"]))
                self.assertIn("не сохран", self.feedback())
                self.assertEqual(self.counts(), tuple(a + b for a, b in zip(before, (0, 0, action == "outcome"))))
                self.click(self.app.project_button)
                self.assertTrue(self.feedback().startswith("СОХРАНЕНО: проект"), self.feedback())

    def test_other_window_finishes_before_it_is_settled(self):
        self.prepare("task")
        other = Store(self.path)
        self.addCleanup(other.close)
        apply = other._apply

        def paused(*args):
            self.click(self.app.refresh_button)
            self.assertIn("НЕ ЗАВЕРШЕНО: создание задачи «Чужая»", self.feedback())
            return apply(*args)

        with mock.patch.object(other, "_apply", paused):
            other.create_task(1, "Чужая", "")
        self.click(self.app.settle_button)
        self.assertRegex(self.feedback(), r"^СОХРАНЕНО: задача #\d+ создана")
        self.assertIn("Чужая", self.card()[1])
        self.assertFalse(self.app.locked)

    def test_saved_result_of_the_last_run_is_told_once(self):
        self.prepare("run")
        Service(self.app.store).simulate(self.app.task.id)
        self.start()
        self.assertRegex(self.feedback(), r"^СОХРАНЕНО: задача #\d+: завершена")
        self.assertFalse(self.app.locked)
        self.start()
        self.assertEqual(self.feedback(), "Выберите проект и задачу.")

    def test_result_that_could_not_be_acknowledged_is_told_again(self):
        button, _, _ = self.prepare("task")
        self.fill("task")
        real = self.app.store.acknowledge

        def lost(tokens) -> None:
            self.app.store._db = Faulty(db, {1: "lost"})
            try:
                real(tokens)
            finally:
                self.app.store._db = db

        db = self.app.store._db
        with mock.patch.object(self.app.store, "acknowledge", side_effect=lost):
            self.click(button)
        self.assertFalse(self.app.locked)
        after = self.stored()
        self.start()
        self.assertRegex(self.feedback(), r"^СОХРАНЕНО: задача #\d+ создана")
        self.assertEqual(self.stored(), after)
        self.assertEqual(self.app.store.snapshot().operations, [])

    def test_result_is_not_acknowledged_before_it_has_been_shown(self):
        button, _, _ = self.prepare("task")
        self.fill("task")
        with self.broken([(self.app.history, "insert")]):
            self.click(button)
            self.assertEqual([each.state for each in self.app.store.snapshot().operations], [State.APPLIED])
        self.start()
        self.assertRegex(self.feedback(), r"^СОХРАНЕНО: задача #\d+ создана")

    def test_equal_task_of_another_window_is_shown_before_it_can_be_doubled(self):
        button, _, _ = self.prepare("task")
        self.fill("task")
        other = Store(self.path)
        self.addCleanup(other.close)
        other.create_task(self.app.wanted[0], "Новая", "Описание")
        other.acknowledge(list(other.recent))
        before = self.counts()
        self.click(button)
        self.assertIn("ОШИБКА: не сохранено: такая же задача", self.feedback())
        self.check_added(before, (0, 0, 0))
        self.assertEqual(len(self.app.tasks.get_children()), 1)
        self.assertEqual(self.fields(), ("", "Новая", "Описание"))
        self.click(button)
        self.check_added(before, (0, 1, 1))


class DamageTest(WindowCase):
    """T3-01 and text fields, through the window."""

    def test_damage_in_another_task_stops_the_buttons_until_it_is_repaired(self):
        self.new_project()
        self.new_task("Первая")
        self.app.store.create_task(1, "Вторая", "")
        self.outside("UPDATE tasks SET status = 'bogus' WHERE id = 2")
        before = self.stored()
        for button in (self.app.buttons[Status.ASSIGNED], self.app.refresh_button):
            self.click(button)
            self.assertIn("задача #2: в поле status неизвестное состояние", self.feedback())
            self.assert_empty_and_locked()
        self.app.create_project(), self.app.create_task(), self.app.act(self.app.service.assign)
        self.assertEqual(self.stored(), before)
        self.outside("UPDATE tasks SET status = 'created' WHERE id = 2")
        self.click(self.app.refresh_button)
        self.assertEqual(len(self.app.tasks.get_children()), 2)
        self.click(self.app.buttons[Status.ASSIGNED])
        self.assertIn("назначена", self.feedback())

    def test_bytes_in_the_description_are_reported_with_the_task(self):
        self.new_project()
        self.new_task()
        self.outside("UPDATE tasks SET description = x'41'")
        self.click(self.app.refresh_button)
        self.assertIn("задача #1: в поле description не текст", self.feedback())
        self.assert_empty_and_locked()


class MainTest(unittest.TestCase):
    def run_main(self, path: Path, answer: bool = False) -> tuple[mock.Mock, mock.Mock, mock.Mock, int]:
        """Start the application on this path. Returns the question, the message, the error and the opened windows."""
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
                mock.patch.object(storage, "SIDECAR_WAIT", 0), \
                mock.patch.object(gui.messagebox, "askyesno", return_value=answer) as asked, \
                mock.patch.object(gui.messagebox, "showinfo") as told, \
                mock.patch.object(gui.messagebox, "showwarning", told), \
                mock.patch.object(gui.messagebox, "showerror") as failed, contextlib.suppress(SystemExit):
            gui.main()
        self.assertIn(opened, ([], ["normal"]))
        return asked, told, failed, len(opened)

    def test_first_run_creates_the_database_and_the_second_opens_it(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder).resolve() / "atm.db"
            asked, told, failed, windows = self.run_main(path)
            self.assertEqual((asked.call_count, told.call_count, failed.call_count, windows), (0, 1, 0, 0))
            self.assertIn(str(path), told.call_args.args[1])
            self.assertIn("Запустите ATM ещё раз", told.call_args.args[1])
            asked, told, failed, windows = self.run_main(path)
            self.assertEqual((asked.call_count, told.call_count, failed.call_count, windows), (0, 0, 0, 1))

    def test_file_that_appears_during_creation_is_named(self):
        with tempfile.TemporaryDirectory() as folder:
            path, link = Path(folder).resolve() / "atm.db", storage.os.link

            def linked(source, target):
                link(source, target)
                path.with_name("atm.db-journal").write_bytes(b"theirs")

            with mock.patch.object(storage.os, "link", linked):
                told = self.run_main(path)[1]
            self.assertIn("рядом появился файл: atm.db-journal", told.call_args.args[1])
            self.assertEqual(path.with_name("atm.db-journal").read_bytes(), b"theirs")

    def test_empty_file_is_refused_without_a_question(self):
        for suffix in ("", *SIDECARS):
            with self.subTest(suffix), tempfile.TemporaryDirectory() as folder:
                path = Path(folder).resolve() / "atm.db"
                path.touch()
                if suffix:
                    path.with_name(path.name + suffix).write_bytes(b"leftover")
                before = {each.name: each.read_bytes() for each in Path(folder).iterdir()}
                asked, told, failed, windows = self.run_main(path, True)
                self.assertEqual((asked.call_count, told.call_count, failed.call_count, windows), (0, 0, 1, 0))
                self.assertIn("могли быть потеряны", failed.call_args.args[1])
                self.assertEqual({each.name: each.read_bytes() for each in Path(folder).iterdir()}, before)

    def test_recovery_needs_consent_and_leaves_the_old_files(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder).resolve() / "atm.db"
            create_database(path)
            store = Store(path)
            store.create_project("Демо")
            store.close()
            path.with_name("atm.db-journal").touch()
            before = {each.name: each.read_bytes() for each in Path(folder).iterdir()}
            asked, told, failed, windows = self.run_main(path, False)
            self.assertEqual((asked.call_count, told.call_count, failed.call_count, windows), (1, 0, 0, 0))
            self.assertEqual(asked.call_args.kwargs["default"], "no")
            self.assertIn("atm.db-journal", asked.call_args.args[1])
            self.assertEqual({each.name: each.read_bytes() for each in Path(folder).iterdir()}, before)
            asked, told, failed, windows = self.run_main(path, True)
            self.assertEqual((asked.call_count, told.call_count, failed.call_count, windows), (1, 1, 0, 0))
            after = {each.name: each.read_bytes() for each in Path(folder).iterdir()}
            self.assertEqual({name: after.pop(name) for name in before}, before)
            (name,) = after
            self.assertIn(name, told.call_args.args[1])
            self.assertIn("Проектов: 1, задач: 0, событий: 0", told.call_args.args[1])
            self.assertEqual(self.run_main(Path(folder) / name)[3], 1)

    def test_migration_needs_consent(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder).resolve() / "atm.db"
            db = sqlite3.connect(path)
            for sql in (f"PRAGMA application_id = {storage.APPLICATION_ID}", "PRAGMA user_version = 1", *SCHEMA_V1,
                        "INSERT INTO projects VALUES(1, 'Старый', '2026-01-01T00:00:00.000000+00:00')"):
                db.execute(sql)
            db.commit()
            db.close()
            image = path.read_bytes()
            asked, told, failed, windows = self.run_main(path, False)
            self.assertEqual((asked.call_count, told.call_count, failed.call_count, windows), (1, 0, 0, 0))
            self.assertEqual(asked.call_args.kwargs["default"], "no")
            self.assertIn("Закройте другие окна", asked.call_args.args[1])
            self.assertEqual({each.name: each.read_bytes() for each in path.parent.iterdir()}, {"atm.db": image})
            with mock.patch.object(storage, "create_new", side_effect=OSError("no space")):
                asked, told, failed, windows = self.run_main(path, True)
            self.assertEqual((asked.call_count, told.call_count, failed.call_count, windows), (1, 0, 1, 0))
            self.assertEqual({each.name: each.read_bytes() for each in path.parent.iterdir()}, {"atm.db": image})
            unknown = storage.UnknownMigration(path.with_name("copy.db"), "disk I/O error")
            with mock.patch.object(gui, "migrate_database", side_effect=unknown):
                asked, told, failed, windows = self.run_main(path, True)
            self.assertEqual((asked.call_count, told.call_count, failed.call_count, windows), (1, 1, 0, 0))
            text = told.call_args.args[1]
            for part in ("НЕИЗВЕСТНО, обновлена ли база", "Не восстанавливайте копию, не заменяйте базу и не повторяйте",
                         str(path.with_name("copy.db"))):
                self.assertIn(part, text)
            asked, told, failed, windows = self.run_main(path, True)
            self.assertEqual((asked.call_count, told.call_count, failed.call_count, windows), (1, 1, 0, 1))
            (backup,) = path.parent.glob("*backup*")
            self.assertIn(str(backup), told.call_args.args[1])
            self.assertEqual(backup.read_bytes(), image)
            self.assertEqual(self.run_main(path)[0].call_count, 0)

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

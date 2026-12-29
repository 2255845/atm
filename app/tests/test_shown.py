"""R1-02 to R1-06 in the real window: what is on the screen when it unlocks, and what a start asks and tells.

The buttons and events are real Tk ones, driven by the program. Nobody looks at the window here.
"""
import contextlib
import io
import sqlite3
import unittest
from pathlib import Path
from unittest import mock

try:
    import tkinter as tk
except ImportError:
    raise unittest.SkipTest("tkinter is not installed")

from atm_app import gui
from atm_app import store as storage
from atm_app.model import SIMULATED
from atm_app.presenter import DisplayError, Presenter
from atm_app.service import Service
from atm_app.simulator import ClaudeSimulator
from atm_app.store import NOTICE, Copy, Migration, Outcome, Publication, Store, create_database

from . import test_gui, test_preservation  # whole modules: their tests must not run here again
from .test_contract import Step
from .test_migration import content, old_image

UNSEEN, SEEN = [("applied", 0)] * 5, [("applied", 1)] * 5


class ShownTest(test_gui.ActionCase):
    leave_results, flags = test_gui.UncertainTest.leave_results, test_gui.UncertainTest.flags

    def renew(self) -> None:
        """A new database with five results that nobody has seen. No window is open."""
        self.app.close()
        self.app = None
        self.path.unlink()
        create_database(self.path)
        self.start()
        self.leave_results(intent=False)

    def buttons(self) -> list[bool]:
        """Whether each button that can write is enabled."""
        app = self.app
        return [not each.instate(["disabled"]) for each in (app.project_button, app.task_button, app.settle_button,
                                                            *app.buttons.values())]

    def whole(self) -> tuple:
        return *self.stored(), self.rows("SELECT * FROM operations"), self.path.read_bytes()

    def assert_locked(self) -> None:
        """Locked in fact and by its look, and nothing that is called or clicked changes a byte."""
        self.assertTrue(self.app.locked)
        self.assert_empty_and_locked()
        self.assertEqual(self.buttons(), [False] * len(self.buttons()))
        before = self.whole()
        self.fill("project")
        self.try_everything(self.app.project_button, self.app.create_project)
        self.app.settle()
        self.app.root.update()
        self.assertEqual(self.whole(), before)
        self.assertTrue(self.app.locked)

    def assert_complete(self) -> None:
        """Unlocked, and the field holds the whole report."""
        self.assertFalse(self.app.locked)
        self.assertEqual(self.feedback(), self.app.report.text)
        self.assertTrue(self.buttons()[0])

    def hide(self) -> None:
        self.app.root.withdraw()
        self.app.root.update()

    def appear(self) -> None:
        self.app.root.deiconify()
        self.app.root.update()

    def disturbances(self) -> dict:
        """What may happen between the first reading back and the end of the refresh. Each gets the window and a stack."""
        def change(app, stack):
            app.put(app.feedback, "partial")

        def cut(app, stack):
            app.put(app.feedback, app.feedback.get("1.0", "end-1c")[:-1])

        def restore(app, stack):
            text = app.feedback.get("1.0", "end-1c")
            app.put(app.feedback, "partial")
            app.put(app.feedback, text)

        def blink(app, stack):
            app.root.withdraw(), app.root.update(), app.root.deiconify(), app.root.update()

        def hidden(app, stack):
            app.root.withdraw(), app.root.update()
            stack.callback(self.appear)

        def patch(name, **how):
            return lambda app, stack: stack.enter_context(mock.patch.object(gui.Screen, name, **how))

        def replaced(app, stack):
            other = tk.Text(app.root)
            stack.enter_context(mock.patch.object(app.presenter, "_surface", gui.Screen(app.root, other)))
            app.put(other, app.feedback.get("1.0", "end-1c"))

        def tk_error(app, stack):
            app.failed = True  # what report_callback_exception leaves behind

        return {"partial": change, "one letter missing": cut, "changed and restored": restore, "hidden and shown": blink,
                "hidden": hidden, "reading back fails": patch("read", side_effect=tk.TclError("no field")),
                "reading back is empty": patch("read", return_value=""), "not visible": patch("visible", return_value=False),
                "visibility fails": patch("visible", side_effect=tk.TclError("no window")),
                "counting fails": patch("changes", side_effect=tk.TclError("no field")), "surface replaced": replaced,
                "error in a callback": tk_error}

    @contextlib.contextmanager
    def disturbed(self, disturb):
        """The review's probe: App.enable does its work, and then something happens to the report."""
        enable = gui.App.enable
        with contextlib.ExitStack() as stack:
            def then(app, *args):
                enable(app, *args)
                disturb(app, stack)

            with mock.patch.object(gui.App, "enable", then):
                yield

    @contextlib.contextmanager
    def disturbed_showing(self, disturb):
        """The same right after every reading back. A start shows its report once more without App.enable."""
        conclude = gui.App.conclude
        with contextlib.ExitStack() as stack:
            def then(app, receipt):
                disturb(app, stack)
                conclude(app, receipt)

            with mock.patch.object(gui.App, "conclude", then):
                yield

    def test_report_that_is_lost_before_the_end_of_the_start(self):
        """Five results wait to be seen. None of them counts as seen, and the window stays locked."""
        for name, disturb in self.disturbances().items():
            if name in ("hidden", "not visible"):  # it only waits then: see test_nothing_is_acknowledged_while_the_window_is_hidden
                continue
            with self.subTest(name):
                self.renew()
                with self.disturbed_showing(disturb):
                    self.start(mapped=True)
                    self.assertEqual(self.flags()[-5:], UNSEEN)
                    self.assert_locked()
                    self.assertEqual(self.flags()[-5:], UNSEEN)
                self.click(self.app.refresh_button)
                self.assert_complete()
                self.assertEqual(self.flags()[-5:], SEEN)
                self.assertEqual(self.feedback().count("СОХРАНЕНО: проект"), 5)

    def test_report_that_is_lost_after_each_action(self):
        for action in self.ACTIONS:
            for name, disturb in self.disturbances().items():
                with self.subTest(action, name=name):
                    button, handler, added = self.prepare(action)
                    self.fill(action)
                    before = self.counts()
                    result = {"side_effect": RuntimeError("сбой")} if action == "failed run" else {"return_value": SIMULATED}
                    with self.disturbed(disturb), mock.patch.object(ClaudeSimulator, "run", **result):
                        self.click(button)
                        self.assertEqual(tuple(b - a for a, b in zip(before, self.counts())), added)
                        last = self.rows("SELECT state, acknowledged FROM operations ORDER BY id DESC LIMIT 1")
                        self.assertEqual(last, [("applied", 0)])
                        self.assert_told_as_saved()
                        self.assert_locked()
                    self.click(self.app.refresh_button)
                    self.assert_complete()
                    self.assertTrue(self.feedback().startswith("СОХРАНЕНО: "), self.feedback())
                    self.assertEqual(self.rows("SELECT count(*) FROM operations WHERE acknowledged = 0 AND id > "
                                               "(SELECT max(id) - 1 FROM operations)"), [(0,)])
                    self.assertEqual(tuple(b - a for a, b in zip(before, self.counts())), added)

    def test_report_without_results_is_checked_as_well(self):
        """There is nothing to mark as seen, but the window must not unlock over half a message either."""
        self.new_project()
        for name, disturb in self.disturbances().items():
            with self.subTest(name):
                with self.disturbed(disturb):
                    self.click(self.app.refresh_button)
                    self.assert_locked()
                self.click(self.app.refresh_button)
                self.assert_complete()

    def test_interruption_leaves_the_window_locked(self):
        for place, name in ((gui.App, "draw"), (gui.App, "enable"), (gui.Screen, "show"), (gui.Screen, "read"),
                            (gui.Screen, "visible"), (gui.Screen, "changes"), (Store, "_mark_seen")):
            with self.subTest(name):
                button, _, _ = self.prepare("project")
                self.fill("project")
                with mock.patch.object(place, name, side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
                    self.app.create_project()
                self.assertTrue(self.app.locked)
                if place is not gui.App:
                    self.assertIsNone(self.app.presenter._last)
                before = self.whole()
                self.app.create_project(), self.app.create_task()
                self.assertEqual(self.whole(), before)
                self.click(self.app.refresh_button)
                self.assert_complete()
                self.assertEqual(self.rows("SELECT count(*) FROM operations WHERE acknowledged = 0 AND id = "
                                           "(SELECT max(id) FROM operations)"), [(0,)])

    def test_marking_that_cannot_be_undone_locks_at_once(self):
        """B4: the change of the flags is still open, so this window cannot write any more. It must not look usable."""
        self.leave_results(intent=False)
        mark = Store._mark_seen

        def stuck(store, results):
            store._db = Step(store._db, 2, "after", True)
            mark(store, results)

        with mock.patch.object(Store, "_mark_seen", stuck):
            self.start()
        self.assertTrue(self.app.store.stuck)
        self.assertEqual(self.flags(), UNSEEN)
        self.assert_locked()
        self.click(self.app.refresh_button)  # does not help: nobody knows what this connection would write
        self.assert_locked()
        self.assertEqual(self.flags(), UNSEEN)
        self.start()
        self.assert_complete()
        self.assertEqual(self.flags(), SEEN)

    def receipts(self):
        """Every receipt that the window gets."""
        found, show = [], Presenter.show

        def remember(presenter, report):
            found.append(show(presenter, report))
            return found[-1]

        return found, mock.patch.object(Presenter, "show", remember)

    def test_real_window_is_hidden_and_shown_again(self):
        """B6: marking fails, so the receipt is not used up. After the window has been away it is worth nothing."""
        ways = {"withdrawn": self.hide, "minimized": lambda: (self.app.root.iconify(), self.app.root.update())}
        for name, away in ways.items():
            with self.subTest(name):
                self.renew()
                found, remembering = self.receipts()
                with remembering:
                    with mock.patch.object(Store, "_mark_seen", side_effect=sqlite3.OperationalError("database is locked")):
                        self.start()
                    self.assert_complete()
                    self.assertEqual(self.flags()[-5:], UNSEEN)
                    old = found[-1]
                    away()
                    self.assertFalse(self.app.root.winfo_viewable())
                    self.assertRaises(DisplayError, self.app.presenter.acknowledge, old)
                    self.assertEqual(self.flags()[-5:], UNSEEN)
                    self.appear()
                    self.assertTrue(self.app.root.winfo_viewable())
                    self.assertRaises(DisplayError, self.app.presenter.acknowledge, old)
                    self.assertIsNot(found[-1], old)
                    self.assertGreater(found[-1].showing, old.showing)
                self.assert_complete()
                self.assertEqual(self.flags()[-5:], SEEN)  # by the new showing

    def only_shown(self):
        """The five results are on the screen and read back, but not marked yet: a receipt that is still good."""
        self.renew()
        found, remembering = self.receipts()
        with remembering, mock.patch.object(gui.App, "conclude"):
            self.start()
        self.assertEqual((self.feedback(), self.flags()), (found[-1].report.text, UNSEEN))
        self.app.presenter.check(found[-1])
        return found[-1]

    def test_only_an_undisturbed_receipt_is_good(self):
        """The text is the same and the window is there when the receipt is tried. Only in between something was not."""
        def write(field, *steps):
            field.configure(state="normal")
            for step in steps:
                step(field)
            field.configure(state="disabled")

        def typed():
            write(self.app.feedback, lambda field: field.insert("1.0", "x"), lambda field: field.delete("1.0"))

        def replaced():
            text = self.feedback()
            self.app.put(self.app.feedback, "другое"), self.app.put(self.app.feedback, text)

        def blink():
            with mock.patch.object(gui.App, "confirm"):  # nobody shows it again
                self.hide(), self.appear()

        def minimize():
            with mock.patch.object(gui.App, "confirm"):
                self.app.root.iconify(), self.app.root.update(), self.appear()

        old = self.only_shown()
        self.app.presenter.acknowledge(old)  # the control
        self.assertEqual(self.flags(), SEEN)
        for disturb in (typed, replaced, blink, minimize):
            with self.subTest(disturb.__name__):
                old = self.only_shown()
                rows = self.whole()
                disturb()
                self.assertEqual(self.feedback(), old.report.text)
                self.assertTrue(self.app.root.winfo_viewable())
                for _ in range(2):
                    self.assertRaises(DisplayError, self.app.presenter.acknowledge, old)
                self.assertEqual(self.whole(), rows)
                self.click(self.app.refresh_button)
                self.assert_complete()
                self.assertEqual(self.flags(), SEEN)

    def test_window_that_is_shown_again_keeps_its_state(self):
        """The control: hiding a usable window costs nothing. The same text is read back, and it can be used again."""
        self.new_project()
        text = self.feedback()
        for _ in range(2):
            self.hide(), self.appear()
            self.assert_complete()
            self.assertEqual(self.feedback(), text)
        self.new_task()
        self.assert_complete()
        self.assertEqual(self.counts(), (1, 1, 1))

    def test_locked_window_is_not_unlocked_by_being_shown_again(self):
        self.leave_results(intent=False)
        with mock.patch.object(gui.Screen, "read", return_value=""):
            self.start()
            self.assertTrue(self.app.locked)
        self.hide(), self.appear()
        self.assert_locked()
        self.assertEqual(self.flags(), UNSEEN)


class StartTest(test_preservation.MigrationCase):
    """The program from its first line, with real databases. Only the dialogs are answered by the test."""

    unreleased, valid = test_preservation.NoBaselineTest.unreleased, test_preservation.NoBaselineTest.valid
    malformed, interrupted = test_preservation.NoBaselineTest.malformed, test_preservation.NoBaselineTest.interrupted
    wal_mode, neighbours = test_preservation.NoBaselineTest.wal_mode, test_preservation.NoBaselineTest.neighbours
    clear, MAKE = test_preservation.NoBaselineTest.clear, test_preservation.NoBaselineTest.MAKE

    def run_main(self, answer: bool = True, told=None, failed=None) -> tuple[mock.Mock, ...]:
        """The question, the message, the error, and what went to stderr."""
        try:
            tk.Tk().destroy()
        except tk.TclError as error:
            self.skipTest(f"no display: {error}")
        with mock.patch("sys.argv", ["atm_app", str(self.path)]), \
                mock.patch.object(gui.messagebox, "askyesno", return_value=answer) as asked, \
                mock.patch.object(gui.messagebox, "showinfo", side_effect=told) as info, \
                mock.patch.object(gui.messagebox, "showwarning", info), \
                mock.patch.object(gui.messagebox, "showerror", side_effect=failed) as error, \
                mock.patch.object(tk.Tk, "mainloop", lambda root, *args: root.destroy()), \
                contextlib.redirect_stderr(io.StringIO()) as stderr, contextlib.suppress(SystemExit):
            gui.main()
        return asked, info, error, stderr.getvalue()

    def test_no_question_without_a_good_baseline(self):
        kinds = {"unreleased": self.unreleased, "wrong number": self.malformed("UPDATE baseline SET events = 11"),
                 "no row": self.malformed("DELETE FROM baseline")}
        for kind, make in kinds.items():
            for name in self.neighbours():
                with self.subTest(kind, neighbour=name):
                    self.clear()
                    make()
                    self.neighbours()[name]()
                    before = self.everything()
                    asked, told, failed, _ = self.run_main()
                    self.assertEqual((asked.call_count, told.call_count, failed.call_count), (0, 0, 1))
                    self.assertEqual(self.everything(), before)

    def test_question_with_a_good_baseline(self):
        for name in ("empty journal", "interrupted write", "commit in wal", "wal mode"):
            with self.subTest(name):
                self.clear()
                self.valid()
                self.neighbours()[name]()
                before = self.everything()
                asked, told, failed, _ = self.run_main(False)
                self.assertEqual((asked.call_count, told.call_count, failed.call_count), (1, 0, 0))
                self.assertEqual(self.everything(), before)
                asked, told, failed, _ = self.run_main(True)
                self.assertEqual((asked.call_count, told.call_count, failed.call_count), (1, 1, 0))
                left = self.everything()
                self.assertEqual({name: left[name] for name in before}, before)
                self.assertEqual(len(left), len(before) + 1)

    def test_path_of_the_copy_survives_an_interrupted_message(self):
        """The base is updated, and then the window with the good news fails or Ctrl+C is pressed."""
        for version in (1, 2):
            for error in (KeyboardInterrupt(), tk.TclError("no window"), SystemExit(3), MemoryError()):
                for last in (None, tk.TclError("no window"), KeyboardInterrupt()):
                    with self.subTest(version, error=error, last=last):
                        self.clear()
                        image = old_image(self, version)
                        before = content(self.path)
                        asked, told, failed, stderr = self.run_main(told=error, failed=last)
                        self.assertEqual((asked.call_count, told.call_count, failed.call_count), (1, 1, 1))
                        (name,) = storage.old_copies(self.path)
                        copy = self.folder / name
                        self.assertEqual(copy.read_bytes(), image)
                        after = content(self.path)
                        self.assertEqual({table: after[table] for table in before if table != "baseline"},
                                         {table: before[table] for table in before if table != "baseline"})
                        texts = [failed.call_args.args[1], stderr]
                        notices = [each for each in self.folder.iterdir() if each.name.startswith(NOTICE)]
                        self.assertEqual(len(notices), int(last is not None))
                        for each in texts + [each.read_text("utf-8") for each in notices]:
                            self.assertIn(str(copy), each)
                            self.assertIn("База обновлена", each)
                            self.assertIn("Проверена до обновления. Сейчас: совпадает", each)

    def test_unsure_copy_is_told_as_unsure(self):
        """R1-05 as the user meets it: published, interrupted, and then not even readable."""
        publish = storage.publish

        def then(path, data):
            publish(path, data)
            raise KeyboardInterrupt

        for version in (1, 2):
            with self.subTest(version):
                self.clear()
                image = old_image(self, version)
                with mock.patch.object(storage, "publish", then), \
                        mock.patch.object(storage, "look_at_copy", return_value=Copy.UNREADABLE):
                    asked, told, failed, _ = self.run_main()
                self.assertEqual((asked.call_count, told.call_count, failed.call_count), (1, 1, 0))
                (name,) = storage.old_copies(self.path)
                text = told.call_args.args[1]
                for part in ("НЕ ОБНОВЛЕНА", str(self.folder / name), "могла быть создана", "Проверку НЕ прошла.", f"сейчас: {Copy.UNREADABLE.value}",
                             "KeyboardInterrupt"):
                    self.assertIn(part, text)
                self.assertEqual(self.everything(), {"atm.db": image, name: image})

    def test_text_says_what_is_known_about_the_copy(self):
        for outcome in Outcome:
            for copy in Copy:
                for publication in Publication:
                    done = Migration(outcome, self.folder / "copy.db", False, copy, ("сбой",), (1, 2, 3), publication)
                    text = gui.migration_text(self.path, done)
                    with self.subTest(outcome, copy=copy, publication=publication):
                        self.assertIn(str(done.backup), text)
                        self.assertIn(copy.value, text)
                        self.assertEqual("могла быть создана" in text, publication is Publication.UNCERTAIN)


if __name__ == "__main__":
    unittest.main()

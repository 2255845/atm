"""Regression tests for the findings C2R1-01, 02, 04, 07, 08 and 09 of the independent review, at the store.

C2R1-03 and the window's part of 01 and 07 are in test_gui.py, C2R1-05 is NoticeTest in test_operations.py and C2R1-06
is test_legacy.py.
"""
import ast
import contextlib
import copy
import io
import os
import sqlite3
import sys
import traceback
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path
from unittest import mock

from atm_app import store as storage
from atm_app.model import SIMULATED, Kind, Phase, State, Status
from atm_app.presenter import DisplayError, Line, Receipt, Report
from atm_app.store import (Copy, DamagedDatabase, Migration, NeedsMigration, NeedsRecovery, OpenOperation, Outcome,
                           Store, check_operations, create_database, create_new, migrate_database, recover_database, write_notice)

from .test_core import APP, FileCase
from .test_operations import TIME, Display, Faulty, MigrationTest, OperationCase, see

BROKEN = sqlite3.OperationalError("disk I/O error")


class FirstCommitTest(OperationCase):
    """C2R1-01. The first COMMIT fails, and so does the fence."""

    def broken(self, fault: str) -> str:
        self.prepare("task")
        self.real = self.store._db
        self.store._db = Faulty(self.real, {1: fault, 2: "lost", 3: "lost", 4: "lost"})
        with self.assertRaises(sqlite3.OperationalError) as caught:
            self.perform(self.store, "task")
        self.assertIn("Операция не разобрана", " ".join(caught.exception.__notes__))
        (each,) = self.store.recent.values()
        return each.token

    def check_unknown(self, token: str, fault: str) -> None:
        each = self.store.recent[token]
        self.assertEqual((each.state, each.phase, each.settled), (None, Phase.REQUESTED, False))
        stored = self.rows("SELECT state FROM operations WHERE kind = 'task'")
        self.assertEqual(stored, [("intent",)] if fault == "saved" else [])
        self.assertEqual(self.counts(), (1, 0, 0))

    def test_state_stays_unknown_until_the_database_has_answered(self):
        for fault in ("saved", "lost"):
            with self.subTest(fault):
                token = self.broken(fault)
                for _ in range(2):
                    self.check_unknown(token, fault)
                    self.assertRaises(sqlite3.OperationalError, self.store.settle)
                self.store._db = self.real
                with mock.patch.object(Store, "_check_files", side_effect=FileNotFoundError("gone")):
                    self.assertRaises(FileNotFoundError, self.store.settle)  # the database is not there
                    self.assertRaises(FileNotFoundError, self.perform, self.store, "task")
                self.check_unknown(token, fault)
                for action in ("project", "task"):
                    with self.assertRaises(OpenOperation):
                        self.perform(self.store, action)
                    self.check_unknown(token, fault)
                self.store.settle()
                self.assertIs(self.store.recent[token].state, State.ABANDONED)
                self.assertEqual(self.rows("SELECT state FROM operations WHERE kind = 'task'"),
                                 [("abandoned",)] if fault == "saved" else [])
                self.perform(self.store, "task")
                self.assertEqual(self.counts(), (1, 1, 1))

    def test_another_window_and_a_restart_find_the_same_answer(self):
        for fault in ("saved", "lost"):
            with self.subTest(fault):
                token = self.broken(fault)
                self.store._db = self.real
                other = Store(self.path)
                self.addCleanup(other.close)
                found = [each for each in other.snapshot().operations if not each.settled]
                self.assertEqual([each.token for each in found], [token] if fault == "saved" else [])
                if found:
                    self.assertRaises(OpenOperation, other.create_project, "Другой")
                    other.adopt(found[0])
                    other.settle()
                    self.assertIs(other.recent[token].state, State.ABANDONED)
                self.check_unknown_locally(token)
                self.store.settle()
                self.assertIs(self.store.recent[token].state, State.ABANDONED)
                other.close()
                token = self.broken(fault)
                self.store._db = self.real
                self.reopen()
                found = [each for each in self.store.snapshot().operations if not each.settled]
                self.assertEqual([each.token for each in found], [token] if fault == "saved" else [])
                for each in found:
                    self.store.adopt(each)
                self.store.settle()
                self.perform(self.store, "task")
                self.assertEqual(self.counts(), (1, 1, 1))

    def check_unknown_locally(self, token: str) -> None:
        self.assertIsNone(self.store.recent[token].state)


class AcknowledgeTest(OperationCase):
    """C2R1-02. The store itself, below the presenter, which already leaves out what is open."""

    def refused(self, *tokens: str) -> None:
        recent, outcome = dict(self.store.recent), self.store._outcome
        rows = self.rows("SELECT * FROM operations")
        known = {each.token: each for each in self.store.snapshot().operations} | recent
        for state in (None, State.APPLIED, State.ABANDONED):  # as it is, and as a wrong report might show it
            shown = tuple(known[token] if known[token].settled and len(tokens) > 1
                          else storage.replace(known[token], state=state or known[token].state) for token in tokens)
            with self.assertRaisesRegex(OpenOperation, "не разобрана или показана не так"):
                self.store._mark_seen(shown)
            self.assertEqual((self.store.recent, self.store._outcome), (recent, outcome))
            self.assertEqual(self.rows("SELECT * FROM operations"), rows)

    def blocked(self) -> None:
        before = self.counts()
        self.assertRaises(OpenOperation, self.perform, self.store, "project")
        with self.assertRaises((OpenOperation, ValueError)):  # a task that is already there is refused before that
            self.perform(self.store, "task")
        self.assertEqual(self.counts(), before)

    def test_open_intent(self):
        self.prepare("task")
        token = self.store._intend(Kind.TASK, "Новая", lambda: None, 1).token
        self.refused(token)
        self.blocked()
        other = Store(self.path)  # it knows the token only from the database
        self.addCleanup(other.close)
        with self.assertRaises(OpenOperation):
            other._mark_seen((other._find(token),))
        see(other, token)  # it may be shown, but that does not mark it
        self.assertFalse(other.snapshot().operations[-1].settled)

    def test_unknown_commits_and_failed_fence(self):
        for number in (1, 2):
            for fault in ("saved", "lost"):
                with self.subTest(commit=number, fault=fault):
                    self.prepare("task")
                    real = self.store._db
                    self.store._db = Faulty(real, {number: fault, number + 1: "lost"})
                    with self.assertRaises(sqlite3.OperationalError):
                        self.perform(self.store, "task")
                    self.store._db = real
                    (token,) = self.store.recent
                    self.refused(token)
                    self.blocked()
                    self.store.settle()
                    see(self.store)
                    self.assertEqual(self.store.recent, {})
                    self.assertEqual(self.store.snapshot().operations, [])

    def test_live_outcome_can_still_be_saved(self):
        self.prepare("run")
        self.store.change(1, Status.RUNNING, "test")
        start, outcome = self.store.recent
        self.assertEqual(self.store._outcome, outcome)
        self.refused(outcome)
        self.refused(start, outcome)  # the final one is not acknowledged either
        see(self.store)
        self.assertEqual(list(self.store.recent), [outcome])
        self.assertIs(self.store.change(1, Status.COMPLETED, "test", result=SIMULATED).status, Status.COMPLETED)
        see(self.store)
        self.assertEqual((self.store.recent, self.store.snapshot().operations), ({}, []))

    def test_final_results_can_be_acknowledged_twice(self):
        self.prepare("task")
        self.perform(self.store, "task")
        self.store._intend(Kind.TASK, "Брошенная", lambda: None, 1)
        self.store.settle()
        shown = tuple(self.store.recent.values())
        self.assertEqual([each.state for each in self.store.recent.values()], [State.APPLIED, State.ABANDONED])
        for _ in range(3):
            self.store._mark_seen(shown)
            self.assertEqual(self.store.recent, {})
            self.assertEqual(self.store.snapshot().operations, [])
        with self.assertRaises(LookupError):
            self.store._mark_seen((storage.replace(shown[0], token="f" * 32),))

    def test_error_keeps_what_the_window_knows(self):
        for fault in ("saved", "lost"):
            with self.subTest(fault):
                self.prepare("task")
                self.perform(self.store, "task")
                real, recent = self.store._db, dict(self.store.recent)
                self.store._db = Faulty(real, {1: fault})
                with self.assertRaises(sqlite3.OperationalError):
                    self.store._mark_seen(tuple(recent.values()))
                self.store._db = real
                self.assertEqual(self.store.recent, recent)
                self.store._mark_seen(tuple(recent.values()))
                self.assertEqual(self.store.snapshot().operations, [])

    def test_answer_that_contradicts_the_database_is_refused(self):
        self.prepare("task")
        self.perform(self.store, "task")
        (token, each), = self.store.recent.items()
        self.store.recent[token] = storage.replace(each, state=State.ABANDONED)
        self.refused(token)


class PresenterTest(OperationCase):
    """R2-02. Only what has been on the screen, and still is, can be marked as seen."""

    def setUp(self) -> None:
        super().setUp()
        for name in ("Один", "Два", "Три"):
            self.store.create_project(name)
        self.screen = Display()
        self.presenter = self.store.presenter(self.screen)

    def report(self, *numbers: int) -> Report:
        found = self.store.snapshot().operations
        return Report(tuple(Line(f"операция {found[each].token}", (found[each],)) for each in numbers))

    def pending(self) -> int:
        return self.rows("SELECT count(*) FROM operations WHERE acknowledged = 0")[0][0]

    def refused(self, receipt, error: type = DisplayError) -> None:
        rows, recent = self.rows("SELECT * FROM operations"), dict(self.store.recent)
        with self.assertRaises(error):
            self.presenter.acknowledge(receipt)
        self.assertEqual((self.rows("SELECT * FROM operations"), self.store.recent), (rows, recent))

    def test_store_has_no_public_way(self):
        """A1. The token of a final operation is known, but nothing public takes it."""
        self.assertFalse([name for name in dir(Store) if not name.startswith("_") and
                          any(word in name for word in ("acknowledge", "seen", "mark"))])
        self.assertRaises(RuntimeError, self.store.presenter, Display())
        self.reopen()
        self.assertEqual((len(self.store.snapshot().operations), self.pending()), (3, 3))

    def test_receipts_that_were_not_issued(self):
        """A2 and A3."""
        report = self.report(0, 1)
        self.refused(None)
        self.refused(Receipt(report, 1))  # nothing was shown at all
        first = self.presenter.show(report)
        self.refused(Receipt(report, first.showing))
        self.refused(Receipt(self.report(0, 2), first.showing))
        self.refused(copy.copy(first))
        second = self.presenter.show(self.report(2))
        self.refused(first)
        other = self.folder / "other"
        other.mkdir()
        create_database(other / "atm.db")
        stranger = Store(other / "atm.db")
        self.addCleanup(stranger.close)
        stranger.create_project("Один")
        theirs = stranger.presenter(Display())
        self.refused(theirs.show(report))
        with self.assertRaises(DisplayError):
            theirs.acknowledge(second)
        self.presenter.acknowledge(second)
        self.assertEqual([each.project_id for each in self.store.snapshot().operations], [1, 2])
        self.refused(first)

    def test_operation_of_another_store_is_unknown_here(self):
        other = self.folder / "other"
        other.mkdir()
        create_database(other / "atm.db")
        stranger = Store(other / "atm.db")
        self.addCleanup(stranger.close)
        stranger.create_project("Один")
        (theirs,) = stranger.recent.values()
        mine = self.report(0).lines
        self.refused(self.presenter.show(Report((*mine, Line(f"операция {theirs.token}", (theirs,))))), LookupError)

    def test_line_must_name_its_operations(self):
        first, second, _ = self.store.recent.values()
        for text, operations in (("СОХРАНЕНО", (first,)), (f"операция {second.token}", (first,)),
                                 (f"операция {first.token[:7]}", (first,)), (first.token, (first, second))):
            with self.assertRaisesRegex(ValueError, "не называет операцию"):
                Line(text, operations)

    def test_text_that_is_not_there(self):
        """A5, A6 and the hidden window, without Tk. The real field is in test_gui.py."""
        report = self.report(0, 1, 2)
        for name, wrong in (("cut", lambda text: text[:40]), ("last line", lambda text: text.rsplit("\n", 1)[0]),
                            ("empty", lambda text: ""), ("another", lambda text: text.replace("операция", "Операция", 1))):
            with self.subTest(name), mock.patch.object(self.screen, "read", lambda: wrong(self.screen.text)):
                self.assertRaises(DisplayError, self.presenter.show, report)
                self.refused(None)
        for name in ("show", "read"):
            receipt = self.presenter.show(report)
            with self.subTest(name), mock.patch.object(self.screen, name, side_effect=OSError("no window")):
                self.assertRaises(OSError, self.presenter.show, report)
                self.refused(receipt)
        self.screen.seen = False
        self.assertIsNone(self.presenter.show(report))
        self.screen.seen = True
        self.refused(receipt)
        self.assertEqual(self.pending(), 3)
        self.presenter.acknowledge(self.presenter.show(report))
        self.assertEqual(self.pending(), 0)

    def spoil(self, name: str) -> tuple:
        """Something happens to what is shown, and then everything is as it was."""
        text, other = self.screen.text, Display()

        def change():
            self.screen.text = text[:40]

        def hide():
            self.screen.seen = False

        def replace():
            other.text = text
            self.presenter._surface = other

        def restore():
            self.screen.text = text
            self.screen.seen = True
            self.presenter._surface = self.screen

        return {"text": change, "hidden": hide, "surface": replace}[name], restore

    def test_failed_check_is_final(self):
        """R1-04: the attempt fails, everything comes back, and the receipt is still worth nothing."""
        report = self.report(0, 1, 2)
        for name in ("text", "hidden", "surface"):
            with self.subTest(name):
                receipt = self.presenter.show(report)
                break_it, restore = self.spoil(name)
                break_it()
                self.refused(receipt)
                restore()
                self.assertEqual((self.screen.read(), self.screen.visible()), (report.text, True))
                for _ in range(2):
                    self.refused(receipt)
                self.assertRaises(DisplayError, self.presenter.check, receipt)
                self.assertEqual(self.pending(), 3)
        self.presenter.acknowledge(self.presenter.show(report))
        self.assertEqual(self.pending(), 0)

    def test_interruption_between_two_attempts_is_noticed(self):
        """R1-04: nobody has tried anything meanwhile. A surface can tell only what it has noticed itself."""
        report = self.report(0, 1, 2)
        for name in ("text", "hidden"):
            with self.subTest(name):
                receipt = self.presenter.show(report)
                break_it, restore = self.spoil(name)
                break_it(), restore()
                self.refused(receipt)
        self.presenter.acknowledge(self.presenter.show(report))

    def test_error_while_checking_is_final(self):
        """R1-04: at every question to the surface, and at the database. Ctrl+C as well."""
        report = self.report(0, 1, 2)
        for name in ("visible", "read", "changes"):
            for error, told in ((OSError("no window"), DisplayError), (KeyboardInterrupt(), KeyboardInterrupt)):
                with self.subTest(name, error=error):
                    receipt = self.presenter.show(report)
                    with mock.patch.object(self.screen, name, side_effect=error):
                        self.refused(receipt, told)
                    self.refused(receipt)
        for error in (sqlite3.OperationalError("busy"), KeyboardInterrupt()):
            with self.subTest("database", error=error):
                receipt = self.presenter.show(report)
                with mock.patch.object(self.store, "_mark_seen", side_effect=error):
                    self.refused(receipt, type(error))
                self.refused(receipt)
        self.assertEqual(self.pending(), 3)
        self.presenter.acknowledge(self.presenter.show(report))
        self.assertEqual(self.pending(), 0)

    def test_receipt_cannot_be_bound_to_another_operation(self):
        """R1-03: two results whose texts are equal, because the short codes are."""
        with mock.patch.object(storage.secrets, "token_hex", side_effect=["a" * 31 + "1", "a" * 31 + "2"]):
            self.store.create_project("А"), self.store.create_project("Б")
        first, second = self.store.snapshot().operations[-2:]
        one, two = (Report((Line("операция aaaaaaaa", (each,)),)) for each in (first, second))
        self.assertEqual((one.text, one.results, two.results), (two.text, (first,), (second,)))
        receipt = self.presenter.show(one)
        for change in (lambda: setattr(receipt, "report", two), lambda: setattr(receipt, "showing", 7),
                       lambda: setattr(receipt.report, "lines", two.lines),
                       lambda: setattr(receipt.report.lines[0], "operations", (second,)),
                       lambda: setattr(second, "token", first.token), lambda: delattr(receipt, "report")):
            self.assertRaises(FrozenInstanceError, change)
        self.refused(Receipt(two, receipt.showing))
        self.refused(storage.replace(receipt, report=two))
        self.presenter.acknowledge(receipt)
        flags = "SELECT project_id FROM operations WHERE acknowledged = 1"
        self.assertEqual(self.rows(flags), [(first.project_id,)])
        # Around the dataclass, as no code of ATM does: the presenter goes by its own record
        receipt = self.presenter.show(one)
        object.__setattr__(receipt, "report", two)
        self.refused(receipt)
        object.__setattr__(receipt, "report", one)
        self.refused(receipt)
        lines = list(one.lines)
        receipt = self.presenter.show(Report(lines))  # a list that is changed after the showing
        lines[:] = two.lines
        self.presenter.acknowledge(receipt)
        self.assertEqual(self.rows(flags), [(first.project_id,)])
        self.presenter.acknowledge(self.presenter.show(two))
        self.assertEqual(self.rows(flags), [(first.project_id,), (second.project_id,)])

    def test_repeated(self):
        """A7. COMMIT saved but reported as an error, another window that was first, and the same receipt again."""
        report = self.report(0, 1, 2)
        real, before = self.store._db, self.rows("SELECT * FROM operations")
        self.store._db = Faulty(real, {1: "lost", 2: "saved"})
        for pending in (3, 0):
            receipt, recent = self.presenter.show(report), dict(self.store.recent)
            self.assertRaises(sqlite3.OperationalError, self.presenter.acknowledge, receipt)
            self.assertEqual((self.pending(), self.store.recent), (pending, recent))
            self.refused(receipt)  # R1-04: whatever the database says, it needs a new showing now
        self.store._db = real
        size, receipt = self.path.read_bytes(), self.presenter.show(report)
        for _ in range(2):
            self.presenter.acknowledge(receipt)
            self.assertEqual(self.store.recent, {})
        self.assertEqual(self.path.read_bytes(), size)  # not even written again
        self.assertEqual(self.rows("SELECT * FROM operations"), [(*row[:-1], 1) for row in before])

    def test_another_window_was_first(self):
        receipt = self.presenter.show(self.report(0, 1, 2))
        other = Store(self.path)
        self.addCleanup(other.close)
        see(other, *(each.token for each in other.snapshot().operations))
        self.presenter.acknowledge(receipt)
        self.assertEqual((self.pending(), self.store.recent), (0, {}))

    def test_database_that_has_changed_in_between(self):
        """A8 and A9. One bad entry refuses the others as well."""
        for name, sql, error in (
                ("another state", "UPDATE operations SET state = 'abandoned', project_id = NULL WHERE id = 3;"
                                  "UPDATE operations SET subject = 'x' WHERE 0", (OpenOperation, DamagedDatabase)),
                ("damaged elsewhere", "UPDATE projects SET created_at = 'x' WHERE id = 1", DamagedDatabase)):
            with self.subTest(name):
                good = self.path.read_bytes()
                receipt = self.presenter.show(self.report(0, 1, 2))
                self.corrupt(*sql.split(";"))
                self.refused(receipt, error)
                self.path.write_bytes(good)
        operations = list(self.store.snapshot().operations)
        operations[2] = storage.replace(operations[2], state=State.ABANDONED, project_id=None)  # shown wrongly
        self.store.recent.clear()  # so that only the database can tell
        lines = tuple(Line(f"операция {each.token}", (each,)) for each in operations)
        self.refused(self.presenter.show(Report(lines)), OpenOperation)
        receipt = self.presenter.show(self.report(0, 1, 2))
        if sys.platform != "win32":  # there the open file cannot be replaced
            moved = self.path.with_name("moved.db")
            self.path.rename(moved)
            moved.with_name("atm.db").write_bytes(moved.read_bytes())
            self.refused(receipt, ValueError)
            os.replace(moved, self.path)
            receipt = self.presenter.show(self.report(0, 1, 2))
        self.assertEqual(self.pending(), 3)
        self.presenter.acknowledge(receipt)
        self.assertEqual(self.pending(), 0)

    def test_only_the_window_uses_it(self):
        """A10. Read from the source: an underscore alone keeps nobody out."""
        used = {"_mark_seen": [], "presenter": [], "acknowledge": []}
        for path in sorted((APP / "atm_app").glob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for owner in ast.walk(tree):
                if isinstance(owner, ast.ClassDef):
                    for node in ast.walk(owner):
                        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in used:
                            used[node.func.attr].append((path.name, owner.name))
            for name in used:  # and nowhere outside a class, nor without a call
                every = [node for node in ast.walk(tree) if isinstance(node, ast.Attribute) and node.attr == name
                         and not (name == "presenter" and isinstance(node.value, ast.Name) and node.value.id == "self")]
                self.assertEqual(len(every), sum(each[0] == path.name for each in used[name]), (path.name, name))
        self.assertEqual(used, {"_mark_seen": [("presenter.py", "Presenter")], "presenter": [("gui.py", "App")],
                                "acknowledge": [("gui.py", "App")]})


class IdentityTest(OperationCase):
    """C2R1-04. A migrated database with old records, and with new ones after the baseline."""
    old = MigrationTest.old

    def setUp(self) -> None:
        super().setUp()
        self.old()
        migrate_database(self.path)
        self.open()
        self.base = self.rows("SELECT projects, tasks, events FROM baseline")[0]
        self.assertEqual(self.base, self.counts())
        self.one = self.store.create_project("Один").id
        self.two = self.store.create_project("Два").id
        self.store.create_task(self.one, "Первая", "")
        self.store.create_task(self.two, "Вторая", "")
        self.store.close()  # operations 1 and 2 are projects, 3 and 4 tasks
        self.good = self.path.read_bytes()

    def refused(self, place: str, *statements: str) -> None:
        with self.subTest(place):
            self.path.write_bytes(self.good)
            self.corrupt(*statements)
            before = self.path.read_bytes()
            with self.assertRaisesRegex(DamagedDatabase, f"повреждены: {place}") as caught:
                Store(self.path)
            self.assertNotIn("секрет", str(caught.exception))
            self.assertEqual(self.path.read_bytes(), before)

    def test_old_records_need_no_operation(self):
        self.open()
        shown = self.store.snapshot()
        self.assertEqual([each.project_id for each in shown.operations], [self.one, self.two, self.one, self.two])
        self.assertEqual(len(shown.projects), self.base[0] + 2)

    def test_two_operations_cannot_name_one_project_or_task(self):
        """The unique index stops it. The check would find it too, for example if the file was made without the index."""
        for column, first, second, place in (("project_id", 1, 2, self.two), ("task_id", 3, 4, self.base[1] + 1)):
            with self.subTest(column):
                self.path.write_bytes(self.good)
                sql = f"UPDATE operations SET {column} = {place} WHERE id IN ({first}, {second})"
                with self.assertRaises(sqlite3.IntegrityError):
                    self.corrupt(sql)
                index = "operations_new_project" if column == "project_id" else "operations_new_task"
                self.raw(f"DROP INDEX {index}", "PRAGMA ignore_check_constraints = ON",
                         *(f"DROP TRIGGER {each.split()[2]}" for each in storage.SCHEMA if "TRIGGER" in each), sql)
                db = storage.connect(self.path)
                projects = {row["id"]: storage.read_project(row) for row in db.execute("SELECT * FROM projects")}
                tasks = {row["id"]: storage.read_task(row) for row in db.execute("SELECT * FROM tasks")}
                with self.assertRaisesRegex(DamagedDatabase, "операция #"):
                    check_operations(db, projects, tasks)
                db.close()

    def test_wrong_references(self):
        one, two, gone = self.one, self.two, 999
        swap = (f"UPDATE operations SET project_id = {gone} WHERE id = 1",
                f"UPDATE operations SET project_id = {one} WHERE id = 2",
                f"UPDATE operations SET project_id = {two} WHERE id = 1")
        self.refused(f"операция #1: она ссылается на запись #{two} в projects, а должна на #{one}", *swap)
        self.refused("операция #1: она ссылается", *swap, "UPDATE operations SET subject = 'Два' WHERE id = 1",
                     "UPDATE operations SET subject = 'Один' WHERE id = 2")
        self.refused("операция #1: она ссылается", f"UPDATE operations SET project_id = {gone} WHERE id = 1")
        self.refused("операция #1: она ссылается", "UPDATE operations SET project_id = 1 WHERE id = 1")  # an old one
        self.refused(f"операция #1: название проекта #{one} другое",
                     "UPDATE operations SET subject = 'секрет' WHERE id = 1")
        self.refused(f"операция #2: название проекта #{two} другое",
                     f"UPDATE projects SET name = 'секрет' WHERE id = {two}")
        self.refused("операция #3: название задачи", "UPDATE operations SET subject = 'секрет' WHERE id = 3")

    def test_missing_links(self):
        lost = "UPDATE operations SET state = 'abandoned', project_id = NULL WHERE id = {}"
        self.refused("операция #2: она ссылается", lost.format(1))  # the first
        self.refused("операции: последняя запись в projects", lost.format(2))  # the last
        self.refused("операция #2: ожидался номер 1|операция #2", "DELETE FROM operations WHERE id = 1")
        self.refused("операция #4: она ссылается", "UPDATE operations SET state = 'abandoned', task_id = NULL,"
                     " event_id = NULL WHERE id = 3")
        self.refused("операции: последняя запись", f"INSERT INTO projects VALUES(999, 'секрет', '{TIME}')")

    def test_malformed_operations(self):
        self.refused("операция #1: в поле token не код операции",
                     "UPDATE operations SET token = 'секрет' WHERE id = 1")
        self.refused("операция #1: в поле token не код операции",
                     f"UPDATE operations SET token = '{'F' * 32}' WHERE id = 1")
        self.refused("операция #2: в поле subject больше 80 знаков",
                     f"UPDATE operations SET subject = '{'секрет' * 20}' WHERE id = 2")
        for sign in ("\n", "\x07", "\u202e", "\u200b", "\u2028", "\x85"):
            self.refused("операция #2: в поле subject недопустимые знаки",
                         f"UPDATE operations SET subject = 'секрет' || char({ord(sign)}) || 'x' WHERE id = 2")
        self.refused("операция #1: в поле project_id не номер",
                     "UPDATE operations SET project_id = 'секрет' WHERE id = 1")
        self.refused("операция #1: в поле kind неизвестное значение",
                     "UPDATE operations SET kind = 'секрет' WHERE id = 1")

    def test_baseline(self):
        for column in ("projects", "tasks", "events"):
            for change in ("- 1", "+ 1", "+ 2"):
                self.refused("операция #", f"UPDATE baseline SET {column} = {column} {change}")
        self.refused("граница перехода", "DELETE FROM baseline")
        self.refused("граница перехода", "UPDATE baseline SET projects = 'секрет'")
        self.refused("граница перехода", "UPDATE baseline SET projects = -1")
        self.refused("граница перехода", "UPDATE baseline SET id = 2")
        self.refused("граница перехода", "INSERT INTO baseline VALUES(2, 0, 0, 0)")

    def test_baseline_without_later_records(self):
        self.old()
        migrate_database(self.path)
        self.good = self.path.read_bytes()
        for column in ("projects", "tasks", "events"):
            for change in ("- 1", "+ 1"):
                self.refused("операции: последняя запись", f"UPDATE baseline SET {column} = {column} {change}")

    def test_database_of_the_unreleased_build_is_left_alone(self):
        """Its operations have no baseline, and which records are older cannot be proved afterwards."""
        self.path.write_bytes(self.good)
        self.raw("DROP TABLE baseline", *(f"DROP TRIGGER {sql.split()[2]}" for sql in storage.ROWS),
                 "PRAGMA user_version = 2")
        before, files = self.path.read_bytes(), self.files()
        with self.assertRaisesRegex(DamagedDatabase, "(?s)создана пробной сборкой ATM.*v1-backup.*ДО обновления.*такой копии нет"):
            Store(self.path)
        with self.assertRaisesRegex(DamagedDatabase, "создана пробной сборкой ATM"):
            migrate_database(self.path)
        self.assertEqual((self.path.read_bytes(), self.files()), (before, files))


class MigrationOutcomeTest(OperationCase):
    """C2R1-07. Saved, unchanged or unknown, and never without the name of the copy."""
    old, backups, broken_commit, content = (MigrationTest.old, MigrationTest.backups, MigrationTest.broken_commit,
                                            MigrationTest.content)

    def ends(self, outcome: Outcome, image: bytes, reason: str = "", copy: Copy = Copy.EQUAL) -> Migration:
        """The path and the condition of the copy are always there."""
        done = migrate_database(self.path)
        self.assertEqual((done.outcome, done.verified, done.copy), (outcome, True, copy), done)
        self.assertRegex("; ".join(done.problems), reason or ".*")
        self.assertEqual(bool(done.counts), outcome is Outcome.SUCCESS)
        if copy is Copy.EQUAL:
            self.assertEqual([done.backup], self.backups())
            self.assertEqual(done.backup.read_bytes(), image)
        return done

    def unknown(self, image: bytes, reason: str = "") -> Migration:
        return self.ends(Outcome.UNKNOWN, image, reason)

    def after_commit(self, action, fault: str = "saved"):
        """Do something right after COMMIT, while it reports an error."""
        connect, first = storage.connect, []

        class Last(Faulty):
            def execute(self, sql, *values):
                try:
                    return super().execute(sql, *values)
                finally:
                    if sql == "COMMIT":
                        action()

        def faulty(path):
            db = connect(path)
            first.append(db)
            return Last(db, {1: fault}) if len(first) == 1 else db

        return mock.patch.object(storage, "connect", faulty)

    def test_files_that_appear_next_to_it(self):
        for fault in ("saved", "lost"):
            for suffix in storage.SIDECARS:
                with self.subTest(fault, suffix=suffix):
                    image = self.old()
                    with self.after_commit(lambda: self.beside(suffix).write_bytes(b"theirs"), fault):
                        self.unknown(image)
                    self.assertEqual(self.beside(suffix).read_bytes(), b"theirs")
                    self.beside(suffix).unlink()
                    if fault == "saved":
                        self.open()
                        self.store.close()
                    else:
                        self.assertEqual(self.path.read_bytes(), image)
                    self.backups()[0].unlink()

    def test_rollback_that_fails(self):
        class Stuck(Faulty):
            def execute(self, sql, *values):
                if sql in ("COMMIT", "ROLLBACK"):
                    raise sqlite3.OperationalError(f"{sql} failed")
                return self.db.execute(sql, *values)

        connect, first = storage.connect, []

        def stuck(path):
            first.append(connect(path))
            return Stuck(first[0], {}) if len(first) == 1 else first[-1]

        image = self.old()
        with mock.patch.object(storage, "connect", stuck):  # closing the connection has undone it, and that is checked
            self.ends(Outcome.FAILED, image, "COMMIT failed.*ROLLBACK failed")
        self.assertEqual(self.path.read_bytes(), image)
        self.assertRaises(NeedsMigration, Store, self.path)
        self.backups()[0].unlink()
        first.clear()
        with mock.patch.object(storage, "connect", stuck), \
                mock.patch.object(storage, "is_unchanged", side_effect=OSError("unreadable")):
            self.unknown(image, "unreadable")
        self.backups()[0].unlink()
        first.clear()
        with mock.patch.object(storage, "connect", stuck), mock.patch.object(storage, "is_unchanged", side_effect=[True, False]), \
                mock.patch.object(storage, "upgrade", side_effect=BROKEN):  # not even COMMIT was tried
            self.unknown(image, "disk I/O error; отменить запись не удалось: OperationalError: ROLLBACK failed")

    def test_ctrl_c_at_commit(self):
        for fault in ("saved", "lost"):
            with self.subTest(fault):
                image = self.old()

                def stop():
                    raise KeyboardInterrupt

                with self.after_commit(stop, fault):
                    if fault == "saved":
                        self.ends(Outcome.SUCCESS, image, "KeyboardInterrupt")
                        self.open()
                        self.store.close()
                    else:
                        self.ends(Outcome.FAILED, image, "KeyboardInterrupt")
                        self.assertEqual(self.path.read_bytes(), image)
                self.backups()[0].unlink()

    def test_error_before_commit_is_never_called_unknown(self):
        image = self.old()
        with mock.patch.object(storage, "upgrade", side_effect=BROKEN):
            self.ends(Outcome.FAILED, image, "disk I/O error")
        self.assertEqual(self.path.read_bytes(), image)

    def test_copy_that_is_damaged_afterwards(self):
        image = self.old()
        with self.after_commit(lambda: self.backups()[0].write_bytes(b"theirs"), ""):
            self.ends(Outcome.UNKNOWN, image, copy=Copy.DIFFERENT)
        self.assertNotEqual(self.path.read_bytes(), image)

    def test_success_is_reported_only_for_the_old_records(self):
        image = self.old()

        def change():
            self.corrupt("UPDATE projects SET name = 'другое' WHERE id = 1")

        with self.after_commit(change, ""):
            self.unknown(image, "прежние записи в projects отличаются")

    def test_new_record_of_another_window_does_not_hide_the_success(self):
        self.old()

        def write():
            other = Store(self.path)
            other.create_project("Уже новый")
            other.close()

        with self.after_commit(write, ""):
            self.assertEqual(migrate_database(self.path).counts[0] + 1, len(self.rows("SELECT id FROM projects")))

    def test_replaced_file(self):
        image = self.old()
        other = self.path.with_name("other.db")
        storage.create_database(other)
        if sys.platform == "win32":  # the file is open, so Windows does not let anybody replace it

            def replace():
                with self.assertRaises(PermissionError):
                    os.replace(other, self.path)

            with self.after_commit(replace):
                self.ends(Outcome.SUCCESS, image)
            return
        with self.after_commit(lambda: os.replace(other, self.path)):
            self.unknown(image, "заменён другим")


class HandleTest(FileCase):
    """C2R1-08. Whoever owns the handle or descriptor when a step fails closes it once."""

    def setUp(self) -> None:
        super().setUp()
        self.expected = os.stat(self.folder)

    def refused(self, name: str, reason: str) -> None:
        with self.assertRaisesRegex(OSError, reason):
            create_new(self.folder, name, self.expected)
        path = self.folder / name
        self.assertEqual(path.read_bytes(), b"")
        path.unlink()  # Windows refuses this while the handle is open

    def descriptors(self) -> int:
        return len(os.listdir("/proc/self/fd")) if sys.platform == "linux" else 0

    def test_file_object_cannot_be_made(self):
        before, close = self.descriptors(), os.close
        for name in ("FileIO", "BufferedWriter"):
            with self.subTest(name):
                closed = []
                with mock.patch.object(io, name, side_effect=OSError("no object")), \
                        mock.patch.object(storage.os, "close", lambda each: (closed.append(each), close(each))):
                    self.refused(name, "no object")
                self.assertEqual(len(closed), len(set(closed)))
                self.assertEqual(self.descriptors(), before)

    def test_closed_file_is_closed_once(self):
        before = self.descriptors()
        file = create_new(self.folder, "x", self.expected)
        file.write(b"text")
        file.close()
        file.close()
        self.assertEqual(self.descriptors(), before)
        self.assertEqual((self.folder / "x").read_bytes(), b"text")

    @unittest.skipUnless(sys.platform == "win32", "Windows handles")
    def test_windows_handle(self):
        import msvcrt
        with mock.patch.object(msvcrt, "open_osfhandle", side_effect=OSError("no descriptor")):
            self.refused("handle", "no descriptor")
        kernel = storage.windows_kernel()
        for length, reason in ((0, ""), (32768, "слишком длинный"), (99999, "слишком длинный")):
            fake = mock.Mock(wraps=kernel)
            fake.GetFinalPathNameByHandleW.side_effect = lambda *args: length
            with self.subTest(length), mock.patch.object(storage, "windows_kernel", return_value=fake):
                self.refused("path", reason)
                fake.CloseHandle.assert_not_called()  # the file object owned it by then

    @unittest.skipUnless(sys.platform == "linux", "only Linux syncs the folder")
    def test_folder_replaced_before_it_is_synced(self):
        place = self.folder / "place"
        place.mkdir()
        expected, make = os.stat(place), storage.create_new

        def replaced(*args):
            file = make(*args)
            place.rename(self.folder / "moved")
            place.mkdir()
            return file

        with mock.patch.object(storage, "create_new", replaced), self.assertRaisesRegex(OSError, "заменена другой"):
            write_notice(place, expected, "текст")


class DiagnosticsTest(OperationCase):
    """C2R1-09. A message names the record, the field and the reason, and never repeats the value."""
    old = MigrationTest.old
    SECRET = "СЕКРЕТ" * 50

    def refused(self, place: str, sql: str) -> None:
        self.store.close()
        good = self.path.read_bytes()
        self.corrupt(sql)
        with self.subTest(sql[:70]), self.assertRaisesRegex(DamagedDatabase, place) as caught:
            Store(self.path)
        self.assertNotIn("СЕКРЕТ", str(caught.exception))
        self.assertLess(len(str(caught.exception)), 400)
        self.path.write_bytes(good)

    def test_values_are_not_repeated(self):
        self.prepare("assign")
        for table, column, place in (
                ("projects", "created_at", "проект #1: в поле created_at не время"),
                ("tasks", "created_at", "задача #1: в поле created_at не время"),
                ("tasks", "updated_at", "задача #1: в поле updated_at не время"),
                ("tasks", "status", "задача #1: в поле status неизвестное"),
                ("tasks", "project_id", "задача #1: в поле project_id не номер"),
                ("events", "at", "задача #1, событие #1: в поле at не время"),
                ("events", "to_status", "событие #1: в поле to_status неизвестное"),
                ("events", "from_status", "событие #1: в поле from_status неизвестное"),
                ("events", "task_id", r"задача #\?, событие #1: в поле task_id не номер")):
            self.refused(place, f"UPDATE {table} SET {column} = '{self.SECRET}'")

    def test_times_have_one_format(self):
        self.prepare("project")
        for text in ("x", "", "2026-01-01", "2026-01-01T00:00:00+00:00", "2026-01-01T00:00:00.000000",
                     "2026-01-01T00:00:00.000000+01:00", "2026-01-01T00:00:00.000000Z", "2026-02-31T00:00:00.000000+00:00",
                     "2026-01-01 00:00:00.000000+00:00", TIME + "\n", "٢٠٢٦-01-01T00:00:00.000000+00:00"):
            self.refused("проект #1: в поле created_at не время UTC", f"UPDATE projects SET created_at = '{text}'")
        self.assertRegex(storage.now(), storage.TIME)

    def test_old_database_with_a_wrong_time_is_not_migrated(self):
        self.old()
        self.raw("UPDATE projects SET created_at = 'x' WHERE id = 1")
        image = self.path.read_bytes()
        with self.assertRaisesRegex(DamagedDatabase, "проект #1: в поле created_at"):
            migrate_database(self.path)
        self.assertEqual(self.path.read_bytes(), image)

    def test_record_readers_do_not_claim_to_check_everything(self):
        """They read one record. snapshot() and every write check the whole database."""
        self.prepare("assign")
        self.store.create_task(1, "Вторая", "")
        self.corrupt("UPDATE tasks SET status = 'bogus' WHERE id = 2")
        self.assertEqual(self.store.task(1).title, "Задача")
        self.assertRaises(DamagedDatabase, self.store.snapshot, 1, 1)
        self.assertRaises(DamagedDatabase, self.service.assign, 1)

    def test_empty_wal_is_not_a_missing_one(self):
        self.prepare("project")
        self.store.close()
        self.beside("-wal").touch()
        self.assertRaises(NeedsRecovery, Store, self.path)
        with self.assertRaisesRegex(ValueError, "файл -wal, но эта база его не использует"):
            recover_database(self.path)
        self.assertEqual(self.beside("-wal").read_bytes(), b"")
        self.beside("-wal").unlink()
        self.open()

class TextTest(OperationCase):
    """R2-07. Text that is not UTF-8, in every text column: the record and the field are named, never the content."""
    old = MigrationTest.old
    MARKER = "MARKER"
    OLD = {"projects": ("name", "created_at"),
           "tasks": ("title", "description", "assignee", "status", "result", "error", "created_at", "updated_at"),
           "events": ("at", "from_status", "to_status", "note")}
    NAMES = {"projects": "проект #1", "tasks": "задача #1", "events": "событие #1", "operations": "операция #1"}

    def check_columns(self, columns: dict[str, tuple[str, ...]], action, prepared: bytes,
                      begin=lambda: None) -> None:
        for table, names in columns.items():
            for name in names:
                with self.subTest(table, column=name):
                    self.store.close()  # or it would go on with the pages that it knows
                    self.path.write_bytes(prepared)
                    begin()
                    self.corrupt(f"UPDATE {table} SET {name} = CAST(x'{self.MARKER.encode().hex()}ff22' AS TEXT)"
                                 " WHERE id = 1")
                    before = self.path.read_bytes()
                    with contextlib.redirect_stderr(io.StringIO()) as errors:
                        with self.assertRaisesRegex(DamagedDatabase, f"{self.NAMES[table]}: в поле {name} не текст "
                                                                     "UTF-8") as caught:
                            action()
                    shown = "".join(traceback.format_exception(caught.exception)) + errors.getvalue()
                    self.assertNotIn(self.MARKER, shown)
                    self.assertEqual(self.path.read_bytes(), before)

    def corrupt(self, *statements: str) -> None:
        """Also for the older versions, whose triggers are others."""
        db = sqlite3.connect(self.path)
        triggers = [row[0] for row in db.execute("SELECT sql FROM sqlite_master WHERE type = 'trigger'")]
        db.close()
        self.raw("PRAGMA ignore_check_constraints = ON", "BEGIN", *(f"DROP TRIGGER {sql.split()[2]}" for sql in triggers),
                 *statements, *triggers)

    def test_opening(self):
        self.prepare("run")
        self.perform(self.store, "run")
        self.store.close()
        self.check_columns(self.OLD | {"operations": ("token", "kind", "subject", "state")}, lambda: Store(self.path),
                           self.path.read_bytes())

    def test_open_window(self):
        self.prepare("run")
        self.perform(self.store, "run")
        good = self.path.read_bytes()
        self.check_columns(self.OLD, lambda: self.store.snapshot(), good, self.open)
        self.check_columns(self.OLD, lambda: self.perform(self.store, "project"), good, self.open)

    def test_before_a_migration_and_during_a_recovery(self):
        image = self.old()
        self.check_columns(self.OLD, lambda: migrate_database(self.path), image)
        self.assertEqual(sorted(self.files()), ["atm.db"])

        def recover():
            self.beside("-journal").write_bytes(b"")
            try:
                recover_database(self.path)
            finally:
                self.beside("-journal").unlink()

        self.check_columns(self.OLD, recover, image)
        self.assertEqual(sorted(self.files()), ["atm.db"])

    def test_error_text_of_sqlite_is_not_repeated(self):
        error = sqlite3.OperationalError("Could not decode to UTF-8 column 'x' with text 'MARKER'")
        self.assertEqual(storage.message(error), "OperationalError: в базе есть текст не в UTF-8")
        self.assertEqual(storage.message(ValueError("a\x07\nb" + "x" * 900)), "a  b" + "x" * 496)


del MigrationTest  # imported for its fixtures only

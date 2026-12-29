"""R2-06: what a migration answers when something fails, from version 1 and from version 2.

As soon as a backup file exists, the answer is one Migration with its path. The outcome is compared with what the files
hold, never with the error that was injected.
"""
import contextlib
import os
import shutil
import sqlite3
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

from atm_app import store as storage
from atm_app.model import Kind, State
from atm_app.store import (Copy, DamagedDatabase, Migration, NeedsMigration, NeedsRecovery, Outcome, Store,
                           migrate_database, old_copies, recover_database)

from .test_core import APP, FileCase
from . import test_operations
from .test_operations import Faulty

LEGACY = Path(__file__).resolve().parent / "legacy"
TABLES = ("projects", "tasks", "events", "operations", "baseline")
# With the unchanged code of cycle 2, T2: its own migration, and then operations of every kind and state
MAKE = r'''
import sys
from pathlib import Path
from atm_app import store as storage
from atm_app.model import SIMULATED, Kind, Status
path = Path(sys.argv[1])
storage.migrate_database(path)
store = storage.Store(path)
project = store.create_project("Второй версии").id
for number, (to, fields) in enumerate(((Status.COMPLETED, {"result": SIMULATED}), (Status.FAILED, {"error": "сбой"}),
                                       (Status.INTERRUPTED, {}), (None, {}))):
    task = store.create_task(project, f"Задача {number}", "текст").id
    store.change(task, Status.ASSIGNED, "x", assignee="claude")
    if to:
        store.change(task, Status.RUNNING, "x")
        store.change(task, to, "x", **fields)
store.acknowledge(list(store.recent)[:5])
store._intend(Kind.TASK, "Брошенная", lambda: None, project)
store.settle()
store.create_task(project, "Готовая", "")
store.close()
'''
IMAGES: dict[int, bytes] = {}


def old_image(case: FileCase, version: int) -> bytes:
    """A database of this version, made by the code of its time. Each is made once."""
    if version not in IMAGES:
        IMAGES[version] = test_operations.MigrationTest.old(case)
        if version == 2:
            made = subprocess.run([sys.executable, "-B", "-X", "utf8", "-c", MAKE, str(case.path)],
                                  cwd=LEGACY / "c2t2", capture_output=True, text=True, encoding="utf-8", timeout=60)
            case.assertEqual((made.returncode, made.stderr), (0, ""))
            IMAGES[version] = case.path.read_bytes()
    case.fresh()
    case.path = case.folder / "atm.db"
    case.path.write_bytes(IMAGES[version])
    return IMAGES[version]


def content(path: Path) -> dict[str, list]:
    db = sqlite3.connect(path)
    try:
        known = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        return {table: db.execute(f"SELECT * FROM {table} ORDER BY id").fetchall() for table in TABLES if table in known}
    finally:
        db.close()


class Connection(Faulty):
    """The connection that makes the change. steps: SQL or "close", and "before" or "after" for the place of the error."""

    def __init__(self, db: sqlite3.Connection, steps: dict[str, str], action=lambda: None) -> None:
        super().__init__(db, {})
        self.steps, self.action = steps, action

    def step(self, name: str, call):
        place = self.steps.get(name)
        if place == "before":
            raise sqlite3.OperationalError(f"{name} failed")
        if place == "lost":
            self.db.execute("ROLLBACK")
        else:
            call()
        if name == "COMMIT":
            self.action()
        if place:
            raise sqlite3.OperationalError(f"{name} failed")

    def execute(self, sql, *values):
        if sql in ("COMMIT", "ROLLBACK"):
            return self.step(sql, lambda: self.db.execute(sql))
        return self.db.execute(sql, *values)

    def close(self):
        self.step("close", self.db.close)


class OutcomeTest(FileCase):
    """Plan 7.2 and B11. Every case is run for both versions."""

    def each(self, body) -> None:
        for version in (1, 2):
            with self.subTest(version=version):
                image = old_image(self, version)
                self.before = content(self.path)
                body(version, image)

    @contextlib.contextmanager
    def faults(self, steps: dict[str, str], action=lambda: None, checking: str = ""):
        """steps are for the first connection. checking: closing the connection that proves the result fails."""
        connect, made = storage.connect, []

        def faulty(path):
            db = connect(path)
            made.append(db)
            if len(made) == 1:
                return Connection(db, steps, action)
            return Connection(db, {"close": checking}) if checking and len(made) > 2 else db

        with mock.patch.object(storage, "connect", faulty):
            yield
        for db in made:
            db.close()  # Windows cannot remove a file that is open

    def ends(self, outcome: Outcome, image: bytes, *problems: str, copy: Copy = Copy.EQUAL, verified: bool = True,
             before: tuple[Path, ...] = ()) -> Migration:
        done = migrate_database(self.path)
        self.assertEqual((done.outcome, done.copy, done.verified), (outcome, copy, verified), done)
        text = "; ".join(done.problems)
        for each in problems:
            self.assertIn(each, text)
        self.assertEqual(bool(problems), bool(text), text)
        self.assertRegex(done.backup.name, rf"^atm-v{storage.number(image, 60)}-backup-[-0-9a-f]+\.db$")
        if copy is Copy.EQUAL:
            self.assertEqual(done.backup.read_bytes(), image)
        if outcome is Outcome.FAILED:
            self.assertEqual((self.path.read_bytes(), done.counts), (image, ()))
            self.assertRaises(NeedsMigration, Store, self.path)
        if outcome is Outcome.SUCCESS:
            self.assertEqual(done.counts, tuple(len(self.before[table]) for table in TABLES[:3]))
            self.check_new()
        return done

    def check_new(self) -> None:
        """The file is version 3 with every old row, and it can be used."""
        after = content(self.path)
        if "operations" not in self.before:
            self.assertEqual(after.pop("operations"), [])
            self.assertEqual(after.pop("baseline"), [(1, *(len(self.before[table]) for table in TABLES[:3]))])
        self.assertEqual(after, self.before)
        self.assertEqual(storage.number(self.path.read_bytes(), 60), 3)
        self.open()
        self.store.create_project("Новый")
        self.store.close()

    def test_no_error(self):
        def body(version, image):
            done = self.ends(Outcome.SUCCESS, image)
            self.assertEqual(set(self.files()), {"atm.db", done.backup.name})
            self.assertRaisesRegex(ValueError, "уже новой версии", migrate_database, self.path)
            self.assertEqual(old_copies(self.path), [done.backup.name])

        self.each(body)

    def test_backup_that_fails_its_check(self):
        def body(version, image):
            for number, (name, error, copy) in enumerate((("verify_backup", OSError("unreadable"), Copy.EQUAL),
                                                          ("publish", None, Copy.DIFFERENT))):
                publish = storage.publish
                broken = (lambda path, data: publish(path, data[:-1] + b"x")) if error is None else mock.Mock(side_effect=error)
                with mock.patch.object(storage, name, broken), mock.patch.object(storage, "upgrade") as change:
                    self.ends(Outcome.FAILED, image, "не прошла проверку, обновление не начато", copy=copy, verified=False)
                change.assert_not_called()

        self.each(body)

    def test_error_before_commit(self):
        def body(version, image):
            for steps in ({}, {"ROLLBACK": "before"}, {"ROLLBACK": "after"}, {"ROLLBACK": "before", "close": "after"}):
                with self.subTest(steps=steps), self.faults(steps), \
                        mock.patch.object(storage, "upgrade", side_effect=sqlite3.OperationalError("disk full")):
                    self.ends(Outcome.FAILED, image, "disk full", *(f"{name} failed" for name in steps))

        self.each(body)

    def test_error_at_commit(self):
        for steps, outcome in (({"COMMIT": "lost"}, Outcome.FAILED), ({"COMMIT": "after"}, Outcome.SUCCESS),
                               ({"COMMIT": "before", "ROLLBACK": "before"}, Outcome.FAILED),
                               ({"COMMIT": "lost", "close": "after"}, Outcome.FAILED),
                               ({"COMMIT": "after", "close": "after"}, Outcome.SUCCESS)):
            def body(version, image):
                with self.faults(steps):
                    self.ends(outcome, image, *(f"{name} failed" for name in steps))

            with self.subTest(steps=steps):
                self.each(body)

    def test_error_of_closing(self):
        """R2-06 as it was found: COMMIT has worked, and the path of the backup must not be lost."""
        for place in ("before", "after"):  # before: it is still open, but has no lock any more
            def body(version, image):
                with self.faults({"close": place}):
                    self.ends(Outcome.SUCCESS, image, "close failed")

            with self.subTest(place=place):
                self.each(body)

    def test_connection_that_can_neither_undo_nor_close(self):
        """The change is still in its open transaction. On both systems its journal lies next to the file."""
        def body(version, image):
            with self.faults({"COMMIT": "before", "ROLLBACK": "before", "close": "before"}):
                done = self.ends(Outcome.UNKNOWN, image, "COMMIT failed", "ROLLBACK failed", "close failed")
            self.assertEqual(done.backup.read_bytes(), image)

        self.each(body)

    def test_error_of_closing_what_checks_the_result(self):
        def body(version, image):
            with self.faults({}, checking="after"):
                done = migrate_database(self.path)
            self.assertEqual((done.outcome, done.copy), (Outcome.SUCCESS, Copy.EQUAL), done)
            self.assertEqual(done.problems, ("OperationalError: close failed",))
            self.check_new()

        self.each(body)

    def test_error_of_closing_the_file(self):
        @contextlib.contextmanager
        def recognized(path):
            with real(path) as found:
                yield found
            if path == self.path and sys._getframe(2).f_code is storage.migrate_database.__code__:
                raise error("file not closed")

        real = storage.recognized

        def body(version, image):
            with mock.patch.object(storage, "recognized", recognized):
                done = migrate_database(self.path)
            self.assertEqual((done.outcome, done.copy), (Outcome.SUCCESS, Copy.EQUAL), done)
            self.assertIn(f"{error.__name__}: file not closed", done.problems)

        for error in (OSError, KeyboardInterrupt):
            with self.subTest(error.__name__):
                self.each(body)

    def damage(self, kind: str):
        def act() -> None:
            (backup,) = self.folder.glob("*-backup-*")
            if kind == "missing":
                backup.unlink()
            elif kind == "different":
                backup.write_bytes(b"theirs")
            else:
                backup.unlink()
                backup.mkdir()

        return act

    def test_backup_that_is_lost_afterwards(self):
        for kind, copy in (("missing", Copy.MISSING), ("different", Copy.DIFFERENT), ("unreadable", Copy.UNREADABLE)):
            for steps, outcome in (({}, Outcome.UNKNOWN), ({"close": "after"}, Outcome.UNKNOWN),
                                   ({"COMMIT": "after"}, Outcome.UNKNOWN), ({"COMMIT": "lost"}, Outcome.FAILED)):
                def body(version, image):
                    with self.faults(steps, self.damage(kind)):
                        self.ends(outcome, image, *(f"{name} failed" for name in steps), copy=copy)
                    self.assertEqual(storage.number(self.path.read_bytes(), 60), version if outcome is Outcome.FAILED else 3)
                    for each in self.folder.iterdir():
                        if each.is_dir():
                            each.rmdir()

                with self.subTest(kind, steps=steps):
                    self.each(body)

    def test_original_that_is_changed_by_others(self):
        def neighbour():
            self.beside("-journal").write_bytes(b"theirs")

        def record():
            self.corrupt("UPDATE projects SET created_at = '2020-01-01T00:00:00.000000+00:00' WHERE id = 1")

        def operation():
            self.corrupt("UPDATE operations SET token = printf('%032d', 7) WHERE id = 1")

        def replaced():
            other = self.folder / "other.db"
            shutil.copyfile(self.path, other)
            os.replace(other, self.path)

        cases = {"neighbour": (neighbour, "рядом"), "record": (record, "projects отличаются"),
                 "operation": (operation, "operations отличаются")}
        if sys.platform != "win32":  # there the open file cannot be replaced
            cases["replaced"] = replaced, "заменён другим"
        for name, (action, problem) in cases.items():
            def body(version, image):
                if name == "operation" and version == 1:
                    return
                with self.faults({}, action):
                    done = migrate_database(self.path)
                self.assertEqual((done.outcome, done.copy, done.verified), (Outcome.UNKNOWN, Copy.EQUAL, True), done)
                if name != "neighbour":
                    self.assertIn(problem, "; ".join(done.problems))
                self.assertTrue(done.problems)

            with self.subTest(name):
                self.each(body)

    def test_ctrl_c_after_the_backup(self):
        """Wherever it comes: an outcome that fits the file, with the path."""
        names = ("verify_backup", "look_at_copy", "is_unchanged", "count_records", "upgrade", "check_database",
                 "check_migrated")
        for name in names:
            for number in range(1, 6):
                def body(version, image):
                    real, calls = getattr(storage, name), []

                    def stop(*args):
                        if list(self.folder.glob("*-backup-*")):
                            calls.append(1)
                            if len(calls) == number:
                                raise KeyboardInterrupt
                        return real(*args)

                    with mock.patch.object(storage, name, stop):
                        done = migrate_database(self.path)
                    self.assertTrue(done.backup.exists())
                    self.assertEqual(done.backup.read_bytes(), image)
                    if len(calls) >= number:
                        self.assertIn("KeyboardInterrupt", "; ".join(done.problems))
                    else:
                        self.assertEqual((done.outcome, done.problems), (Outcome.SUCCESS, ()))
                    if done.outcome is Outcome.SUCCESS:
                        self.check_new()
                    elif done.outcome is Outcome.FAILED:
                        self.assertEqual(self.path.read_bytes(), image)

                with self.subTest(name, call=number):
                    self.each(body)

    def test_error_right_after_the_backup_got_its_name(self):
        publish = storage.publish

        def body(version, image):
            def interrupted(path, data):
                publish(path, data)
                raise KeyboardInterrupt

            with mock.patch.object(storage, "publish", interrupted):
                self.ends(Outcome.FAILED, image, "KeyboardInterrupt", verified=False)

        self.each(body)

    def test_error_before_the_backup_is_an_ordinary_refusal(self):
        def body(version, image):
            for name in ("check_database", "publish"):
                with self.subTest(name), mock.patch.object(storage, name, side_effect=OSError("no space")), \
                        self.assertRaisesRegex(OSError, "no space"):
                    migrate_database(self.path)
                self.assertEqual(self.files(), {"atm.db": image})

        self.each(body)

    def test_process_that_dies_and_the_next_start(self):
        code = ("import os, sys\nfrom pathlib import Path\nfrom atm_app import store\nfrom tests.test_operations import Faulty\n"
                "connect, first = store.connect, []\n"
                "def faulty(path):\n    db = connect(path)\n    first.append(1)\n"
                "    return Faulty(db, {1: sys.argv[2]}) if len(first) == 1 else db\n"
                "store.connect = faulty\nstore.migrate_database(Path(sys.argv[1]))")
        for fault in ("die before", "die after"):
            def body(version, image):
                ended = subprocess.run([sys.executable, "-B", "-c", code, str(self.path), fault], cwd=APP, timeout=60)
                self.assertEqual(ended.returncode, 7)
                (name,) = old_copies(self.path)
                self.assertEqual((self.folder / name).read_bytes(), image)
                if fault == "die before":
                    self.assertEqual(self.path.read_bytes(), image)
                    self.assertRaises(NeedsRecovery, Store, self.path)
                    self.path = recover_database(self.path).path
                    self.assertRaises(NeedsMigration, Store, self.path)
                    self.assertEqual(old_copies(self.path), [name])  # the question can name it
                    self.assertIs(migrate_database(self.path).outcome, Outcome.SUCCESS)
                self.check_new()

            with self.subTest(fault):
                self.each(body)

    def test_open_operation_survives(self):
        """Version 2 only. It must still be settled afterwards."""
        old_image(self, 2)
        code = ("import sys\nfrom pathlib import Path\nfrom atm_app.store import Store\nfrom atm_app.model import Kind\n"
                "Store(Path(sys.argv[1]))._intend(Kind.PROJECT, 'Открытый', lambda: None)")
        subprocess.run([sys.executable, "-B", "-c", code, str(self.path)], cwd=LEGACY / "c2t2", check=True, timeout=60)
        self.before = content(self.path)
        self.assertIs(migrate_database(self.path).outcome, Outcome.SUCCESS)
        self.assertEqual(content(self.path), self.before)
        self.open()
        each = self.store.snapshot().operations[-1]
        self.assertEqual((each.kind, each.state), (Kind.PROJECT, State.INTENT))
        self.store.adopt(each)
        self.store.settle()
        self.assertIs(self.store.recent[each.token].state, State.ABANDONED)
        self.store.create_project("Открытый")

    def test_version_2_without_a_baseline_is_never_changed(self):
        """R2-08, B10: made by the unreleased build, both as a new database and by its migration."""
        code = ("import sys\nfrom pathlib import Path\nfrom atm_app import store\npath = Path(sys.argv[1])\n"
                "store.migrate_database(path) if path.exists() else store.create_database(path)\n"
                "each = store.Store(path)\neach.create_task(each.create_project('П').id, 'Задача', '')\neach.close()")
        for name in ("created", "migrated"):
            with self.subTest(name):
                self.fresh()
                self.path = self.folder / "atm.db"
                if name == "migrated":
                    old_image(self, 1)
                subprocess.run([sys.executable, "-B", "-X", "utf8", "-c", code, str(self.path)], cwd=LEGACY / "c2t1",
                               check=True, timeout=60)
                before = self.files()
                self.assertEqual(storage.number(before["atm.db"], 60), 2)
                self.assertEqual(len(before), 1 + (name == "migrated"))
                for action in (Store, migrate_database):
                    with self.assertRaises(DamagedDatabase) as caught:
                        action(self.path)
                    for part in ("создана пробной сборкой ATM, которая не выпускалась, или повреждена", "ДО обновления",
                                 "созданных позже, в ней НЕТ", "такой копии нет", "ничего не изменил"):
                        self.assertIn(part, str(caught.exception))
                    self.assertEqual(self.files(), before)


if __name__ == "__main__":
    unittest.main()

"""R1-01, R1-05 and R1-06: what a migration proves about the old records and its copy, and what it never offers.

Every database is synthetic. Each case starts from the same two images: version 1 and version 2, made by the code of
their time. What is compared are whole rows and whole files, never only their number.
"""
import os
import shutil
import sqlite3
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

from atm_app import store as storage
from atm_app.model import SIMULATED, Kind, Phase, State, Status
from atm_app.service import Service
from atm_app.store import (COLUMNS, Copy, DamagedDatabase, Migration, NameTaken, NeedsMigration, NeedsRecovery,
                           Outcome, Publication, Store, create_database, migrate_database, old_copies, recover_database)

from .test_core import FileCase
from .test_migration import LEGACY, OutcomeTest, content, old_image
from .test_operations import TIME, see

LATER = "2030-01-01T00:00:00.000000+00:00"
BASELINE = ("id", "projects", "tasks", "events")
Row = tuple[str, dict]


def text_of(value: object) -> str:
    return "NULL" if value is None else repr(value) if isinstance(value, int) else "'" + str(value).replace("'", "''") + "'"


class MigrationCase(FileCase):
    faults = OutcomeTest.faults

    def changed(self, table: str, number: int, **fields: object) -> str:
        return f"UPDATE {table} SET {', '.join(f'{name} = {text_of(value)}' for name, value in fields.items())} WHERE id = {number}"

    def everything(self) -> dict[str, bytes | str]:
        """Every name in the folder with every byte."""
        return {each.name: each.read_bytes() if each.is_file() else "folder" for each in self.folder.iterdir()}


class RowsTest(MigrationCase):
    """The comparison itself, without the checks that come before it: each column of each old row."""

    def setUp(self) -> None:
        super().setUp()
        self.images = {}
        for version in (1, 2):
            old = old_image(self, version)
            self.assertIs(migrate_database(self.path).outcome, Outcome.SUCCESS)
            self.images[version] = old, self.path.read_bytes()

    @staticmethod
    def open_up(db: sqlite3.Connection) -> None:
        """Without what SQLite itself would refuse, so that the comparison has to notice it."""
        db.execute("PRAGMA ignore_check_constraints = ON")
        for kind, name in db.execute("SELECT type, name FROM sqlite_master WHERE type IN ('trigger', 'index') AND sql NOT NULL"
                                     ).fetchall():
            db.execute(f"DROP {kind} {name}")

    def compare(self, version: int, *statements: str, before: tuple[str, ...] = ()) -> str:
        """The reason of the refusal, or nothing. before is also done to the old database."""
        old, new = map(storage.open_image, self.images[version])
        try:
            for db, todo in ((old, before), (new, before + statements)):
                self.open_up(db)
                for sql in todo:
                    db.execute(sql)
            storage.check_kept_rows(old, new)
        except ValueError as error:
            return str(error)
        finally:
            old.close(), new.close()
        return ""

    def rows(self, version: int, table: str) -> list[dict]:
        db = storage.open_image(self.images[version][0])
        try:
            return [dict(row) for row in db.execute(f"SELECT * FROM {table} ORDER BY id")]
        finally:
            db.close()

    @staticmethod
    def others(name: str, value: object) -> list[object]:
        """Other values for a column: a likely one, another type, and nothing."""
        if name == "id":  # SQLite keeps nothing but whole numbers there
            return [value + 40]
        found = [value + 40 if isinstance(value, int) else f"{value} " if value else "x",
                 str(value) + "x" if isinstance(value, int) else 7]
        return found if value is None else found + [None]

    def test_every_column_of_every_old_row(self):
        done = set()
        for version in (1, 2):
            self.assertEqual(self.compare(version), "")
            for table, names in COLUMNS.items():
                if table == "operations" and version == 1:
                    continue
                for row in self.rows(version, table):
                    self.assertEqual(tuple(row), names)
                    for name, value in row.items():
                        for other in self.others(name, value):
                            if other is None and name in ("name", "created_at", "title", "description", "status", "at", "note",
                                                          "to_status", "updated_at", "project_id", "task_id", "token", "kind",
                                                          "subject", "state", "acknowledged") and not (
                                                              table == "operations" and name in ("project_id", "task_id")):
                                continue  # NOT NULL: SQLite itself refuses it
                            with self.subTest(version=version, table=table, id=row["id"], column=name, value=other):
                                sql = self.changed(table, row["id"], **{name: other})
                                # an event with a higher number is first taken for a later step of its task
                                where = "(events|tasks)" if (table, name) == ("events", "id") else table
                                self.assertRegex(self.compare(version, sql), f"прежние записи в {where} отличаются от копии")
                                done.add((version, table, name))
        self.assertEqual(done, {(version, table, name) for version in (1, 2) for table, names in COLUMNS.items()
                                for name in names if version == 2 or table != "operations"})
        for version in (1, 2):
            for name in BASELINE[1:]:
                self.assertRegex(self.compare(version, f"UPDATE baseline SET {name} = {name} + 1"),
                                 "граница перехода не совпадает" if version == 1 else f"в baseline отличаются.*поле {name}")
            for sql in ("DELETE FROM baseline", "INSERT INTO baseline VALUES(2, 0, 0, 0)", "UPDATE baseline SET id = 2"):
                self.assertRegex(self.compare(version, sql), "граница перехода|в baseline отличаются")

    def test_missing_additional_and_exchanged_rows(self):
        for version in (1, 2):
            for table in list(COLUMNS)[:4 if version == 2 else 3]:
                last, refused = len(self.rows(version, table)), f"прежние записи в {table} отличаются от копии"
                names = ", ".join(COLUMNS[table][1:])
                for sql in (*(f"DELETE FROM {table} WHERE id = {number}" for number in {1, last}), f"DELETE FROM {table}",
                            f"UPDATE {table} SET id = 0 WHERE id = 1"):
                    with self.subTest(version, sql=sql):
                        self.assertRegex(self.compare(version, sql), refused)
                shape = {"projects": f"0, 'x', '{TIME}'", "tasks": f"0, 1, 'x', '', NULL, 'created', NULL, NULL, '{TIME}', '{TIME}'",
                         "events": f"0, 1, '{TIME}', NULL, 'created', ''",
                         "operations": f"0, '{'f' * 32}', 'task', 'x', 'abandoned', 1, NULL, NULL, 0"}[table]
                self.assertRegex(self.compare(version, f"INSERT INTO {table} VALUES({shape})"), refused)
                if table in ("tasks", "events"):  # the others have unique columns
                    self.assertRegex(self.compare(version, f"INSERT INTO {table} SELECT 0, {names} FROM {table} WHERE id = 1"), refused)
                if last > 1:  # two rows have changed places
                    swap = [f"UPDATE {table} SET id = {a} WHERE id = {b}" for a, b in ((-9, 1), (1, 2), (2, -9))]
                    self.assertRegex(self.compare(version, *swap), refused)

    def test_before_commit_nothing_at_all_may_differ(self):
        """The same comparison inside the transaction allows not even what another window could do later."""
        for version in (1, 2):
            image, new = self.images[version]
            for sql in ("UPDATE tasks SET result = result || '!' WHERE id = 1", "UPDATE tasks SET error = 'x' WHERE id = 2",
                        "UPDATE tasks SET assignee = 'x' WHERE id = 4", f"INSERT INTO projects VALUES(9, 'x', '{TIME}')",
                        "UPDATE baseline SET events = 0", *(("UPDATE operations SET acknowledged = 1 WHERE id = 6",
                                                             "UPDATE operations SET acknowledged = 0 WHERE id = 1")
                                                            if version == 2 else ())):
                with self.subTest(version, sql=sql):
                    db = storage.open_image(new)
                    try:
                        storage.check_unchanged_rows(image, db)
                        self.open_up(db)
                        db.execute(sql)
                        self.assertRaisesRegex(ValueError, "отлича|не совпадает", storage.check_unchanged_rows, image, db)
                    finally:
                        db.close()

    def test_steps_of_a_task(self):
        """What the later events say, and nothing more. Task 4 is new, 3 runs, 1 is finished."""
        def event(number: int, task: int, before: str, after: str) -> str:
            return f"INSERT INTO events VALUES({number}, {task}, '{LATER}', '{before}', '{after}', 'x')"

        def task(number: int, **fields: object) -> str:
            return self.changed("tasks", number, updated_at=LATER, **fields)

        assign, start = event(101, 4, "created", "assigned"), event(102, 4, "assigned", "running")
        end, fail = event(103, 4, "running", "completed"), event(103, 4, "running", "failed")
        stop = event(101, 3, "running", "interrupted")
        allowed = {
            "assigned": (assign, task(4, status="assigned", assignee="x")),
            "started": (assign, start, task(4, status="running", assignee="x")),
            "completed": (assign, start, end, task(4, status="completed", assignee="x", result=SIMULATED)),
            "failed": (assign, start, fail, task(4, status="failed", assignee="x", error="e")),
            "interrupted": (stop, task(3, status="interrupted"))}
        refused = {
            "no event": (self.changed("tasks", 4, status="assigned", assignee="x"),),
            "only the assignee": (self.changed("tasks", 4, assignee="x"),),
            "event without the task": (assign,),
            "another time": (assign, self.changed("tasks", 4, status="assigned", assignee="x", updated_at=TIME)),
            "result too early": (assign, task(4, status="assigned", assignee="x", result=SIMULATED)),
            "error with a result": (assign, start, end, task(4, status="completed", assignee="x", result=SIMULATED, error="e")),
            "result with an error": (assign, start, fail, task(4, status="failed", assignee="x", error="e", result=SIMULATED)),
            "step left out": (start, task(4, status="running", assignee="x")),
            "title as well": (assign, task(4, status="assigned", assignee="x", title="Другая")),
            "assignee replaced on the way": (stop, task(3, status="interrupted", assignee="y")),
            "assignee removed on the way": (stop, task(3, status="interrupted", assignee=None)),
            "assigned again": (event(101, 3, "running", "assigned"), task(3, status="assigned", assignee="y")),
            "finished task goes on": (event(101, 1, "completed", "interrupted"), task(1, status="interrupted")),
            "finished once more": (event(101, 1, "running", "completed"), task(1, result=SIMULATED + "!")),
            "begins again": (f"INSERT INTO events VALUES(101, 1, '{LATER}', NULL, 'created', 'x')", task(1, status="created"))}
        for version in (1, 2):
            for name, statements in allowed.items():
                with self.subTest(version, allowed=name):
                    self.assertEqual(self.compare(version, *statements), "")
            for name, statements in refused.items():
                with self.subTest(version, refused=name):
                    self.assertRegex(self.compare(version, *statements), "прежние записи в tasks отличаются от копии")

    def test_value_that_was_there_is_never_replaced(self):
        """Neither can happen in a valid database. The comparison does not rely on that."""
        end = (f"INSERT INTO events VALUES(101, 3, '{LATER}', 'running', 'completed', 'x')",
               self.changed("tasks", 3, status="completed", updated_at=LATER, result=SIMULATED))
        self.assertEqual(self.compare(2, *end), "")
        self.assertRegex(self.compare(2, *end, before=(self.changed("tasks", 3, result="прежний"),)), "запись #3, поле result")
        storage.require("tasks", {"id": 1, "x": 1}, {"id": 1, "x": 1})
        for other in (1.0, True, "1", None):
            self.assertRaisesRegex(ValueError, "поле x", storage.require, "tasks", {"id": 1, "x": 1}, {"id": 1, "x": other})

    def test_steps_of_an_operation(self):
        """An open one of each kind that can be left open. Then links, state and flag, one at a time and together."""
        def intent(kind: str, project: int | None, task: int | None) -> str:
            return (f"INSERT INTO operations VALUES(18, '{'e' * 32}', '{kind}', 'x', 'intent', {text_of(project)}, "
                    f"{text_of(task)}, NULL, 0)")

        def end(**fields: object) -> str:
            return self.changed("operations", 18, **fields)

        kinds = {"project": (None, None), "task": (2, None), "assign": (2, 9), "outcome": (1, 3)}
        links = {"project": {"project_id": 3}, "task": {"task_id": 10, "event_id": 28}, "assign": {"event_id": 28},
                 "outcome": {"event_id": 28}}
        for kind, (project, task) in kinds.items():
            before, new = (intent(kind, project, task),), links[kind]
            allowed = [(), (end(state="abandoned"),), (end(state="abandoned", acknowledged=1),),
                       (end(state="applied", **new),), (end(state="applied", acknowledged=1, **new),)]
            refused = [(end(acknowledged=1),), (end(state="other"),), (end(subject="y"),), (end(token="d" * 32),),
                       (end(kind="start"),), (end(event_id=28),), (end(event_id=1),), (end(state="applied", event_id=12),),
                       (end(state="applied", **{**new, "event_id": 5}),), (end(state="abandoned", event_id=28),),
                       (end(state="abandoned", acknowledged=2),), ("DELETE FROM operations WHERE id = 18",)]
            old = {"project_id": project, "task_id": task}
            for name, value in old.items():
                if value is None:  # it may only lead to a new record, and only if the change was made
                    refused += [(end(**{name: 1}),), (end(state="applied", **{**new, name: 1}),), (end(state="abandoned", **{name: 99}),)]
                else:
                    refused += [(end(**{name: other}),) for other in (None, value - 1, value + 90)]
                    refused += [(end(state=state, **{**(new if state == "applied" else {}), name: other}),)
                                for state in ("abandoned", "applied") for other in (None, value - 1, value + 90)]
            for statements in allowed:
                with self.subTest(kind, allowed=statements):
                    self.assertEqual(self.compare(2, *statements, before=before), "")
            for statements in refused:
                with self.subTest(kind, refused=statements):
                    self.assertRegex(self.compare(2, *statements, before=before), "прежние записи в operations отличаются от копии")
        self.assertEqual(self.compare(2, "UPDATE operations SET acknowledged = 1 WHERE acknowledged = 0"), "")
        self.assertRegex(self.compare(2, "UPDATE operations SET acknowledged = 0 WHERE id = 1"), "запись #1, поле acknowledged")
        self.assertRegex(self.compare(2, "UPDATE operations SET state = 'applied', task_id = 4, event_id = 12 WHERE id = 16"),
                         "запись #16, поле state")


class PreservationTest(MigrationCase):
    """The same through migrate_database: something happens right after its COMMIT, before it looks again."""

    def after_commit(self, version: int, action) -> tuple[Migration, dict, dict]:
        """The answer, and the rows before the migration and after it. Copy and database are compared byte by byte."""
        image, left = old_image(self, version), []
        before = content(self.path)

        def act() -> None:
            action()
            left.append(self.path.read_bytes())

        with self.faults({}, act):
            done = migrate_database(self.path)
        self.assertEqual((done.copy, done.verified, done.publication), (Copy.EQUAL, True, Publication.CONFIRMED), done)
        self.assertEqual(done.backup.read_bytes(), image)
        self.assertEqual(self.path.read_bytes(), left[0])  # looking has changed nothing, whatever the answer is
        self.assertEqual({each.name for each in self.folder.iterdir()}, {"atm.db", done.backup.name})
        return done, before, content(self.path)

    def refuse(self, version: int, reason: str, *statements: str) -> None:
        done, before, after = self.after_commit(version, lambda: self.corrupt(*statements))
        self.assertEqual((done.outcome, done.counts), (Outcome.UNKNOWN, ()), done)
        self.assertRegex("; ".join(done.problems), reason)
        self.assertNotEqual({table: after[table] for table in before}, before)

    def test_changes_that_look_valid(self):
        """R1-01 as it was found. The structure, the histories and the operations agree, and only a value differs."""
        differs = "прежние записи в {} отличаются от копии: запись #{}, поле {}".format
        for version in (1, 2):
            for table, number, name, sql in (
                    ("tasks", 1, "result", "UPDATE tasks SET result = result || ' и ещё' WHERE id = 1"),
                    ("tasks", 2, "error", "UPDATE tasks SET error = 'другая' WHERE id = 2"),
                    ("tasks", 1, "assignee", "UPDATE tasks SET assignee = 'другой' WHERE id = 1"),
                    ("tasks", 3, "assignee", "UPDATE tasks SET assignee = 'другой' WHERE id = 3"),
                    ("tasks", 4, "description", "UPDATE tasks SET description = 'другое' WHERE id = 4"),
                    ("projects", 1, "created_at", f"UPDATE projects SET created_at = '{TIME}' WHERE id = 1"),
                    ("events", 7, "note", "UPDATE events SET note = 'другая' WHERE id = 7"),
                    ("events", 7, "at", f"UPDATE events SET at = '{TIME}' WHERE id = 7")):
                with self.subTest(version, sql=sql):
                    self.refuse(version, differs(table, number, name), sql)
        for table, number, name, sql in (
                ("tasks", 8, "assignee", "UPDATE tasks SET assignee = 'другой' WHERE id = 8"),
                ("tasks", 5, "result", "UPDATE tasks SET result = result || '!' WHERE id = 5"),
                ("operations", 1, "acknowledged", "UPDATE operations SET acknowledged = 0 WHERE id = 1"),
                ("operations", 6, "token", f"UPDATE operations SET token = '{'f' * 32}' WHERE id = 6"),
                ("operations", 16, "subject", "UPDATE operations SET subject = 'другое' WHERE id = 16"),
                ("operations", 16, "project_id", "UPDATE operations SET project_id = 1 WHERE id = 16")):
            with self.subTest(2, sql=sql):
                self.refuse(2, differs(table, number, name), sql)

    def test_every_column_through_the_whole_migration(self):
        """One column at a time. Which check notices it first does not matter: the answer is never SUCCESS."""
        for version in (1, 2):
            for table in list(COLUMNS)[:4 if version == 2 else 3]:
                for name in COLUMNS[table]:
                    value = {"id": 77, "project_id": 77, "task_id": 77, "event_id": 77, "status": "interrupted",
                             "state": "abandoned", "acknowledged": 0, "from_status": "running", "to_status": "failed",
                             "kind": "assign", "token": "f" * 32}.get(name, LATER if name in ("at", "created_at", "updated_at") else "x")
                    with self.subTest(version, table=table, column=name):
                        self.refuse(version, ".", self.changed(table, 1, **{name: value}))
        for name in BASELINE:
            with self.subTest("baseline", column=name):
                for version in (1, 2):
                    self.refuse(version, ".", f"UPDATE baseline SET {name} = {name} + 1", "UPDATE tasks SET title = 'x' WHERE id = 1")

    def test_step_that_leaves_something_out(self):
        """The comparison does not know what a value must be. That there must be one is checked before it."""
        event = "INSERT INTO events VALUES(101, 4, '{}', 'created', 'assigned', 'x')".format(LATER)
        for version in (1, 2):
            self.refuse(version, ".", event, self.changed("tasks", 4, status="assigned", updated_at=LATER))
            self.refuse(version, ".", event, self.changed("tasks", 4, status="assigned", updated_at=LATER, assignee="x"))  # no operation

    def test_missing_and_additional_rows(self):
        for version in (1, 2):
            for sql in ("DELETE FROM events WHERE id = 8", "DELETE FROM tasks WHERE id = 4", "DELETE FROM projects WHERE id = 1",
                        f"INSERT INTO projects VALUES(77, 'x', '{TIME}')", f"INSERT INTO projects VALUES(0, 'x', '{TIME}')",
                        "INSERT INTO events SELECT 77, task_id, at, from_status, to_status, note FROM events WHERE id = 8",
                        "INSERT INTO tasks SELECT 77, project_id, title, description, assignee, status, result, error, created_at,"
                        " updated_at FROM tasks WHERE id = 1",
                        *(("DELETE FROM operations WHERE id = 17", "DELETE FROM operations WHERE id = 1",
                           f"INSERT INTO operations VALUES(0, '{'f' * 32}', 'task', 'x', 'abandoned', 1, NULL, NULL, 0)")
                          if version == 2 else ())):
                with self.subTest(version, sql=sql):
                    self.refuse(version, ".", sql)

    def test_difference_before_commit_is_undone(self):
        """A mistake in the change itself: noticed inside the transaction, and the file is what it was."""
        upgrade = storage.upgrade
        for version in (1, 2):
            for table in list(COLUMNS)[:4 if version == 2 else 3]:
                for name in COLUMNS[table]:
                    if name in ("id", "status", "state", "kind"):
                        continue  # these are refused earlier, by the structure
                    value = {"project_id": 77, "task_id": 77, "event_id": 77, "acknowledged": 0, "token": "f" * 32,
                             "result": SIMULATED + "?"}.get(name, LATER if name in ("at", "created_at", "updated_at") else "x")
                    number = 2 if name == "error" else 1

                    def wrong(db, found):
                        triggers = [row[0] for row in db.execute("SELECT sql FROM sqlite_master WHERE type = 'trigger'")]
                        for sql in (*(f"DROP TRIGGER {sql.split()[2]}" for sql in triggers),
                                    self.changed(table, number, **{name: value}), *triggers):
                            db.execute(sql)
                        upgrade(db, found)

                    with self.subTest(version, table=table, column=name):
                        image = old_image(self, version)
                        with mock.patch.object(storage, "upgrade", wrong):
                            done = migrate_database(self.path)
                        self.assertEqual((done.outcome, done.copy, done.verified), (Outcome.FAILED, Copy.EQUAL, True), done)
                        self.assertEqual(self.everything(), {"atm.db": image, done.backup.name: image})
                        if (table, name) in (("tasks", "result"), ("tasks", "error"), ("tasks", "assignee"), ("operations", "acknowledged")):
                            self.assertRegex(done.problems[0], f"прежние записи в {table} отличаются от копии: запись #{number}, поле {name}")

    def test_comparison_that_fails_is_not_a_success(self):
        for version in (1, 2):
            for name in ("check_kept_rows", "open_image"):
                calls, real = [], getattr(storage, name)

                def failing(*args):
                    calls.append(1)
                    if len(calls) == (1 if name == "check_kept_rows" else 2):  # open_image: 1 is before COMMIT
                        raise MemoryError("no room")
                    return real(*args)

                with self.subTest(version, name=name):
                    image = old_image(self, version)
                    with mock.patch.object(storage, name, failing):
                        done = migrate_database(self.path)
                    self.assertEqual((done.outcome, done.copy, done.problems), (Outcome.UNKNOWN, Copy.EQUAL, ("MemoryError: no room",)))
                    self.assertEqual(done.backup.read_bytes(), image)

    def allow(self, version: int, action) -> tuple[dict, dict]:
        """Another window of this version works right after COMMIT. That is no reason to doubt the migration."""
        def act() -> None:
            store = Store(self.path)
            try:
                action(store)
            finally:
                store.close()

        done, before, after = self.after_commit(version, act)
        self.assertEqual((done.outcome, done.problems), (Outcome.SUCCESS, ()), done)
        self.assertEqual(done.counts, tuple(len(before[table]) for table in ("projects", "tasks", "events")))
        self.assertEqual(after["projects"][:len(before["projects"])], before["projects"])
        self.assertEqual(after["events"][:len(before["events"])], before["events"])
        return before, after

    def test_work_of_another_window_is_allowed(self):
        def finish(store: Store) -> None:
            Service(store).assign(4), Service(store).simulate(4)

        def fail(store: Store) -> None:
            Service(store).assign(4)
            store.change(4, Status.RUNNING, "x"), store.change(4, Status.FAILED, "x", error="сбой")

        def create(store: Store) -> None:
            store.create_task(store.create_project("Новый").id, "Новая", ""), store.create_task(1, "Ещё", "")

        for version in (1, 2):
            for name, action, number, changes in (
                    ("assign", lambda store: store.change(4, Status.ASSIGNED, "x", assignee="x"), 4,
                     {"assignee": "x", "status": "assigned"}),
                    ("complete", finish, 4, {"status": "completed"}), ("fail", fail, 4, {"status": "failed", "error": "сбой"}),
                    ("interrupt", lambda store: Service(store).mark_interrupted(3), 3, {"status": "interrupted"}),
                    ("create", create, 0, {})):
                with self.subTest(version, name=name):
                    before, after = self.allow(version, action)
                    for old, new in zip(before["tasks"], after["tasks"]):
                        if old[0] != number:
                            self.assertEqual(new, old)
                            continue
                        old, new = (dict(zip(COLUMNS["tasks"], row)) for row in (old, new))
                        self.assertEqual({key: new[key] for key in changes}, changes)
                        for key in ("id", "project_id", "title", "description", "created_at"):
                            self.assertEqual(new[key], old[key])
                    if version == 2:
                        self.assertEqual(after["operations"][:len(before["operations"])], before["operations"])

    def test_results_may_be_marked_as_seen(self):
        before, after = self.allow(2, lambda store: see(store, *(each.token for each in store.snapshot().operations)))
        self.assertIn(0, {row[-1] for row in before["operations"]})
        self.assertEqual(after["operations"], [(*row[:-1], 1) for row in before["operations"]])
        self.assertEqual((after["tasks"], after["events"]), (before["tasks"], before["events"]))

    def open_intent(self, kind: Kind) -> bytes:
        """Version 2 with an operation that a window of its time has left open."""
        old_image(self, 2)
        code = ("import sys\nfrom pathlib import Path\nfrom atm_app.store import Store\nfrom atm_app.model import Kind\n"
                "Store(Path(sys.argv[1]))._intend(Kind(sys.argv[2]), 'Открытая', lambda: None, 2 if sys.argv[2] == 'task' else None)")
        subprocess.run([sys.executable, "-B", "-X", "utf8", "-c", code, str(self.path), kind.value], cwd=LEGACY / "c2t2",
                       check=True, timeout=60)
        return self.path.read_bytes()

    def test_open_operation_may_be_settled(self):
        def settle(store: Store) -> None:
            store.adopt(store.snapshot().operations[-1])
            store.settle()

        def apply(store: Store) -> None:
            """No window of this version does that with an operation of another one, but it would be a legal end."""
            each = storage.replace(store.snapshot().operations[-1], phase=Phase.RECORDED)
            store.recent[each.token] = each

            def change():
                new = store._next("projects"), "Открытая", TIME
                store._write(each.token, storage.Change("projects", None, new))
                return None, storage.replace(each, project_id=new[0])

            store._apply(each, change)

        for kind, action, state, project in ((Kind.TASK, settle, "abandoned", 2), (Kind.PROJECT, settle, "abandoned", None),
                                             (Kind.PROJECT, apply, "applied", 3)):
            with self.subTest(kind, state=state):
                image = self.open_intent(kind)
                with mock.patch.object(sys.modules[__name__], "old_image", return_value=image):
                    before, after = self.allow(2, action)
                self.assertEqual(before["operations"][-1][4:], ("intent", 2 if kind is Kind.TASK else None, None, None, 0))
                self.assertEqual(after["operations"][-1][:4], before["operations"][-1][:4])
                self.assertEqual(after["operations"][-1][4:], (state, project, None, None, 0))

    def test_link_of_an_open_operation_must_stay(self):
        image = self.open_intent(Kind.TASK)
        for state in ("intent", "abandoned"):
            with self.subTest(state), mock.patch.object(sys.modules[__name__], "old_image", return_value=image):
                self.path.write_bytes(image)
                for each in self.folder.glob("*-backup-*"):
                    each.unlink()
                self.refuse(2, "прежние записи в operations отличаются от копии: запись #18, поле project_id",
                            f"UPDATE operations SET project_id = 1, state = '{state}' WHERE id = 18")


class PublicationTest(MigrationCase):
    """R1-05: from the moment when the copy may have its name, no error loses the path."""

    def each(self, body) -> None:
        for version in (1, 2):
            with self.subTest(version=version):
                body(old_image(self, version))

    def ends(self, image: bytes, publication: Publication, copy: Copy, *problems: str) -> Migration:
        """Not updated, the database is byte for byte the same, and the path is there with what is known about it."""
        done = migrate_database(self.path)
        self.assertEqual((done.outcome, done.publication, done.copy, done.verified, done.counts),
                         (Outcome.FAILED, publication, copy, False, ()), done)
        self.assertEqual((done.backup.parent, self.path.read_bytes()), (self.folder, image))
        self.assertRegex(done.backup.name, r"^atm-v[12]-backup-\d{8}-\d{6}-[0-9a-f]{8}\.db$")
        for each in problems:
            self.assertIn(each, "; ".join(done.problems))
        return done

    def after_publishing(self, error: BaseException):
        publish = storage.publish

        def then(path, data):
            publish(path, data)
            raise error

        return mock.patch.object(storage, "publish", then)

    def test_interrupted_right_after_the_name_was_given(self):
        def body(image):
            for error in (KeyboardInterrupt(), OSError("late")):
                with self.after_publishing(error):
                    done = self.ends(image, Publication.CONFIRMED, Copy.EQUAL, type(error).__name__)
                self.assertEqual(done.backup.read_bytes(), image)

        self.each(body)

    def test_interrupted_and_then_not_readable(self):
        """The case of the review: both at once."""
        def body(image):
            for copy in (Copy.UNREADABLE, Copy.DIFFERENT, Copy.MISSING):
                with self.after_publishing(KeyboardInterrupt()), mock.patch.object(storage, "look_at_copy", return_value=copy):
                    done = self.ends(image, Publication.UNCERTAIN, copy, "KeyboardInterrupt")
                self.assertEqual(done.backup.read_bytes(), image)
            for error in (KeyboardInterrupt(), OSError("cannot look")):
                for name in ("exists", "look_at_copy"):
                    real, calls = getattr(storage, name), []

                    def failing(path, *args):
                        if "-backup-" in path.name and not path.name.endswith(storage.SIDECARS):
                            calls.append(1)
                            raise error
                        return real(path, *args)

                    with self.after_publishing(KeyboardInterrupt()), mock.patch.object(storage, name, failing):
                        done = migrate_database(self.path)
                    self.assertTrue(calls)
                    self.assertEqual((done.outcome, done.publication), (Outcome.FAILED, Publication.UNCERTAIN))
                    self.assertEqual((done.backup.read_bytes(), self.path.read_bytes()), (image, image))

        self.each(body)

    def test_published_and_then_not_readable(self):
        def body(image):
            for copy in (Copy.UNREADABLE, Copy.DIFFERENT, Copy.MISSING):
                for error in (OSError("cannot read"), KeyboardInterrupt()):
                    with mock.patch.object(storage, "verify_backup", side_effect=error), \
                            mock.patch.object(storage, "look_at_copy", return_value=copy):
                        done = self.ends(image, Publication.CONFIRMED, copy, type(error).__name__)
                    self.assertEqual(done.backup.read_bytes(), image)

        self.each(body)

    def test_link_that_was_made_although_it_reports_an_error(self):
        link = os.link

        def body(image):
            for error in (KeyboardInterrupt(), OSError("late")):
                def late(source, target):
                    link(source, target)
                    raise error

                with mock.patch.object(storage.os, "link", late):
                    done = self.ends(image, Publication.CONFIRMED, Copy.EQUAL)
                self.assertEqual(done.backup.read_bytes(), image)

        self.each(body)

    def test_name_that_is_taken(self):
        """That is certain, so there is no copy to speak of. If it is not certain, the path is told all the same."""
        link = os.link

        def body(image):
            def taken(source, target):
                Path(target).write_bytes(b"theirs")
                link(source, target)

            with mock.patch.object(storage.os, "link", taken), self.assertRaisesRegex(NameTaken, "-backup-.*только что создала"):
                migrate_database(self.path)
            (name,) = old_copies(self.path)
            self.assertEqual(self.everything(), {"atm.db": image, name: b"theirs"})
            with mock.patch.object(storage.os, "link", taken), mock.patch.object(Path, "unlink", side_effect=KeyboardInterrupt):
                done = self.ends(image, Publication.UNCERTAIN, Copy.DIFFERENT)
            self.assertEqual(done.backup.read_bytes(), b"theirs")

        self.each(body)

    def test_nothing_was_published(self):
        def body(image):
            for place, name in ((storage.os, "link"), (storage.os, "fsync"), (storage, "create_new")):
                for error in (OSError("no space"), KeyboardInterrupt()):
                    with self.subTest(name, error=error), mock.patch.object(place, name, side_effect=error), \
                            self.assertRaises((OSError, ValueError, KeyboardInterrupt)):
                        migrate_database(self.path)
                    self.assertEqual(self.everything(), {"atm.db": image})

        self.each(body)


class NoBaselineTest(MigrationCase):
    """R1-06: version 2 is offered nothing before its baseline is known to be good. What is refused is not touched."""

    MAKE = ("import sys\nfrom pathlib import Path\nfrom atm_app import store\npath = Path(sys.argv[1])\n"
            "store.create_database(path)\neach = store.Store(path)\neach.create_task(each.create_project('П').id, 'Задача', '')\n"
            "each.close()")

    def unreleased(self) -> None:
        self.fresh()
        self.path = self.folder / "atm.db"
        subprocess.run([sys.executable, "-B", "-X", "utf8", "-c", self.MAKE, str(self.path)], cwd=LEGACY / "c2t1", check=True,
                       timeout=60)

    def valid(self) -> None:
        old_image(self, 2)

    def malformed(self, sql: str):
        def make() -> None:
            old_image(self, 2)
            db = sqlite3.connect(self.path)
            triggers = [row[0] for row in db.execute("SELECT sql FROM sqlite_master WHERE type = 'trigger'")]
            for each in ("PRAGMA ignore_check_constraints = ON", *(f"DROP TRIGGER {each.split()[2]}" for each in triggers), sql, *triggers):
                db.execute(each)
            db.commit()
            db.close()

        return make

    def interrupted(self, mode: str) -> None:
        """A process dies: in the middle of a big transaction, or with a commit that is only in the -wal file."""
        code = ("import os, sqlite3, sys\ndb = sqlite3.connect(sys.argv[1], isolation_level=None)\n"
                "db.execute('PRAGMA cache_size = 2')\ndb.execute('PRAGMA journal_mode = ' + sys.argv[2])\n"
                "db.execute('BEGIN IMMEDIATE')\ndb.execute('CREATE TABLE filler(x)')\n"
                "db.executemany('INSERT INTO filler VALUES(?)', [('x' * 3000,)] * 50)\ndb.execute('DROP TABLE filler')\n"
                "if sys.argv[2] == 'wal': db.execute('COMMIT')\nos._exit(7)")
        ended = subprocess.run([sys.executable, "-B", "-c", code, str(self.path), mode], timeout=60)
        self.assertEqual(ended.returncode, 7)
        self.assertTrue(self.beside("-journal" if mode == "delete" else "-wal").stat().st_size > 1000)

    def wal_mode(self) -> None:
        db = sqlite3.connect(self.path)
        db.execute("PRAGMA journal_mode = WAL")
        db.close()
        self.assertEqual(storage.sidecars(self.path), [])

    def neighbours(self) -> dict:
        def put(suffix: str, data: bytes):
            return lambda: self.beside(suffix).write_bytes(data)

        return {"alone": lambda: None, "empty journal": put("-journal", b""), "zeroed journal": put("-journal", b"\0" * 600),
                "interrupted write": lambda: self.interrupted("delete"), "commit in wal": lambda: self.interrupted("wal"),
                "wal mode": self.wal_mode, "foreign journal": put("-journal", b"theirs"), "foreign wal": put("-wal", b"theirs"),
                "empty wal": put("-wal", b""), "foreign shm": put("-shm", b"theirs"),
                "folder": lambda: self.beside("-journal").mkdir(),
                "several": lambda: (put("-journal", b"")(), put("-shm", b"")())}

    def clear(self) -> None:
        self.store.close()
        for each in self.folder.iterdir():
            each.rmdir() if each.is_dir() else each.unlink()

    def refused(self, before: dict[str, bytes | str]) -> list[str]:
        """Neither way of opening it leads to a question, and nothing is made or changed, not even in the end."""
        texts = []
        for action in (Store, migrate_database, recover_database):
            with self.assertRaises(Exception) as caught:
                action(self.path)
            self.assertNotIsInstance(caught.exception, (NeedsRecovery, NeedsMigration))
            self.assertIsInstance(caught.exception, (ValueError, OSError))
            self.assertEqual(self.everything(), before)
            texts.append(str(caught.exception))
        return texts[:2]

    def test_no_offer_without_a_good_baseline(self):
        kinds = {"unreleased": self.unreleased, "no row": self.malformed("DELETE FROM baseline"),
                 "wrong number": self.malformed("UPDATE baseline SET events = 11"),
                 "negative": self.malformed("UPDATE baseline SET tasks = -1"),
                 "text": self.malformed("UPDATE baseline SET projects = 'x'"),
                 "second row": self.malformed("INSERT INTO baseline VALUES(2, 1, 4, 12)")}
        for kind, make in kinds.items():
            for name in self.neighbours():
                with self.subTest(kind, neighbour=name):
                    self.clear()
                    make()
                    self.neighbours()[name]()
                    before = self.everything()
                    if name == "alone":  # nothing to recover, so the last step would answer differently
                        for action in (Store, migrate_database):
                            self.assertRaises(DamagedDatabase, action, self.path)
                        self.assertEqual(self.everything(), before)
                        continue
                    for text in self.refused(before):
                        if kind == "unreleased" and name in ("empty journal", "zeroed journal", "interrupted write", "commit in wal",
                                                             "wal mode"):
                            self.assertIn("создана пробной сборкой ATM, которая не выпускалась, или повреждена", text)
                        else:
                            self.assertRegex(text, "(?s)базу версии 2 нельзя безопасно проверить: .*не изменил и не предлагает")

    def test_files_that_cannot_be_read(self):
        """Even a good database: nobody knows what the file next to it holds."""
        real = storage.open_file

        def failing(path):
            if path.name.endswith("-journal"):
                raise PermissionError("refused")
            return real(path)

        for make in (self.unreleased, self.valid):
            with self.subTest(make.__name__):
                self.clear()
                make()
                self.beside("-journal").write_bytes(b"")
                with mock.patch.object(storage, "open_file", failing):
                    for text in self.refused(self.everything()):
                        self.assertRegex(text, "нельзя безопасно проверить: PermissionError: refused")

    def test_original_is_not_given_to_sqlite(self):
        real, folder = sqlite3.connect, self.folder.as_uri()

        def connect(target, *args, **options):
            self.assertNotIn(folder, str(target), "SQLite was given the original")
            return real(target, *args, **options)

        for make in (self.unreleased, self.valid):
            for name in ("empty journal", "interrupted write", "commit in wal", "wal mode"):
                with self.subTest(make.__name__, neighbour=name):
                    self.clear()
                    make()
                    self.neighbours()[name]()
                    before = self.everything()
                    with mock.patch.object(storage.sqlite3, "connect", connect):
                        for action in (Store, migrate_database):
                            self.assertRaises(NeedsRecovery if make == self.valid else DamagedDatabase, action, self.path)
                    self.assertEqual(self.everything(), before)

    def test_good_baseline_still_gets_the_offers(self):
        for name in ("empty journal", "zeroed journal", "interrupted write", "commit in wal", "wal mode"):
            with self.subTest(name):
                self.clear()
                self.valid()
                rows = content(self.path)
                self.neighbours()[name]()
                before = self.everything()
                for action in (Store, migrate_database):
                    self.assertRaises(NeedsRecovery, action, self.path)
                    self.assertEqual(self.everything(), before)
                found = recover_database(self.path).path
                self.assertEqual(self.everything(), {**before, found.name: found.read_bytes()})
                self.assertRaises(NeedsMigration, Store, found)
                self.assertEqual(content(found), rows)
                self.assertIs(migrate_database(found).outcome, Outcome.SUCCESS)

    def test_other_version_whose_copy_turns_out_to_be_such_a_database(self):
        """The first page may be older than the -wal file: only the copy shows what the database really is."""
        self.unreleased()
        shutil.copyfile(self.path, self.folder / "made.db")
        db = sqlite3.connect(self.folder / "made.db", isolation_level=None)
        db.execute("PRAGMA user_version = 1")
        db.execute("PRAGMA journal_mode = WAL")
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        db.execute("PRAGMA user_version = 2")
        self.path.write_bytes((self.folder / "made.db").read_bytes())
        self.beside("-wal").write_bytes((self.folder / "made.db-wal").read_bytes())
        db.close()
        for each in self.folder.glob("made.db*"):
            each.unlink()
        self.assertEqual(storage.number(self.path.read_bytes(), 60), 1)
        before = self.everything()
        for text in self.refused(before):
            self.assertIn("создана пробной сборкой ATM", text)


del OutcomeTest  # imported for its helper only: its own tests run in their module

if __name__ == "__main__":
    unittest.main()

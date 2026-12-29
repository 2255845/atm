"""C2R1-06: who may write to a version 2 database.

tests/legacy holds the unchanged model.py and store.py of T1 (8a35c37), T2 (2d67915) and T3 (dd4ad9c). They run in
processes of their own and open the database before the migration, as a window that somebody forgot to close.
"""
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

from atm_app.model import SIMULATED, Kind, State, Status
from atm_app.store import OpenOperation, Store, migrate_database

from .test_operations import TIME, MigrationTest, OperationCase

LEGACY = Path(__file__).resolve().parent / "legacy"
CHILD = r'''
import json, sys
from pathlib import Path
from atm_app import store as storage
from atm_app.model import SIMULATED, Status
storage.SIDECAR_WAIT = 0
store = storage.Store(Path(sys.argv[1]))
db, time = store._db, "2026-01-01T00:00:00.000000+00:00"
db.execute("PRAGMA busy_timeout = 0")
print(json.dumps(storage.__file__), flush=True)
def find(status):
    return db.execute("SELECT id FROM tasks WHERE status = ? ORDER BY id", (status,)).fetchone()[0]
calls = {
    "project": lambda n: store.create_project(f"Late {n}"),
    "task": lambda n: store.create_task(1, "Late", ""),
    "assign": lambda n: store.change(find("created"), Status.ASSIGNED, "late", assignee="x"),
    "start": lambda n: store.change(find("assigned"), Status.RUNNING, "late"),
    "complete": lambda n: store.change(find("running"), Status.COMPLETED, "late", result=SIMULATED),
    "fail": lambda n: store.change(find("running"), Status.FAILED, "late", error="x"),
    "interrupt": lambda n: store.change(find("running"), Status.INTERRUPTED, "late"),
}
for line in sys.stdin:
    n, sql = json.loads(line)
    answers = {}
    for name, call in {**calls, **{each: (lambda n, each=each: db.execute(each)) for each in sql}}.items():
        try:
            if name in sql: db.execute("BEGIN IMMEDIATE")
            call(n)
            if name in sql: db.execute("COMMIT")
            answers[name] = "written"
        except Exception as error:
            if db.in_transaction: db.execute("ROLLBACK")
            answers[name] = f"{type(error).__name__}: {error}"
    print(json.dumps(answers), flush=True)
'''
OLD_TABLES = (
    f"INSERT INTO projects(name, created_at) VALUES('sql', '{TIME}')",
    f"INSERT OR REPLACE INTO projects VALUES(1, 'sql', '{TIME}')",
    "UPDATE projects SET name = 'sql' || id", "DELETE FROM projects",
    "INSERT INTO tasks(project_id, title, description, status, created_at, updated_at)"
    f" VALUES(1, 'sql', '', 'created', '{TIME}', '{TIME}')",
    "UPDATE tasks SET title = 'sql'", "UPDATE tasks SET status = 'running' WHERE status = 'assigned'",
    "DELETE FROM tasks",
    f"INSERT INTO events(task_id, at, from_status, to_status, note) VALUES(1, '{TIME}', 'created', 'assigned', '')",
    "UPDATE events SET note = 'sql'", "DELETE FROM events",
)
NEW_TABLES = (
    f"INSERT INTO operations(token, kind, subject, state) VALUES('{'f' * 32}', 'project', 'sql', 'intent')",
    "UPDATE operations SET state = 'abandoned' WHERE state = 'intent'", "UPDATE operations SET acknowledged = 1",
    "UPDATE operations SET subject = 'sql'", "DELETE FROM operations",
    "INSERT INTO baseline VALUES(1, 0, 0, 0)", "INSERT OR REPLACE INTO baseline VALUES(1, 0, 0, 0)",
    "UPDATE baseline SET projects = 99", "DELETE FROM baseline",
)


class LegacyTest(OperationCase):
    old = MigrationTest.old

    def window(self, version: str) -> subprocess.Popen:
        child = subprocess.Popen([sys.executable, "-B", "-X", "utf8", "-c", CHILD, str(self.path)],
                                 cwd=LEGACY / version, text=True, encoding="utf-8", stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.addCleanup(lambda: (child.kill(), child.communicate()))
        line = child.stdout.readline()
        self.assertTrue(line, "" if line else child.stderr.read())
        self.assertEqual(Path(json.loads(line)).resolve(), LEGACY / version / "atm_app" / "store.py")
        return child

    def ask(self, child: subprocess.Popen, number: int, sql: tuple[str, ...]) -> dict[str, str]:
        child.stdin.write(json.dumps([number, sql]) + "\n")
        child.stdin.flush()
        return json.loads(child.stdout.readline())

    def test_window_of_an_older_version_cannot_write_after_the_migration(self):
        for version in ("t1", "t2", "t3"):
            with self.subTest(version, state="before the migration"):  # the attempts do work as long as they may
                self.old()
                child = self.window(version)
                answers = self.ask(child, 0, ())
                self.assertEqual({name for name, answer in answers.items() if answer == "written"},
                                 {"project", "task", "assign", "start", "complete", "fail", "interrupt"} - {
                                     name for name, answer in answers.items() if "NoneType" in answer})
                self.assertEqual([answers[name] for name in ("project", "task", "assign", "start", "complete")],
                                 ["written"] * 5)
                child.communicate()
            self.check_after_migration(version)

    def check_after_migration(self, version: str) -> None:
        self.old()
        child = self.window(version)
        migrate_database(self.path)
        self.open()
        store, sql, turn = self.store, OLD_TABLES + NEW_TABLES, iter(range(1, 99))

        def attack(state: str, applying: bool = False, sql: tuple[str, ...] = sql) -> None:
            with self.subTest(version, state=state):
                before, rows = self.path.read_bytes(), self.dump(store)
                answers = self.ask(child, next(turn), sql)
                self.assertEqual(len(answers), 7 + len(sql))
                self.assertEqual({name: answer for name, answer in answers.items() if answer == "written"}, {})
                self.assertEqual(self.path.read_bytes(), before)
                self.assertEqual(self.dump(store), rows)
                if version != "t3" and not applying:  # T3 checks the version before each transaction by itself
                    for name in ("project", "task", "assign"):
                        self.assertIn("no such function: atm_writer", answers[name])
                if not applying:
                    store.snapshot()

        attack("just migrated", sql=tuple(each for each in sql if each != "DELETE FROM operations"))  # it is empty
        ready = store.create_task(1, "Готовая", "").id
        self.service.assign(ready)
        attack("no open operation")
        task = store._intend(Kind.TASK, "Новая", lambda: None, 1)  # with "project" this is what the review reproduced
        attack("open intent of a task")
        store.settle()
        project = store._intend(Kind.PROJECT, "Late 99", lambda: None)
        attack("open intent of a project")
        store.settle()
        self.assertEqual({store.recent[each.token].state for each in (task, project)}, {State.ABANDONED})
        store.change(ready, Status.RUNNING, "test")
        attack("open outcome of a simulation")
        store.change(ready, Status.COMPLETED, "test", result=SIMULATED)
        attack("after the outcome")

        add = store._add_event

        def during(*args):
            attack("while a change is being applied", True)
            return add(*args)

        store._add_event = during
        new = store.create_task(1, "Новая", "")
        self.assertEqual(new.title, "Новая")
        del store._add_event
        attack("after the change")
        self.reopen()
        store = self.store
        attack("after a restart")
        self.service.assign(new.id)
        self.service.simulate(new.id)
        store.create_project("Новый")
        store.snapshot()
        child.communicate()
        self.assertEqual(store._db.execute("SELECT count(*) FROM projects WHERE name LIKE 'Late%' OR name LIKE 'sql%'"
                                           ).fetchone()[0], 0)

    @staticmethod
    def dump(store: Store) -> list:
        return [[row[:] for row in store._db.execute(f"SELECT * FROM {table} ORDER BY id")]
                for table in ("projects", "tasks", "events", "operations", "baseline")]


class AuthorizationTest(OperationCase):
    """The same boundary from inside: a current connection that writes anything else than it has announced."""

    def setUp(self) -> None:
        super().setUp()
        self.store.create_project("П")
        self.store.create_project("Р")
        self.store.create_task(1, "Первая", "")
        self.store.create_task(1, "Вторая", "")
        self.store.acknowledge(list(self.store.recent))

    PROJECT = ("project", "sql"), f"INSERT INTO projects(name, created_at) VALUES('sql', '{TIME}')"
    TASK = ("task", 1, "sql", ""), ("INSERT INTO tasks(project_id, title, description, status, created_at, updated_at)"
                                    f" VALUES(1, 'sql', '', 'created', '{TIME}', '{TIME}')")
    ASSIGN = ("status", 1, "created", "assigned"), "UPDATE tasks SET status = 'assigned', assignee = 'x' WHERE id = 1"
    EVENT = ("event", 1, "created", "assigned"), (
        "INSERT INTO events(task_id, at, from_status, to_status, note)"
        f" VALUES(1, '{TIME}', 'created', 'assigned', '')")

    def refused(self, token: str, announced: tuple | None, sql: str) -> None:
        db = self.store._db
        before = LegacyTest.dump(self.store)
        with self.subTest(sql, announced=announced):
            db.execute("BEGIN IMMEDIATE")
            try:
                with self.assertRaises(sqlite3.IntegrityError):
                    self.store._write(token, announced, sql, ()) if announced else db.execute(sql)
            finally:
                db.execute("ROLLBACK")
            self.assertEqual(LegacyTest.dump(self.store), before)

    def allowed(self, token: str, announced: tuple, sql: str) -> None:
        self.store._db.execute("BEGIN IMMEDIATE")
        self.assertEqual(self.store._write(token, announced, sql, ()).rowcount, 1)
        self.store._db.execute("ROLLBACK")

    def test_nothing_unannounced_is_written(self):
        everything = OLD_TABLES + NEW_TABLES
        operations = {"none": None, "project": lambda: self.store._intend(Kind.PROJECT, "sql", lambda: None),
                      "task": lambda: self.store._intend(Kind.TASK, "sql", lambda: None, 1),
                      "assign": lambda: self.store._intend(Kind.ASSIGN, "", lambda: self.store.task(1), None, 1)}
        for name, begin in operations.items():
            with self.subTest(open=name):
                if begin:
                    begin()
                for sql in everything:
                    if name == "none" and "WHERE state = 'intent'" in sql or "WHERE status = 'assigned'" in sql:
                        continue  # there is no such row
                    self.refused("", None, sql)
                self.store.settle()

    def test_token_and_row_must_both_be_right(self):
        rows = {"project": self.PROJECT, "task": self.TASK, "assign": self.ASSIGN, "event": self.EVENT}
        for token in ("", "f" * 32, self.store._db.execute("SELECT token FROM operations").fetchone()[0]):
            for announced, sql in rows.values():
                self.refused(token, announced, sql)  # nothing is open
        for kind, mine, begin in (
                ("project", {"project"}, lambda: self.store._intend(Kind.PROJECT, "sql", lambda: None)),
                ("task", {"task"}, lambda: self.store._intend(Kind.TASK, "sql", lambda: None, 1)),
                ("assign", {"assign", "event"},
                 lambda: self.store._intend(Kind.ASSIGN, "", lambda: self.store.task(1), None, 1))):
            with self.subTest(open=kind):
                token = begin().token
                for name, (announced, sql) in rows.items():
                    if name in mine:
                        self.allowed(token, announced, sql)
                        self.refused("f" * 32, announced, sql)
                        self.refused(token, (*announced[:-1], "другое"), sql)
                    else:
                        self.refused(token, announced, sql)
                self.store.settle()

    def test_other_targets_and_second_rows_are_refused(self):
        token = self.store._intend(Kind.ASSIGN, "", lambda: self.store.task(1), None, 1).token
        update = "UPDATE tasks SET status = '{}', assignee = 'x' WHERE id = {}"
        self.refused(token, ("status", 2, "created", "assigned"), update.format("assigned", 2))
        self.refused(token, ("status", 1, "created", "running"), update.format("running", 1))
        self.refused(token, self.ASSIGN[0], "UPDATE tasks SET status = 'assigned', assignee = 'x'")  # both tasks
        self.refused(token, self.ASSIGN[0], self.ASSIGN[1].replace("SET", "SET title = 'x',"))
        self.refused(token, ("event", 2, "created", "assigned"), self.EVENT[1].replace("VALUES(1", "VALUES(2"))
        self.refused(token, self.EVENT[0], self.EVENT[1] + f", (1, '{TIME}', 'created', 'assigned', '')")
        self.store.settle()
        token = self.store._intend(Kind.TASK, "sql", lambda: None, 1).token
        self.refused(token, ("task", 2, "sql", ""), self.TASK[1].replace("VALUES(1", "VALUES(2"))
        self.refused(token, ("event", 1, None, "assigned"), self.EVENT[1].replace("'created', 'assigned'",
                                                                                 "NULL, 'assigned'"))

    def test_operations_change_only_as_announced(self):
        operation = self.store._intend(Kind.TASK, "sql", lambda: None, 1)
        token, end = operation.token, "UPDATE operations SET state = 'abandoned' WHERE state = 'intent'"
        self.allowed(token, ("end", "abandoned", 0, 1, None, None), end)
        self.refused("f" * 32, ("end", "abandoned", 0, 1, None, None), end)
        self.refused(token, ("end", "applied", 0, 1, None, None), end)
        self.refused(token, ("end", "abandoned", 0, 1, None, None),
                     "UPDATE operations SET acknowledged = 0 WHERE id = 1")
        self.refused(token, ("intent", "task", "sql", 1, None), "INSERT INTO operations(token, kind, subject, state,"
                     f" project_id) VALUES('{token}', 'task', 'sql', 'intent', 1)")

    def test_program_with_its_own_function_still_needs_the_token(self):
        self.store._intend(Kind.PROJECT, "sql", lambda: None)
        for answer in ("", None, 1, "f" * 32):
            other = sqlite3.connect(self.path)
            other.create_function("atm_writer", -1, lambda *row: answer)
            with self.subTest(answer=answer), self.assertRaises(sqlite3.IntegrityError):
                other.execute(self.PROJECT[1])
            other.close()

    def test_untrusted_schema_stops_writing_and_not_reading(self):
        self.store._db.execute("PRAGMA trusted_schema = OFF")
        with self.assertRaisesRegex(sqlite3.OperationalError, "atm_writer"):
            self.store.create_project("Новый")
        self.assertEqual(len(self.store.snapshot().projects), 2)
        self.store._db.execute("PRAGMA trusted_schema = ON")
        self.store.settle()
        self.store.create_project("Новый")

    def test_current_window_is_not_hindered_by_another_current_one(self):
        other = Store(self.path)
        self.addCleanup(other.close)
        theirs = other._intend(Kind.PROJECT, "sql", lambda: None)
        with self.assertRaises(OpenOperation):
            self.store.create_project("Новый")
        self.refused(theirs.token, None, self.PROJECT[1])
        other.settle()
        self.store.create_project("Новый")
        other.create_project("Ещё один")
        self.store.snapshot(), other.snapshot()


del MigrationTest  # imported for its fixture only; its tests must not run twice

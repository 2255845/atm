"""C2R1-06 and R2-05: who may write to a version 3 database.

tests/legacy holds unchanged code: model.py and store.py of cycle 1, T1 (8a35c37), T2 (2d67915) and T3 (dd4ad9c), and
of cycle 2, T1 (38c6ed6), and the whole application of cycle 2, T2 (f90fd66). They run in processes of their own and
open the database before the migration, as a window that somebody forgot to close.
"""
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

from atm_app.model import SIMULATED, Kind, State, Status
from atm_app.store import NeedsRecovery, OpenOperation, Outcome, Store, migrate_database, old_copies

from .test_migration import content, old_image
from .test_operations import TIME, MigrationTest, OperationCase, see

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
if "careless" in sys.argv:  # the program does not look at the version any more, so only the database can stop it
    storage.check_database = lambda db: None
    storage.Store._check_files = lambda self: None
print(json.dumps(storage.__file__), flush=True)
def find(status):
    return db.execute("SELECT id FROM tasks WHERE status = ? ORDER BY id", (status,)).fetchone()[0]
started = []
calls = {
    "project": lambda n: store.create_project(f"Late {n}"),
    "task": lambda n: store.create_task(1, "Late", ""),
    "assign": lambda n: store.change(find("created"), Status.ASSIGNED, "late", assignee="x"),
    "start": lambda n: started.append(store.change(find("assigned"), Status.RUNNING, "late").id),
    "complete": lambda n: store.change(started[-1] if started else find("running"), Status.COMPLETED, "late", result=SIMULATED),
    "fail": lambda n: store.change(find("running"), Status.FAILED, "late", error="x"),
    "interrupt": lambda n: store.change(find("running"), Status.INTERRUPTED, "late"),
}
if hasattr(store, "adopt"):  # cycle 2 has operations
    from atm_app.model import Kind, Operation
    def intent(n):
        store._intend(Kind.TASK, f"Late {n}", lambda: None, 1)
    def fence(n):
        store.recent.clear()
        found = db.execute("SELECT token FROM operations WHERE state = 'intent'").fetchone()
        if not found and "careless" in sys.argv: raise LookupError("nothing is open")
        store.adopt(Operation(found[0] if found else "0" * 32, Kind.TASK, "Late", None, 1))
        store.settle()
    def acknowledge(n):
        store.recent.clear()
        store._outcome = None
        store.acknowledge([db.execute("SELECT token FROM operations ORDER BY state = 'intent', id").fetchone()[0]])
    calls |= {"intent": intent, "fence": fence, "acknowledge": acknowledge}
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
    f"INSERT OR REPLACE INTO tasks VALUES(1, 1, 'sql', '', NULL, 'created', NULL, NULL, '{TIME}', '{TIME}')",
    "UPDATE OR REPLACE tasks SET id = 1 WHERE id = 2", "UPDATE tasks SET title = 'sql'", "UPDATE tasks SET status = 'running' WHERE status = 'assigned'",
    "DELETE FROM tasks",
    f"INSERT INTO events(task_id, at, from_status, to_status, note) VALUES(1, '{TIME}', 'created', 'assigned', '')",
    f"INSERT OR REPLACE INTO events VALUES(1, 1, '{TIME}', NULL, 'created', 'sql')", "UPDATE events SET note = 'sql'", "DELETE FROM events",
)
NEW_TABLES = (
    f"INSERT INTO operations(token, kind, subject, state) VALUES('{'f' * 32}', 'project', 'sql', 'intent')",
    f"INSERT OR REPLACE INTO operations(id, token, kind, subject, state) VALUES(1, '{'f' * 32}', 'project', 'sql', 'intent')",
    "UPDATE operations SET state = 'abandoned' WHERE state = 'intent'", "UPDATE operations SET acknowledged = 1",
    "UPDATE operations SET subject = 'sql'", "DELETE FROM operations",
    "INSERT INTO baseline VALUES(1, 0, 0, 0)", "INSERT OR REPLACE INTO baseline VALUES(1, 0, 0, 0)",
    "UPDATE baseline SET projects = 99", "DELETE FROM baseline",
)


OLDER = ("t1", "t2", "t3", "c2t2")  # c2t1 cannot open what the others have made, and its own files are never migrated


class LegacyTest(OperationCase):
    old = MigrationTest.old

    def old_version(self, version: str) -> None:
        old_image(self, 2 if version.startswith("c2") else 1)

    def window(self, version: str, *options: str) -> subprocess.Popen:
        child = subprocess.Popen([sys.executable, "-B", "-X", "utf8", "-c", CHILD, str(self.path), *options],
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

    def test_older_windows_can_write_before_the_migration(self):
        """B1. The attempts do work as long as they may, so the later refusals mean something."""
        for version in OLDER:
            with self.subTest(version):
                self.old_version(version)
                child = self.window(version)
                answers = self.ask(child, 0, ())
                refused = {name for name, answer in answers.items() if "NoneType" in answer}  # no such task any more
                if version == "c2t2":
                    refused = {"fail"}  # a simulation of an earlier run: this window does not owe its outcome
                self.assertEqual({name for name, answer in answers.items() if answer != "written"}, refused, answers)
                expected = ["project", "task", "assign", "start", "complete"]
                expected += ["intent", "fence", "acknowledge"] if version == "c2t2" else []
                self.assertEqual([answers[name] for name in expected], ["written"] * len(expected))
                child.communicate()

    def test_window_of_an_older_version_cannot_write_after_the_migration(self):
        """B2 to B5 and B8."""
        for version in OLDER:
            self.check_after_migration(version)

    def test_database_alone_stops_a_window_that_does_not_look_at_the_version(self):
        """B6. T3 and cycle 2 T2 without their own checks. T1 and T2 never had any."""
        for version in ("t3", "c2t2"):
            self.check_after_migration(version, "careless")

    def test_older_versions_cannot_open_the_new_one(self):
        """B9."""
        self.old_version("c2t2")
        migrate_database(self.path)
        before = self.files()
        for version in (*OLDER, "c2t1"):
            with self.subTest(version):
                child = subprocess.run([sys.executable, "-B", "-X", "utf8", "-c", CHILD, str(self.path)],
                                       cwd=LEGACY / version, capture_output=True, text=True, encoding="utf-8", timeout=60)
                self.assertNotEqual(child.returncode, 0)
                self.assertRegex(child.stderr, "верси")
                self.assertEqual(self.files(), before)

    def check_after_migration(self, version: str, *options: str) -> None:
        self.old_version(version)
        child = self.window(version, *options)
        self.assertIs(migrate_database(self.path).outcome, Outcome.SUCCESS)
        self.open()
        store, sql, turn = self.store, OLD_TABLES + NEW_TABLES, iter(range(1, 99))
        # These look at the version before each transaction by themselves
        careful = version in ("t3", "c2t2") and not options
        missing = "no such function: atm_row" if version == "c2t2" else "no such function: atm_(writer|row)"

        def attack(state: str, applying: bool = False, sql: tuple[str, ...] = sql) -> None:
            with self.subTest(version, state=state, options=options):
                before, rows = self.path.read_bytes(), self.dump(store)
                answers = self.ask(child, next(turn), sql)
                self.assertEqual(len(answers), len(sql) + (10 if version == "c2t2" else 7))
                self.assertEqual({name: answer for name, answer in answers.items() if answer == "written"}, {})
                self.assertEqual(self.path.read_bytes(), before)
                self.assertEqual(self.dump(store), rows)
                if not applying:
                    for name in ("project", "task", "assign") if not careful else ():
                        # With its checks switched off, cycle 2 may meet an open intent before it gets that far
                        self.assertRegex(answers[name], missing + ("|незавершённая операция" if options else ""))
                    for name in sql:  # raw statements of the same connection: whatever the program itself would check
                        if name.startswith(("INSERT", "UPDATE")) and "baseline" not in name:
                            self.assertRegex(answers[name], "no such function: atm_(writer|row)")
                        else:  # a deletion, or the baseline: its own triggers refuse it for everybody
                            self.assertRegex(answers[name], "no such function|IntegrityError")
                    store.snapshot()

        nothing = "operations" not in content(self.path) or not content(self.path)["operations"]
        attack("just migrated", sql=tuple(each for each in sql if not nothing or each != "DELETE FROM operations"))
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
        for number in range(33):  # about 100 transactions
            store.create_task(1, f"Ещё {number}", "")
            see(store)
        attack("after many writes")
        store.create_project("Новый")
        store.snapshot()
        child.communicate()
        self.assertEqual(store._db.execute("SELECT count(*) FROM projects WHERE name LIKE 'Late%' OR name LIKE 'sql%'"
                                           ).fetchone()[0], 0)

    def test_window_of_cycle_2_that_is_in_the_middle_of_something(self):
        """B7. It stops at a place, the migration runs, and then it goes on."""
        code = CHILD[:CHILD.index("def find(status)")] + r'''
place = sys.argv[2]
def wait():
    print("ready", flush=True)
    sys.stdin.readline()
def before(name, number=1):
    real, calls = getattr(store, name), []
    def paused(*args, **options):
        calls.append(1)
        if len(calls) == number: wait()
        return real(*args, **options)
    setattr(store, name, paused)
class Slow:
    commits = 0
    def __getattr__(self, name): return getattr(db, name)
    def execute(self, sql, *values):
        if sql == "COMMIT":
            self.commits += 1
            if self.commits == 2: wait()
        return db.execute(sql, *values)
if place == "commit": store._db = Slow()
elif place != "outcome": before({"intent": "_intend", "change": "_apply", "write": "_add_event"}[place])
try:
    if place == "outcome":
        task = db.execute("SELECT id FROM tasks WHERE status = 'assigned' ORDER BY id").fetchone()[0]
        store.change(task, Status.RUNNING, "late")
        wait()
        store.change(task, Status.COMPLETED, "late", result=SIMULATED)
    else: store.create_task(1, "Late", "")
    print(json.dumps("written"), flush=True)
except Exception as error: print(json.dumps(f"{type(error).__name__}: {error}"), flush=True)
'''
        for place, waits, opened in (("intent", False, 0), ("change", False, 1), ("outcome", False, 1),
                                     ("write", True, 0), ("commit", True, 0)):
            with self.subTest(place):
                self.old_version("c2t2")
                child = subprocess.Popen([sys.executable, "-B", "-X", "utf8", "-c", code, str(self.path), place],
                                         cwd=LEGACY / "c2t2", text=True, encoding="utf-8", stdin=subprocess.PIPE,
                                         stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                self.addCleanup(lambda child=child: (child.kill(), child.communicate()))
                child.stdout.readline()
                self.assertEqual(child.stdout.readline(), "ready\n", "" if child.poll() is None else child.stderr.read())
                if waits:  # it has the write lock, so its own change comes first
                    image = self.path.read_bytes()
                    with self.assertRaises((NeedsRecovery, ValueError, sqlite3.OperationalError)):
                        migrate_database(self.path)
                    self.assertEqual((self.path.read_bytes(), old_copies(self.path)), (image, []))
                else:
                    before = content(self.path)
                    self.assertIs(migrate_database(self.path).outcome, Outcome.SUCCESS)
                    self.assertEqual(content(self.path), before)
                child.stdin.write("\n")
                child.stdin.flush()
                answer = json.loads(child.stdout.readline())
                child.communicate(timeout=60)
                self.assertEqual(answer == "written", waits, answer)
                if waits:
                    self.assertIs(migrate_database(self.path).outcome, Outcome.SUCCESS)
                else:
                    self.assertEqual(content(self.path), before)
                self.assertEqual(self.rows("SELECT count(*) FROM tasks WHERE title = 'Late'"), [(int(waits),)])
                self.open()
                found = [each for each in self.store.snapshot().operations if not each.settled]
                self.assertEqual(len(found), opened)
                for each in found:
                    self.store.adopt(each)
                self.store.settle()
                if not waits:
                    self.store.create_task(1, "Late", "")
                self.assertEqual(self.rows("SELECT count(*) FROM tasks WHERE title = 'Late'"), [(1,)])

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
        see(self.store)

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
                    self.execute(token, announced, sql)
            finally:
                db.execute("ROLLBACK")
            self.assertEqual(LegacyTest.dump(self.store), before)

    def execute(self, token: str, announced: tuple | None, sql: str) -> sqlite3.Cursor:
        """Only atm_writer is tried here, so the second check accepts everything. ContractTest is about that one."""
        self.store._announced = (token, announced) if announced else None
        self.store._db.create_function("atm_row", -1, lambda *row: 1)
        try:
            return self.store._db.execute(sql)
        finally:
            self.store._announced = None
            self.store._db.create_function("atm_row", -1, self.store._compare)

    def allowed(self, token: str, announced: tuple, sql: str) -> None:
        self.store._db.execute("BEGIN IMMEDIATE")
        self.assertEqual(self.execute(token, announced, sql).rowcount, 1)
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
            other.create_function("atm_row", -1, lambda *row: 1)
            with self.subTest(answer=answer), self.assertRaises(sqlite3.IntegrityError):
                other.execute(self.PROJECT[1])
            other.close()

    def test_untrusted_schema_stops_writing_and_not_reading(self):
        self.store._db.execute("PRAGMA trusted_schema = OFF")
        with self.assertRaisesRegex(sqlite3.OperationalError, "atm_(writer|row)"):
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

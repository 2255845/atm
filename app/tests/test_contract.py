"""What a write is made of: the phases of an operation (R2-01) and every column of every row (R2-05).

The expected rows are written down here by hand and are not taken from the code that writes them.
"""
import sqlite3
import unittest
from unittest import mock

from atm_app import store as storage
from atm_app.model import SIMULATED, Kind, Operation, Phase, State, Status
from atm_app.store import SCHEMA, DamagedDatabase, OpenOperation, Store

from .test_operations import Faulty, OperationCase, see

# Statements of each action: the intent, then the change. A simulation goes on with its outcome
STATEMENTS = {"project": 3, "task": 4, "assign": 4, "run": 8, "failed run": 8, "stopped run": 8, "interrupt": 4}
START = 5  # statements of a simulation up to the end of its start
TABLES = ("projects", "tasks", "events", "operations")


class Step(Faulty):
    """Fails once before or after one INSERT or UPDATE, counted from 1. ROLLBACK can be made to fail as well."""

    def __init__(self, db: sqlite3.Connection, number: int, place: str, stuck: bool = False) -> None:
        super().__init__(db, {})
        self.number, self.place, self.stuck, self.count = number, place, stuck, 0

    def execute(self, sql, *values):
        if sql == "ROLLBACK" and self.stuck:
            raise sqlite3.OperationalError("rollback failed")
        if not sql.startswith(("INSERT", "UPDATE")):
            return self.db.execute(sql, *values)
        self.count += 1
        if self.count != self.number:
            return self.db.execute(sql, *values)
        if self.place == "after":
            self.db.execute(sql, *values)
        raise sqlite3.OperationalError("statement failed")


class PhaseTest(OperationCase):
    def rejected(self, action: str) -> None:
        with self.assertRaises((sqlite3.OperationalError, KeyboardInterrupt)):
            self.perform(self.store, action)

    def each(self, body) -> None:
        for action, statements in STATEMENTS.items():
            for number in range(1, statements + 1):
                for place in ("before", "after"):
                    with self.subTest(action, statement=number, place=place):
                        self.prepare(action)
                        body(action, number, place)

    def last(self, action: str, number: int) -> int:
        """The last COMMIT that has worked."""
        return 0 if number == 1 else 2 if "run" in action and number > START else 1

    def open_one(self) -> Operation:
        """The operation that the failed statement belongs to."""
        return next(each for each in self.store.recent.values() if not each.settled)

    def test_error_at_every_statement(self):
        def body(action: str, number: int, place: str) -> None:
            before, real = self.counts(), self.store._db
            self.store._db = Step(real, number, place)
            with mock.patch.object(self.store, "settle", side_effect=sqlite3.OperationalError("still broken")):
                self.rejected(action)
            each = self.open_one()
            self.assertEqual((each.state, each.phase),
                             (None, Phase.REQUESTED) if number == 1 else (State.INTENT, Phase.UNDONE))
            self.assertFalse(real.in_transaction)
            self.store._db = real
            last = self.last(action, number)
            if last < 2:  # the outcome would have been recorded with the start, so it never was
                self.assertNotIn(Kind.OUTCOME, {each.kind for each in self.store.recent.values()})
            self.store.settle()
            self.check(action, before, last)
            self.assertEqual({each.phase for each in self.store.recent.values()}, {None})
            if last < 2:
                self.assertNotIn(Kind.OUTCOME, {each.kind for each in self.store.recent.values()})
                self.perform(self.store, action) if action != "stopped run" else self.rejected_run()
                self.assertEqual(tuple(b - a for a, b in zip(before, self.counts())),
                                 self.expected(action, self.ACTIONS[action])[0])

        self.each(body)

    def rejected_run(self) -> None:
        self.assertRaises(KeyboardInterrupt, self.perform, self.store, "stopped run")

    def test_error_at_every_statement_that_cannot_be_rolled_back(self):
        def body(action: str, number: int, place: str) -> None:
            before, real = self.counts(), self.store._db
            self.store._db = Step(real, number, place, True)
            self.rejected(action)
            self.assertTrue(real.in_transaction)
            each = self.open_one()
            self.assertEqual((each.state, each.phase),
                             (None, Phase.REQUESTED) if number == 1 else (State.INTENT, Phase.STARTED))
            recent = dict(self.store.recent)
            for _ in range(2):  # neither the fence nor anything else may claim to know more
                self.assertRaises(OpenOperation, self.store.settle)
                self.assertRaises(OpenOperation, self.store.snapshot)
                self.assertRaises(OpenOperation, self.store.create_project, "Другой")
                # R1-07: this connection still shows rows that are not saved, so it must not show any
                for read in (self.store.projects, lambda: self.store.tasks(1), lambda: self.store.task(1),
                             lambda: self.store.events(1)):
                    self.assertRaises(OpenOperation, read)
                self.assertEqual(self.store.recent, recent)
            self.store.close()
            self.restart()  # the database gives the answer
            last = self.last(action, number)
            shown = [each for each in self.store.snapshot().operations if not each.settled]
            self.assertEqual(len(shown), int(last > 0))
            for each in shown:
                self.assertEqual((each.state, each.phase), (State.INTENT, None))
                self.store.adopt(each)
            self.store.settle()
            self.check(action, before, last)

        self.each(body)

    def test_error_before_the_first_statement_of_the_change(self):
        for action in STATEMENTS:
            with self.subTest(action):
                self.prepare(action)
                before, check, calls = self.counts(), storage.check_database, []

                def failing(db):
                    calls.append(1)
                    if len(calls) == 2:  # 1 belongs to the intent
                        raise sqlite3.OperationalError("cannot read")
                    check(db)

                with mock.patch.object(storage, "check_database", failing), \
                        mock.patch.object(self.store, "settle", side_effect=sqlite3.OperationalError("still broken")):
                    self.rejected(action)
                each = self.open_one()
                self.assertEqual((each.state, each.phase), (State.INTENT, Phase.RECORDED))
                self.store.settle()
                self.check(action, before, 1)

    def test_rejected_request_has_no_operation(self):
        self.prepare("task")
        for call in (lambda: self.store.create_project(" "), lambda: self.store.create_task(1, "", ""),
                     lambda: self.store.create_task(9, "x", "")):
            with self.assertRaises(Exception):
                call()
            self.assertEqual(self.states(), [])
            self.assertEqual([each for each in self.store.recent.values() if not each.settled], [])

    def test_unknown_start_with_a_broken_fence(self):
        """The outcome depends on the same COMMIT, so it is as unknown as the start."""
        for fault in ("saved", "lost"):
            with self.subTest(fault):
                self.prepare("run")
                real = self.store._db
                self.store._db = Faulty(real, {2: fault, 3: "lost"})
                self.rejected("run")
                self.store._db = real
                self.assertEqual([(each.kind, each.state, each.phase) for each in self.store.recent.values()],
                                 [(Kind.START, None, Phase.COMMITTING), (Kind.OUTCOME, None, Phase.REQUESTED)])
                self.store.settle()
                self.assertEqual([(each.kind, each.state) for each in self.store.recent.values()],
                                 [(Kind.START, State.APPLIED), (Kind.OUTCOME, State.ABANDONED)] if fault == "saved"
                                 else [(Kind.START, State.ABANDONED)])
                see(self.store)
                self.assertEqual((self.store.recent, self.states()), ({}, []))

    def test_transaction_that_sqlite_has_ended_by_itself(self):
        """Some errors make SQLite undo everything. ROLLBACK is not needed then, and would fail."""
        self.prepare("task")
        real = self.store._db

        class Ended(Step):
            def execute(self, sql, *values):
                try:
                    return super().execute(sql, *values)
                except sqlite3.OperationalError:
                    self.db.execute("ROLLBACK")
                    raise

        self.store._db = Ended(real, 3, "after")
        with mock.patch.object(self.store, "settle", side_effect=sqlite3.OperationalError("still broken")):
            self.rejected("task")
        self.assertEqual((self.open_one().state, self.open_one().phase), (State.INTENT, Phase.UNDONE))

    def test_process_that_dies_at_every_statement(self):
        code = ("from tests.test_contract import Step\n"
                "class Dying(Step):\n"
                "    def execute(self, sql, *values):\n"
                "        try: return super().execute(sql, *values)\n"
                "        except sqlite3.OperationalError: os._exit(7)\n"
                "store = Store(Path(sys.argv[1]))\n"
                "store._db = Dying(store._db, int(sys.argv[3]), sys.argv[4])\n"
                "OperationCase.perform(store, sys.argv[2])")

        def body(action: str, number: int, place: str) -> None:
            before = self.counts()
            self.store.close()
            child = self.child(code, self.path, action, number, place)
            self.assertEqual((child.communicate(timeout=60)[1], child.returncode), ("", 7))
            self.restart()
            for each in self.store.snapshot().operations:
                if not each.settled:
                    self.store.adopt(each)
            self.store.settle()
            self.check(action, before, self.last(action, number))

        self.each(body)


class Changed(Faulty):
    """One statement gets another value in one column than the store has announced."""

    def __init__(self, db: sqlite3.Connection, number: int, change) -> None:
        super().__init__(db, {})
        self.number, self.change, self.count = number, change, 0

    def execute(self, sql, *values):
        if sql.startswith(("INSERT", "UPDATE")):
            self.count += 1
            if self.count == self.number:
                return self.change(self.db, sql, *values)
        return self.db.execute(sql, *values)


COLUMNS = {  # every column, and a value that no operation in these tests writes
    "projects": {"id": 77, "name": "Другой", "created_at": "2025-01-01T00:00:00.000000+00:00"},
    "tasks": {"id": 77, "project_id": 2, "title": "Другая", "description": "другое", "assignee": "x",
              "status": "failed", "result": f"{SIMULATED} другое", "error": "другое",
              "created_at": "2025-01-01T00:00:00.000000+00:00", "updated_at": "2025-01-01T00:00:00.000000+00:00"},
    "events": {"id": 77, "task_id": 2, "at": "2025-01-01T00:00:00.000000+00:00", "from_status": "interrupted",
               "to_status": "interrupted", "note": "другое"},
    "operations": {"id": 77, "token": "f" * 32, "kind": "interrupt", "subject": "другое", "state": "abandoned",
                   "project_id": 2, "task_id": 2, "event_id": 1, "acknowledged": 1},
}


OTHERWISE = {("events", "task_id"): 1, ("operations", "project_id"): 1, ("operations", "task_id"): 1,
             ("tasks", "project_id"): 1, ("tasks", "status"): "completed", ("events", "to_status"): "completed",
             ("operations", "kind"): "assign", ("operations", "state"): "applied", ("operations", "event_id"): 2}


class ContractTest(OperationCase):
    def prepare(self, action: str) -> int:
        task = super().prepare(action)
        self.store.create_project("Второй")
        self.store.create_task(2, "Чужая", "")  # so that wrong references lead to records that exist
        see(self.store)
        return task

    def tables(self) -> dict[str, list]:
        return {table: self.rows(f"SELECT * FROM {table} ORDER BY id") for table in TABLES}

    def test_every_column_of_the_ordinary_flow(self):
        self.fresh()
        self.path = self.folder / "atm.db"
        self.open()
        times = [f"2026-01-01T00:00:0{number}.000000+00:00" for number in range(8)]
        tokens = [f"{number:032x}" for number in range(1, 9)]
        with mock.patch.object(storage, "now", side_effect=times), \
                mock.patch.object(storage.secrets, "token_hex", side_effect=tokens):
            self.store.create_project("П")                                                       # time 0, token 1
            self.store.create_task(1, "Первая", "текст")                                         # time 1, token 2
            self.store.create_task(1, "Вторая", "")                                              # time 2, token 3
            self.store.change(1, Status.ASSIGNED, "Назначено", assignee="claude")                # time 3, token 4
            self.store.change(1, Status.RUNNING, "Начато")                                       # time 4, tokens 5 6
            done = self.store.change(1, Status.COMPLETED, "Готово", result=f"{SIMULATED} x")     # time 5
            self.store.change(2, Status.ASSIGNED, "Назначено", assignee="claude")                # time 6, token 7
        simulated = f"{SIMULATED} x"
        self.assertEqual(self.tables(), {
            "projects": [(1, "П", times[0])],
            "tasks": [(1, 1, "Первая", "текст", "claude", "completed", simulated, None, times[1], times[5]),
                      (2, 1, "Вторая", "", "claude", "assigned", None, None, times[2], times[6])],
            "events": [(1, 1, times[1], None, "created", "Задача создана"),
                       (2, 2, times[2], None, "created", "Задача создана"),
                       (3, 1, times[3], "created", "assigned", "Назначено"),
                       (4, 1, times[4], "assigned", "running", "Начато"),
                       (5, 1, times[5], "running", "completed", "Готово"),
                       (6, 2, times[6], "created", "assigned", "Назначено")],
            "operations": [(1, tokens[0], "project", "П", "applied", 1, None, None, 0),
                           (2, tokens[1], "task", "Первая", "applied", 1, 1, 1, 0),
                           (3, tokens[2], "task", "Вторая", "applied", 1, 2, 2, 0),
                           (4, tokens[3], "assign", "Первая", "applied", 1, 1, 3, 0),
                           (5, tokens[4], "start", "Первая", "applied", 1, 1, 4, 0),
                           (6, tokens[5], "outcome", "Первая", "applied", 1, 1, 5, 0),
                           (7, tokens[6], "assign", "Вторая", "applied", 1, 2, 6, 0)]})
        self.assertEqual((done.result, done.error, done.assignee, done.updated_at), (simulated, None, "claude", times[5]))
        before = self.tables()
        see(self.store)
        after = self.tables()
        self.assertEqual(after.pop("operations"), [(*row[:-1], 1) for row in before.pop("operations")])
        self.assertEqual(after, before)

    def test_other_endings_and_the_fence(self):
        """failed, interrupted with the token of the outcome, interrupted by hand, and abandoned."""
        self.fresh()
        self.path = self.folder / "atm.db"
        self.open()
        self.store.create_project("П")
        for number, (to, fields) in enumerate(((Status.FAILED, {"error": "сбой"}), (Status.INTERRUPTED, {}),
                                               (None, {})), 1):
            self.store.create_task(1, f"Задача {number}", "")
            self.store.change(number, Status.ASSIGNED, "Назначено", assignee="claude")
            self.store.change(number, Status.RUNNING, "Начато")
            if to:
                self.store.change(number, to, "Итог", **fields)
        self.store.settle()  # the outcome that the third one still owes
        self.store.change(3, Status.INTERRUPTED, "Вручную")
        tables = self.tables()
        self.assertEqual([row[4:8] for row in tables["tasks"]], [
            ("claude", "failed", None, "сбой"), ("claude", "interrupted", None, None), ("claude", "interrupted", None, None)])
        for task, (number, note) in zip(tables["tasks"], ((4, "Итог"), (8, "Итог"), (12, "Вручную"))):
            self.assertEqual(tables["events"][number - 1], (number, task[0], task[9], "running", task[5], note))
        self.assertEqual([(row[0], row[2], *row[4:]) for row in tables["operations"]][-6:], [
            (9, "outcome", "applied", 1, 2, 8, 0), (10, "task", "applied", 1, 3, 9, 0), (11, "assign", "applied", 1, 3, 10, 0),
            (12, "start", "applied", 1, 3, 11, 0), (13, "outcome", "abandoned", 1, 3, None, 0),
            (14, "interrupt", "applied", 1, 3, 12, 0)])

    def test_every_column_of_every_statement_is_compared(self):
        """R2-05: a wrong value that the store has not announced is refused, whichever column it is in."""
        by_row = set()
        for action, statements in STATEMENTS.items():
            if action == "stopped run":
                continue  # the same statements as a failed one, with other values
            for number in range(1, statements + 1):
                for position in range(10):
                    with self.subTest(action, statement=number, column=position):
                        name = self.tamper(action, number, position, by_row)
                    if not name:
                        break
        # These have no other rule that could refuse them, so the comparison of the rows is what does it
        self.assertEqual(set(), {("projects", "created_at"), ("tasks", "created_at"), ("tasks", "updated_at"),
                              ("tasks", "assignee"), ("tasks", "result"), ("tasks", "error"), ("events", "at"),
                              ("events", "note"), ("events", "id"), ("projects", "id"), ("tasks", "id"),
                              ("operations", "id")} - by_row)

    def tamper(self, action: str, number: int, position: int, by_row: set) -> str:
        self.prepare(action)
        before, real, found = self.tables(), self.store._db, []

        def change(db, sql, values):
            table = sql.split()[2 if sql.startswith("INSERT") else 1].split("(")[0]
            names = list(COLUMNS[table])
            if position >= len(names):
                return db.execute(sql, values)
            names = names if sql.startswith("INSERT") else names[1:] + names[:1]
            name = names[position]
            values = [*values]
            other = COLUMNS[table][name]
            values[position] = OTHERWISE[table, name] if values[position] == other else other
            found.append((table, name))
            return db.execute(sql, values)

        self.store._db = Changed(real, number, change)
        try:
            self.perform(self.store, action)
            error = None
        except Exception as caught:
            error = caught
        self.store._db = real
        if not found:
            self.assertIsNone(error)
            return ""
        self.assertIsNotNone(error, f"{found} was written")
        if "not the announced row" in str(error):
            by_row.add(found[0])
        self.store.settle()
        after = self.tables()
        last = 0 if number == 1 else 2 if "run" in action and number > START else 1
        if last < 2:
            self.assertEqual([after[table] for table in TABLES[:3]], [before[table] for table in TABLES[:3]])
        self.assertEqual([row[4] for row in after["operations"][len(before["operations"]):]],
                         [[], ["abandoned"], ["applied", "abandoned"]][last])
        self.store.snapshot()
        return found[0][1]

    def test_type_of_a_value_counts(self):
        change = storage.Change("projects", None, (1, "1", "x"))
        for row, good in (((1, "1", "x"), 1), (("1", "1", "x"), 0), ((1, 1, "x"), 0), ((1, "1"), 0), ((1, "1", "x", None), 0),
                          ((1, b"1", "x"), 0), ((1.0, "1", "x"), 0), ((True, "1", "x"), 0)):
            self.store._expected = change
            self.assertEqual(self.store._compare("projects", *row), good)
            self.assertEqual(self.store._compare("projects", 1, "1", "x"), 0)  # an announcement is good for one row
        self.store._expected = change
        self.assertEqual(self.store._compare("tasks", 1, "1", "x"), 0)

    def test_missing_or_additional_rows_are_refused(self):
        def swallowed(db, sql, values):
            return db.execute("SELECT 1")

        def doubled(db, sql, values):
            db.execute(sql, values)
            return db.execute(sql, values)

        def beside(db, sql, values):  # something that the triggers do not see
            db.execute("CREATE TEMP TABLE IF NOT EXISTS other(x)")
            db.execute("INSERT INTO other VALUES(1)")
            return db.execute(sql, values)

        for name, change in (("swallowed", swallowed), ("doubled", doubled), ("beside", beside)):
            for action, statements in STATEMENTS.items():
                if action == "stopped run":
                    continue
                for number in range(1, statements + 1):
                    with self.subTest(name, action=action, statement=number):
                        self.prepare(action)
                        before, real = self.counts(), self.store._db
                        self.store._db = Changed(real, number, change)
                        with self.assertRaises((RuntimeError, sqlite3.Error)):
                            self.perform(self.store, action)
                        self.store._db = real
                        self.store.settle()
                        added = (0, 0, 1) if "run" in action and number > START else (0, 0, 0)
                        self.assertEqual(tuple(b - a for a, b in zip(before, self.counts())), added)
                        self.store.snapshot()

    def test_change_that_leaves_out_its_event_is_refused(self):
        self.prepare("task")
        before = self.counts()
        with mock.patch.object(self.store, "_add_event", return_value=1), \
                self.assertRaisesRegex((RuntimeError, sqlite3.IntegrityError), "не те строки|an operation ends once"):
            self.perform(self.store, "task")
        self.assertEqual(self.counts(), before)

    def test_start_that_leaves_out_the_outcome_is_refused(self):
        self.prepare("run")
        before, request, calls = self.counts(), self.store._request, []

        def skipping(operation):
            calls.append(1)
            if len(calls) == 1:  # the start itself
                return request(operation)
            self.store.recent[operation.token] = operation
            self.store._pending.append(operation.token)

        with mock.patch.object(self.store, "_request", skipping), self.assertRaisesRegex(RuntimeError, "не те строки"):
            self.perform(self.store, "run")
        self.assertEqual(self.counts(), before)
        self.store.snapshot()

    def test_fields_must_fit_the_new_status(self):
        self.prepare("assign")
        rows = self.tables()
        for to, fields in ((Status.ASSIGNED, {}), (Status.ASSIGNED, {"assignee": "x", "error": "y"}),
                           (Status.RUNNING, {"assignee": "x"}), (Status.COMPLETED, {"result": SIMULATED, "error": "x"}),
                           (Status.COMPLETED, {"error": "x"}), (Status.FAILED, {"result": SIMULATED}),
                           (Status.INTERRUPTED, {"error": "x"})):
            with self.subTest(to, fields=fields), self.assertRaisesRegex(ValueError, "переданы не те поля"):
                self.store.change(1, to, "test", **fields)
        self.assertEqual((self.tables(), self.store.recent), (rows, {}))

    def test_missing_trigger_stops_every_window(self):
        names = [sql.split()[2] for sql in SCHEMA if "atm_row(" in sql]
        self.assertEqual(sorted(names), sorted(f"{table}_{action}_row" for table in TABLES
                                               for action in ("insert", "update")))
        for name in names:
            with self.subTest(name):
                self.prepare("task")
                self.raw(f"DROP TRIGGER {name}")
                before = self.path.read_bytes()
                for call in (lambda: self.perform(self.store, "task"), self.store.snapshot, lambda: Store(self.path)):
                    with self.assertRaisesRegex(DamagedDatabase, "структура"):
                        call()
                self.assertEqual(self.path.read_bytes(), before)

    def test_database_passes_every_column(self):
        """The names are written down here, so a column that is forgotten in the store is found."""
        db = sqlite3.connect(self.path)
        for table, columns in COLUMNS.items():
            self.assertEqual([row[1] for row in db.execute(f"PRAGMA table_info({table})")], list(columns))
            for action, rows in (("insert", ("NEW",)), ("update", ("OLD", "NEW"))):
                (sql,) = db.execute("SELECT sql FROM sqlite_master WHERE name = ?", (f"{table}_{action}_row",)).fetchone()
                arguments = sql[sql.index("atm_row(") + 8:sql.index(") IS NOT 1")].split(", ")
                self.assertEqual(arguments, [f"'{table}'", *(f"{row}.{name}" for row in rows for name in columns)])
        db.close()


del OperationCase  # imported for its fixture only


if __name__ == "__main__":
    unittest.main()

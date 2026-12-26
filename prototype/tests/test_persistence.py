import sqlite3

from atm_proto.models import PauseReason, Status
from atm_proto.store import Store

from .support import StoreCase


class PersistenceTest(StoreCase):
    def raw(self, sql: str) -> None:
        self.store._db.execute(sql)

    def test_reopen_restores_tasks_and_history(self):
        done, waiting = self.new_task(), self.new_task()
        self.orchestrator().dispatch(done)
        tasks, history = self.store.tasks(), self.store.events(done)
        self.reopen()
        self.assertEqual(self.store.tasks(), tasks)
        self.assertEqual(self.store.events(done), history)
        self.assertIs(self.store.get_task(waiting).status, Status.QUEUED)

    def test_failed_event_write_undoes_the_status_change(self):
        task_id = self.new_task()
        before = self.store.get_task(task_id)
        self.raw("CREATE TEMP TRIGGER refuse BEFORE INSERT ON main.events BEGIN SELECT RAISE(ABORT, 'refused'); END")
        with self.assertRaisesRegex(sqlite3.IntegrityError, "refused"):
            self.store._start(task_id, {})
        with self.assertRaisesRegex(sqlite3.IntegrityError, "refused"):
            self.new_task()
        self.reopen()
        self.assertEqual(self.store.tasks(), [before])
        self.assertEqual(self.path_of(task_id), ["queued"])

    def test_events_are_append_only(self):
        task_id = self.new_task()
        history = self.store.events(task_id)
        for sql in ("UPDATE events SET to_status = 'completed'", "DELETE FROM events",
                    "INSERT OR REPLACE INTO events SELECT id, task_id, at, from_status, 'completed', details FROM events"):
            with self.subTest(sql=sql), self.assertRaisesRegex(sqlite3.IntegrityError, "append-only"):
                self.raw(sql)
        self.assertEqual(self.store.events(task_id), history)

    def test_database_refuses_completion_without_a_result(self):
        self.new_task()
        with self.assertRaises(sqlite3.IntegrityError):
            self.raw("UPDATE tasks SET status = 'completed'")

    def test_another_database_is_refused_and_left_alone(self):
        other = self.path.with_name("other.db")
        db = sqlite3.connect(other)
        db.execute("CREATE TABLE theirs(x)")
        db.close()
        before = other.read_bytes()
        with self.assertRaisesRegex(ValueError, "not an ATM prototype database"):
            Store(other)
        self.assertEqual(other.read_bytes(), before)

    def test_missing_folder_is_not_created(self):
        with self.assertRaises(sqlite3.OperationalError):
            Store(self.path.parent / "missing" / "atm.db")
        self.assertFalse((self.path.parent / "missing").exists())

    def test_unknown_task(self):
        with self.assertRaises(KeyError):
            self.store.cancel("missing")

    def test_pause_reason_cannot_disagree_with_its_event(self):
        task_id = self.new_task()
        for reason in ("INTERRUPTED", "OWNER"):
            with self.assertRaisesRegex(ValueError, "reserved"):
                self.store.pause(task_id, PauseReason.OWNER, {"reason": reason})
        self.assertEqual(self.path_of(task_id), ["queued"])
        self.store.pause(task_id, PauseReason.OWNER, {"note": "kept"})
        self.reopen()
        self.assertIs(self.store.get_task(task_id).pause_reason, PauseReason.OWNER)
        self.assertEqual(self.store.events(task_id)[-1].details, {"reason": "OWNER", "note": "kept"})

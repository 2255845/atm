import os
import sys
from pathlib import Path

from atm_proto.emulators import ClaudeEmulator, CodexEmulator
from atm_proto.models import (Availability, EmulatorResult, InvalidResult, InvalidTransition, MissingEmulator,
                              PauseReason, Role, Status)
from atm_proto.orchestrator import Orchestrator
from atm_proto.store import Store

from .support import Counting, StoreCase, quota

STATUSES = ("queued", "running", "paused", "completed", "failed", "cancelled")
# Written out by hand so that a change in the implementation's own table is noticed
EXPECTED = {
    "queued": "no yes yes no no yes",
    "running": "no no yes yes yes yes",
    "paused": "yes no no no no yes",
    "completed": "no no no no no no",
    "failed": "no no no no no no",
    "cancelled": "no no no no no no",
}
ROUTES = {"queued": (), "running": ("running",), "paused": ("paused",), "completed": ("running", "completed"),
          "failed": ("running", "failed"), "cancelled": ("cancelled",)}
GOOD = EmulatorResult(True, "done")


class LifecycleTest(StoreCase):
    def move(self, task_id: str, target: str):
        """Raw transitions. Only tests may use the underscore methods directly."""
        run = self.store._runs.get(task_id)
        return {
            "queued": lambda: self.store.requeue(task_id),
            "running": lambda: self.store._start(task_id, {}),
            "paused": lambda: self.store.pause(task_id, PauseReason.OWNER),
            "completed": lambda: self.store._finish(task_id, run, GOOD),
            "failed": lambda: self.store._finish(task_id, run, EmulatorResult(False, "broken")),
            "cancelled": lambda: self.store.cancel(task_id),
        }[target]()

    def test_new_task(self):
        task = self.store.create_task("Title", "Text", Role.CODEX)
        self.assertEqual((task.title, task.description, task.role, task.status),
                         ("Title", "Text", Role.CODEX, Status.QUEUED))
        self.assertTrue(task.created_at.endswith("+00:00"))
        with self.assertRaises(ValueError):
            self.store.create_task("  ", "", Role.CLAUDE)

    def test_every_transition(self):
        self.assertEqual({status.value for status in Status}, set(STATUSES))
        for start, row in EXPECTED.items():
            for target, allowed in zip(STATUSES, row.split(), strict=True):
                with self.subTest(start=start, target=target):
                    task_id = self.new_task()
                    for step in ROUTES[start]:
                        self.move(task_id, step)
                    before, history = self.store.get_task(task_id), self.store.events(task_id)
                    self.assertEqual(before.status.value, start)
                    if allowed == "yes":
                        self.move(task_id, target)
                        self.assertEqual(self.store.get_task(task_id).status.value, target)
                        self.assertEqual(len(self.store.events(task_id)), len(history) + 1)
                    else:
                        with self.assertRaisesRegex(InvalidTransition, f"^{start} -> {target}$"):
                            self.move(task_id, target)
                        self.assertEqual(self.store.get_task(task_id), before)
                        self.assertEqual(self.store.events(task_id), history)

    def test_both_emulators_succeed_and_fail(self):
        for kind, role in ((ClaudeEmulator, Role.CLAUDE), (CodexEmulator, Role.CODEX)):
            for succeed, status in ((True, Status.COMPLETED), (False, Status.FAILED)):
                with self.subTest(role=role.value, succeed=succeed):
                    orchestrator = Orchestrator(self.store, [kind(succeed)])
                    orchestrator.set_quota(role, quota(Availability.AVAILABLE))
                    task_id = self.new_task(role)
                    task = orchestrator.dispatch(task_id)
                    self.assertIs(task.status, status)
                    self.assertIn(f"EMULATED {role.value}", task.result if succeed else task.error)
                    self.assertIsNone(task.error if succeed else task.result)
                    self.assertEqual(self.path_of(task_id), ["queued", "running", status.value])

    def test_store_has_no_public_way_to_start_or_finish(self):
        self.assertEqual({name for name in dir(Store) if not name.startswith("_")},
                         {"cancel", "close", "create_task", "events", "get_task", "pause", "requeue", "tasks"})

    def test_blocked_task_cannot_be_finished_by_supplying_a_result(self):
        task_id = self.new_task()
        self.orchestrator(availability=Availability.UNKNOWN).dispatch(task_id)
        with self.assertRaises(InvalidTransition):
            self.store._finish(task_id, 1, GOOD)
        self.assertIs(self.store.get_task(task_id).status, Status.PAUSED)

    def test_only_the_current_run_can_finish(self):
        task_id = self.new_task()
        _, old = self.store._start(task_id, {})
        self.store.pause(task_id, PauseReason.INTERRUPTED)
        self.store.requeue(task_id)
        _, new = self.store._start(task_id, {})
        for run in (old, new + 1, None):
            with self.subTest(run=run), self.assertRaisesRegex(InvalidTransition, "not the current run"):
                self.store._finish(task_id, run, GOOD)
        self.assertIs(self.store._finish(task_id, new, GOOD).status, Status.COMPLETED)

    def test_run_restarted_through_another_connection_is_not_finished_by_the_old_one(self):
        task_id = self.new_task()
        _, old = self.store._start(task_id, {})
        other = Store(self.path)
        self.addCleanup(other.close)
        other.pause(task_id, PauseReason.INTERRUPTED)
        other.requeue(task_id)
        other._start(task_id, {})
        with self.assertRaisesRegex(InvalidTransition, "not the current run"):
            self.store._finish(task_id, old, GOOD)
        self.assertIs(self.store.get_task(task_id).status, Status.RUNNING)

    def test_malformed_results_fail_the_task(self):
        for outcome in (None, "done", True, {"success": True, "text": "done"}, EmulatorResult("false", "failed"),
                        EmulatorResult("true", "done"), EmulatorResult(1, "done"), EmulatorResult(None, "done"),
                        EmulatorResult(True, ""), EmulatorResult(True, " \n"), EmulatorResult(False, ""),
                        EmulatorResult(True, None), EmulatorResult(True, b"done")):
            with self.subTest(outcome=outcome):
                task_id = self.new_task()
                with self.assertRaises(InvalidResult):
                    self.orchestrator(Counting(outcome)).dispatch(task_id)
                self.reopen()
                task = self.store.get_task(task_id)
                self.assertEqual((task.status, task.result), (Status.FAILED, None))
                self.assertIn("InvalidResult", task.error)
                self.assertEqual(self.path_of(task_id), ["queued", "running", "failed"])

    def test_text_that_sqlite_cannot_store_fails_the_task(self):
        for outcome, error in ((EmulatorResult(True, "bad \ud800"), UnicodeEncodeError),
                               (RuntimeError("bad \ud800"), RuntimeError)):
            with self.subTest(error=error.__name__):
                task_id = self.new_task()
                with self.assertRaises(error):
                    self.orchestrator(Counting(outcome)).dispatch(task_id)
                self.assertIs(self.store.get_task(task_id).status, Status.FAILED)

    def test_emulator_error_is_recorded_and_raised(self):
        task_id = self.new_task()
        with self.assertRaisesRegex(RuntimeError, "boom"):
            self.orchestrator(Counting(RuntimeError("boom"))).dispatch(task_id)
        self.assertEqual(self.store.get_task(task_id).error, "RuntimeError: boom")

    def test_interrupted_run_stays_unfinished_until_the_owner_acts(self):
        for reopen in (False, True):
            with self.subTest(reopen=reopen):
                task_id = self.new_task()
                with self.assertRaises(KeyboardInterrupt):
                    self.orchestrator(Counting(KeyboardInterrupt())).dispatch(task_id)
                if reopen:
                    self.reopen()
                self.assertIs(self.store.get_task(task_id).status, Status.RUNNING)
                with self.assertRaisesRegex(InvalidTransition, "not the current run"):
                    self.store._finish(task_id, self.store.events(task_id)[-1].id, GOOD)
                with self.assertRaises(InvalidTransition):
                    self.orchestrator().dispatch(task_id)
                self.assertIs(self.store.get_task(task_id).status, Status.RUNNING)
                self.store.pause(task_id, PauseReason.INTERRUPTED)
                self.store.requeue(task_id)
                self.assertIs(self.orchestrator().dispatch(task_id).status, Status.COMPLETED)
                self.assertEqual(self.path_of(task_id),
                                 ["queued", "running", "paused", "queued", "running", "completed"])

    def test_no_fallback_to_the_other_agent(self):
        task_id = self.new_task(Role.CODEX)
        claude = Counting(GOOD)
        orchestrator = Orchestrator(self.store, [claude])
        for role in Role:
            orchestrator.set_quota(role, quota(Availability.AVAILABLE))
        with self.assertRaisesRegex(MissingEmulator, "codex"):
            orchestrator.dispatch(task_id)
        self.assertEqual(claude.calls, 0)
        self.assertEqual(self.path_of(task_id), ["queued"])

    def test_no_selected_audit_events(self):
        """Observes some Python audit events. It is not a sandbox and does not see every operation."""
        folder, seen, active = self.path.parent.resolve(), [], [True]

        def hook(name, args):
            if not active[0]:
                return
            if name.startswith(("socket.", "subprocess.", "os.system", "os.exec", "os.spawn", "os.startfile",
                                "os.posix_spawn", "_winapi.CreateProcess")):
                seen.append(name)
            elif name == "sqlite3.connect" and folder not in Path(str(args[0])).resolve().parents:
                seen.append((name, args[0]))
            elif name == "open" and args[2] & (os.O_WRONLY | os.O_RDWR):
                seen.append((name, args[0]))

        sys.addaudithook(hook)  # cannot be removed, only switched off
        try:
            self.reopen()
            orchestrator = self.orchestrator()
            orchestrator.set_quota(Role.CODEX, quota(Availability.AVAILABLE))
            for role in Role:
                self.assertIs(orchestrator.dispatch(self.new_task(role)).status, Status.COMPLETED)
        finally:
            active[0] = False
        self.assertEqual(seen, [])

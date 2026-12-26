import os
import sys
from pathlib import Path

from atm_proto.emulators import ClaudeEmulator
from atm_proto.models import TRANSITIONS, EmulatorResult, InvalidTransition, PauseReason, Role, Status
from atm_proto.orchestrator import Orchestrator

from .support import StoreCase

ROUTES = {  # the shortest way to reach each status
    Status.QUEUED: [], Status.RUNNING: ["run"], Status.PAUSED: ["pause"], Status.COMPLETED: ["run", "ok"],
    Status.FAILED: ["run", "bad"], Status.CANCELLED: ["cancel"],
}
OPERATIONS = {"run": Status.RUNNING, "pause": Status.PAUSED, "queue": Status.QUEUED, "ok": Status.COMPLETED,
              "bad": Status.FAILED, "cancel": Status.CANCELLED}


class LifecycleTest(StoreCase):
    def apply(self, operation: str, task_id: str):
        return {
            "run": lambda: self.store.start(task_id, {}),
            "pause": lambda: self.store.pause(task_id, PauseReason.OWNER),
            "queue": lambda: self.store.requeue(task_id),
            "ok": lambda: self.store.finish(task_id, EmulatorResult(True, "done")),
            "bad": lambda: self.store.finish(task_id, EmulatorResult(False, "broken")),
            "cancel": lambda: self.store.cancel(task_id),
        }[operation]()

    def test_new_task(self):
        task = self.store.create_task("Title", "Text", Role.CODEX)
        self.assertEqual((task.title, task.description, task.role, task.status),
                         ("Title", "Text", Role.CODEX, Status.QUEUED))
        self.assertTrue(task.created_at.endswith("+00:00"))
        with self.assertRaises(ValueError):
            self.store.create_task("  ", "", Role.CLAUDE)

    def test_every_transition(self):
        for start, route in ROUTES.items():
            for operation, target in OPERATIONS.items():
                with self.subTest(start=start.value, target=target.value):
                    task_id = self.new_task()
                    for step in route:
                        self.apply(step, task_id)
                    before, history = self.store.get_task(task_id), self.store.events(task_id)
                    self.assertIs(before.status, start)
                    if target in TRANSITIONS[start]:
                        self.assertIs(self.apply(operation, task_id).status, target)
                        self.assertEqual(len(self.store.events(task_id)), len(history) + 1)
                    else:
                        with self.assertRaises(InvalidTransition):
                            self.apply(operation, task_id)
                        self.assertEqual(self.store.get_task(task_id), before)
                        self.assertEqual(self.store.events(task_id), history)

    def test_success(self):
        task_id = self.new_task()
        task = self.orchestrator().dispatch(task_id)
        self.assertIs(task.status, Status.COMPLETED)
        self.assertIn("EMULATED claude", task.result)
        self.assertEqual(self.path_of(task_id), ["queued", "running", "completed"])

    def test_failure_is_never_completed(self):
        task_id = self.new_task()
        task = self.orchestrator(ClaudeEmulator(succeed=False)).dispatch(task_id)
        self.assertIs(task.status, Status.FAILED)
        self.assertIsNone(task.result)
        self.assertIn("failure", task.error)

    def test_emulator_error_is_recorded_and_raised(self):
        class Broken(ClaudeEmulator):
            def run(self, task):
                raise RuntimeError("boom")

        task_id = self.new_task()
        with self.assertRaisesRegex(RuntimeError, "boom"):
            self.orchestrator(Broken()).dispatch(task_id)
        self.assertEqual(self.store.get_task(task_id).error, "RuntimeError: boom")

    def test_interrupted_run_stays_unfinished_until_the_owner_acts(self):
        class Interrupted(ClaudeEmulator):
            def run(self, task):
                raise KeyboardInterrupt

        task_id = self.new_task()
        with self.assertRaises(KeyboardInterrupt):
            self.orchestrator(Interrupted()).dispatch(task_id)
        self.reopen()
        self.assertIs(self.store.get_task(task_id).status, Status.RUNNING)
        with self.assertRaises(InvalidTransition):
            self.orchestrator().dispatch(task_id)
        self.store.pause(task_id, PauseReason.INTERRUPTED)
        self.store.requeue(task_id)
        self.assertIs(self.orchestrator().dispatch(task_id).status, Status.COMPLETED)
        self.assertEqual(self.path_of(task_id), ["queued", "running", "paused", "queued", "running", "completed"])

    def test_no_fallback_to_the_other_agent(self):
        task_id = self.new_task(Role.CODEX)
        with self.assertRaises(KeyError):
            Orchestrator(self.store, [ClaudeEmulator()]).dispatch(task_id)
        self.assertIs(self.store.get_task(task_id).status, Status.QUEUED)

    def test_no_processes_network_or_outside_writes(self):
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
            self.orchestrator().dispatch(self.new_task())
        finally:
            active[0] = False
        self.assertEqual(seen, [])

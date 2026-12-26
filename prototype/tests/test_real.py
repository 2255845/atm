"""Real-launch code with fake programs only: the Python interpreter plays the CLI. No real CLI is ever started."""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from atm_proto import adapters, process, real
from atm_proto.adapters import ClaudeCode, CodexCli, Kind, clean
from atm_proto.controller import Controller
from atm_proto.models import Availability, InvalidTransition, PauseReason, Quota, Role, Status, UnorderedQuota
from atm_proto.real import LaunchBlocked, RealDispatcher, UnsafeSandbox
from atm_proto.store import Store
from atm_proto.validation import validate
from tests.support import NOW, StoreCase

ANSWER = {"type": "result", "subtype": "success", "is_error": False, "result": "done"}
ERROR = {**ANSWER, "is_error": True, "result": "Something broke"}
REJECTED = {"type": "rate_limit_event", "rate_limit_info": {"status": "rejected", "resetsAt": 1893456000}}


def lines(*events: object) -> bytes:
    return "\n".join(json.dumps(event) for event in events).encode()


def printing(*events: object, code: int = 0) -> str:
    return f"import sys; sys.stdout.buffer.write({lines(*events)!r}); sys.exit({code})"


class Fake:
    """Keeps the real adapter's reading of the output, but starts Python with the given code."""
    code = printing(ANSWER)
    unconfined = ""

    def find(self) -> Path | None:
        return Path(sys.executable)

    def arguments(self, sandbox: Path) -> list[str]:
        return ["-I", "-B", "-c", self.code]


class FakeClaude(Fake, ClaudeCode):
    def __init__(self, code: str = Fake.code) -> None:
        self.code = code


class FakeCodex(Fake, CodexCli):
    code = printing({"type": "item.completed", "item": {"type": "agent_message", "text": "reviewed"}},
                    {"type": "turn.completed"})


@unittest.skipUnless(sys.platform == "win32", "real launches are supported on Windows only")
class RealCase(StoreCase):
    def setUp(self) -> None:
        super().setUp()
        self.root = self.path.parent.resolve() / "sandbox"

    def dispatcher(self, *fakes, **options) -> RealDispatcher:
        return RealDispatcher(self.store, fakes or [FakeClaude()], self.root,
                              **{"enabled": True, "timeout": 20, **options})

    def launch(self, code: str = Fake.code, **options):
        """One authorized launch with accepted unknown quota."""
        dispatcher, task = self.dispatcher(FakeClaude(code), **options), self.new_task()
        result = dispatcher.launch(task, dispatcher.authorize(task, Role.CLAUDE, True))
        self.check_file()
        return result

    def check_file(self) -> None:
        """Whatever a real launch wrote must pass the check made when a database is opened."""
        other = Store(self.path)
        try:
            validate(other)
        finally:
            other.close()

    def details(self, task) -> dict[str, object]:
        return self.store.events(task.id)[-1].details


class GateTest(RealCase):
    def blocked(self, dispatcher: RealDispatcher, task: str, authorization, reason: str) -> None:
        before = self.store.events(task)
        with mock.patch.object(real, "run_process", side_effect=AssertionError("a program was started")):
            with self.assertRaisesRegex(LaunchBlocked, reason):
                dispatcher.launch(task, authorization)
        self.assertEqual(self.store.events(task), before)

    def test_disabled_by_default(self):
        dispatcher, task = RealDispatcher(self.store, [FakeClaude()], self.root), self.new_task()
        self.blocked(dispatcher, task, dispatcher.authorize(task, Role.CLAUDE, True), "^real execution is disabled in "
                                                                                      "this version$")

    def test_each_launch_needs_its_own_fresh_permission(self):
        dispatcher, first, second = self.dispatcher(FakeClaude(), FakeCodex()), self.new_task(), self.new_task()
        not_authorized = "owner has not authorized"
        self.blocked(dispatcher, first, None, not_authorized)
        self.blocked(dispatcher, second, dispatcher.authorize(first, Role.CLAUDE, True), not_authorized)
        self.blocked(dispatcher, first, dispatcher.authorize(first, Role.CODEX, True), not_authorized)
        old = dispatcher.authorize(first, Role.CLAUDE, True)
        dispatcher.authorize(first, Role.CLAUDE, True)
        self.blocked(dispatcher, first, old, not_authorized)
        with mock.patch.object(real, "AUTHORIZATION_SECONDS", -1):
            expired = dispatcher.authorize(first, Role.CLAUDE, True)
        self.blocked(dispatcher, first, expired, not_authorized)
        foreign = self.dispatcher().authorize(first, Role.CLAUDE, True)
        self.blocked(dispatcher, first, foreign, not_authorized)
        used = dispatcher.authorize(first, Role.CLAUDE, True)
        self.assertIs(dispatcher.launch(first, used).status, Status.COMPLETED)
        self.blocked(dispatcher, second, used, not_authorized)
        with self.assertRaises(TypeError):
            dispatcher.authorize(first, Role.CLAUDE, "yes")

    def test_blocked_attempt_uses_up_the_permission(self):
        dispatcher, task = self.dispatcher(), self.new_task()
        permission = dispatcher.authorize(task, Role.CLAUDE, False)
        self.blocked(dispatcher, task, permission, "quota is unknown")
        self.blocked(dispatcher, task, permission, "owner has not authorized")

    def test_quota_blocks(self):
        now = datetime.now(timezone.utc)
        future = {"reset_at": now + timedelta(hours=1), "reset_is_reliable": True}
        confirmed = Availability.CONFIRMED_EXHAUSTED
        cases = ((Quota(confirmed, now, "test"), "confirmed_exhausted; Recovery time unknown"),
                 (Quota(confirmed, now, "test", "", **future), "confirmed_exhausted; Reset in 0:"),
                 (Quota(Availability.SUSPECTED_EXHAUSTED, now, "test"), "suspected_exhausted"))
        for quota, reason in cases:
            with self.subTest(reason=reason):
                dispatcher, task = self.dispatcher(), self.new_task()
                dispatcher.record_quota(Role.CLAUDE, quota)
                self.blocked(dispatcher, task, dispatcher.authorize(task, Role.CLAUDE, True), reason)  # no override
                with self.assertRaises(UnorderedQuota):
                    unknown = Quota(Availability.UNKNOWN, datetime.now(timezone.utc), "test")
                    dispatcher.record_quota(Role.CLAUDE, unknown)
                with self.assertRaises(UnorderedQuota):
                    dispatcher.record_quota(Role.CLAUDE, Quota(Availability.AVAILABLE, now, "test"))
        dispatcher, task = self.dispatcher(), self.new_task()
        dispatcher.record_quota(Role.CLAUDE, Quota(Availability.AVAILABLE, now - timedelta(minutes=6), "test"))
        self.blocked(dispatcher, task, dispatcher.authorize(task, Role.CLAUDE, False), "observation is stale")

    def test_fresh_available_quota_needs_no_override(self):
        dispatcher, task = self.dispatcher(), self.new_task()
        dispatcher.record_quota(Role.CLAUDE, Quota(Availability.AVAILABLE, datetime.now(timezone.utc), "test"))
        self.assertIs(dispatcher.launch(task, dispatcher.authorize(task, Role.CLAUDE, False)).status, Status.COMPLETED)
        self.assertIs(self.store.events(task)[1].details["quota_override"], False)
        self.check_file()

    def test_missing_program_never_moves_the_task_to_the_other_agent(self):
        claude, codex = FakeClaude(), FakeCodex()
        claude.find = lambda: None
        dispatcher, task = self.dispatcher(claude, codex), self.new_task()
        self.blocked(dispatcher, task, dispatcher.authorize(task, Role.CLAUDE, True), "Claude Code was not found")
        only_codex = self.dispatcher(codex)
        self.blocked(only_codex, task, only_codex.authorize(task, Role.CLAUDE, True), "no real CLI is configured")

    def test_codex_is_blocked_until_it_can_be_confined(self):
        codex = FakeCodex()
        codex.unconfined = CodexCli.unconfined
        dispatcher, task = self.dispatcher(codex), self.new_task(Role.CODEX)
        self.blocked(dispatcher, task, dispatcher.authorize(task, Role.CODEX, True), "cannot be confined")

    def test_only_a_queued_task(self):
        dispatcher, task = self.dispatcher(), self.new_task()
        self.store.cancel(task)
        self.blocked(dispatcher, task, dispatcher.authorize(task, Role.CLAUDE, True), "cancelled, not queued")

    def test_one_real_run_at_a_time(self):
        dispatcher, task = self.dispatcher(), self.new_task()
        with real.only_run(self.root):
            self.blocked(dispatcher, task, dispatcher.authorize(task, Role.CLAUDE, True), "another real run is active")
        self.assertIs(dispatcher.launch(task, dispatcher.authorize(task, Role.CLAUDE, True)).status, Status.COMPLETED)

    def test_ordinary_dispatch_never_reaches_a_real_program(self):
        controller = Controller()
        self.addCleanup(controller.close)
        controller.open(self.path.with_name("window.db"), create=True)
        started = AssertionError("a program was started")
        with mock.patch.object(real, "run_process", side_effect=started), \
                mock.patch.object(subprocess, "Popen", side_effect=started):
            for role in Role:
                task = controller.create_task("Task", "", role.value)
                text = controller.check_real(task.id)
                for reason in ("nothing was started", "disabled", "not authorized", "quota is unknown"):
                    self.assertIn(reason, text)
                controller.record_quota(role.value, "available", "", False)
                self.assertIn("completed", controller.dispatch(task.id))
                self.assertIn("[EMULATED", controller.details(task.id))
                self.assertIn("Mode: simulation", controller.details(task.id))


class SandboxTest(RealCase):
    def test_only_a_new_plain_folder_in_the_root_is_accepted(self):
        self.root.mkdir()
        good = self.root / str(uuid.uuid4())
        good.mkdir()
        real.check_sandbox(self.root, good)
        outside = self.root.parent / str(uuid.uuid4())
        outside.mkdir()
        named = self.root / "project"
        named.mkdir()
        nested = good / str(uuid.uuid4())
        used = self.root / str(uuid.uuid4())
        used.mkdir()
        (used / "file").touch()
        link = self.root / str(uuid.uuid4())
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(outside)], check=True, capture_output=True)
        for path in (outside, named, nested, used, link, self.root, self.root / ".." / outside.name,
                     self.root / str(uuid.uuid4()) / ".." / good.name):
            with self.subTest(path=path.name), self.assertRaises((UnsafeSandbox, OSError)):
                real.check_sandbox(self.root, path)
        link.rmdir()

    def test_unsafe_roots(self):
        repository, target = self.root.parent / "repository", self.root.parent / "target"
        (repository / ".git").mkdir(parents=True)
        target.mkdir()
        link = self.root.parent / "link"
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True)
        source = Path(real.__file__).resolve().parent
        for root in (repository / "sandbox", source, source.parent.parent, Path("sandbox"), link, link / "sandbox",
                     self.root / ".." / "target"):
            with self.subTest(root=str(root)):
                with self.assertRaises(UnsafeSandbox):
                    real.check_root(root)
                dispatcher, task = self.dispatcher(), self.new_task()
                dispatcher._root = root
                with self.assertRaisesRegex(LaunchBlocked, "sandbox is not valid"):
                    dispatcher.launch(task, dispatcher.authorize(task, Role.CLAUDE, True))
        link.rmdir()

    def test_program_gets_its_own_folder_and_a_small_environment(self):
        code = ("import json, os, sys; seen = [os.getcwd(), sorted(os.environ), os.environ['TEMP'], sys.stdin.read()]; "
                "print(json.dumps({'type': 'result', 'subtype': 'success', 'is_error': False, "
                "'result': json.dumps(seen)}))")
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "hidden", "OPENAI_API_KEY": "hidden", "OTHER": "x"}):
            folder, names, temp, text = json.loads(self.launch(code).result)
        self.assertEqual((Path(folder).parent, temp), (self.root, folder))
        self.assertLessEqual(set(names), {*real.ENVIRONMENT, "PATH", "TEMP", "TMP"})
        self.assertEqual(text, "Task\n\nSynthetic\n")
        self.assertEqual([each.name for each in self.root.iterdir()], ["launch.lock"])


class RunTest(RealCase):
    def test_success_is_recorded_as_a_real_run(self):
        task = self.launch()
        self.assertEqual((task.status, task.result), (Status.COMPLETED, "done"))
        started = self.store.events(task.id)[1].details
        self.assertIs(started["emulated"], False)
        self.assertIs(started["quota_override"], True)
        self.assertEqual(started["quota"]["availability"], "unknown")
        controller = Controller()
        self.addCleanup(controller.close)
        controller.open(self.path, create=False)
        self.assertIn("REAL CLI RUN", controller.details(task.id))

    def test_contradictory_real_run_is_refused_on_open(self):
        later = "2999-01-01T00:00:00.000000+00:00"
        cases = ({"quota_override": False}, {"quota_override": 1}, {"emulated": 0}, {"agent": "codex"}, {"extra": 1},
                 {"authorized_at": later}, {"authorized_at": "2026-01-01"}, {"authorized_at": None},
                 {"quota": {}}, {"quota": Quota(Availability.CONFIRMED_EXHAUSTED, NOW, "test").as_dict()},
                 {"quota": Quota(Availability.AVAILABLE, NOW, "test").as_dict()},
                 {"quota": Quota(Availability.UNKNOWN, datetime.fromisoformat(later), "test").as_dict()})
        good = self.store.events(self.launch().id)[1].details
        for change in cases:
            with self.subTest(change=change):
                store = Store(self.path.with_name(f"{uuid.uuid4()}.db"))
                self.addCleanup(store.close)
                task = store.create_task("Task", "", Role.CLAUDE).id
                store._start(task, {**good, **change})
                with self.assertRaisesRegex(ValueError, "damaged or incomplete"):
                    validate(store)

    def test_unclear_endings_are_paused_and_never_successful(self):
        cases = {
            "crash": ("import os; os._exit(3)", "no single final result"),
            "answer, then a crash": (printing(ANSWER, code=3), "disagree"),
            "no output": ("pass", "no single final result"),
            "partial output": ("print('{\"type\": \"result\", \"subt', end='')", "malformed"),
            "not UTF-8": ("import sys; sys.stdout.buffer.write(b'\\xff\\xfe')", "malformed"),
            "not an object": ("print('[1]')", "malformed"),
            "wrong fields": (printing({"type": "result"}), "malformed"),
            "two results": (printing(ANSWER, ANSWER), "no single final result"),
            "empty answer": (printing({**ANSWER, "result": " "}), "empty"),
        }
        for name, (code, cause) in cases.items():
            with self.subTest(case=name):
                task = self.launch(code)
                self.assertEqual((task.status, task.pause_reason), (Status.PAUSED, PauseReason.INTERRUPTED))
                self.assertIn(cause, self.details(task)["cause"])

    def test_reported_error_fails_the_task(self):
        task = self.launch(printing(ERROR, code=1))
        self.assertEqual((task.status, task.error), (Status.FAILED, "Something broke"))

    def test_secrets_in_an_answer_are_not_stored(self):
        secret = "sk-" + "a1" * 12
        for event, code in (({**ANSWER, "result": f"key {secret}"}, 0), ({**ERROR, "result": f"key {secret}"}, 1),
                            ({**ERROR, "result": f"usage limit, key {secret}"}, 1)):
            with self.subTest(event=event):
                self.launch(printing(event, code=code))
                self.assertIn(b"[REDACTED]", self.path.read_bytes())
                self.assertNotIn(secret.encode(), self.path.read_bytes())
                self.store.close()
                self.path.unlink()
                self.open()

    def test_program_that_cannot_start(self):
        fake = FakeClaude()
        fake.find = lambda: self.path  # a file, but not a program
        dispatcher, task = self.dispatcher(fake), self.new_task()
        result = dispatcher.launch(task, dispatcher.authorize(task, Role.CLAUDE, True))
        self.assertIs(result.pause_reason, PauseReason.INTERRUPTED)
        self.assertIn("could not be run", self.details(result)["cause"])

    def test_timeout_and_too_much_output(self):
        started = time.monotonic()
        self.assertEqual(self.details(self.launch("import time; time.sleep(60)", timeout=1))["cause"], "timeout")
        with mock.patch.object(process, "MAX_OUTPUT", 1000):
            for code in ("while True: print('x' * 100)", "print('x' * 5000)"):
                self.assertEqual(self.details(self.launch(code))["cause"], "too much output")
        self.assertLess(time.monotonic() - started, 30)

    def test_error_output_is_drained_and_not_stored(self):
        task = self.launch("import sys; sys.stderr.write('private-value ' * 100000);" + printing(ANSWER))
        self.assertIs(task.status, Status.COMPLETED)
        self.assertNotIn(b"private-value", self.path.read_bytes())

    def test_large_prompt_that_the_program_ignores(self):
        dispatcher = self.dispatcher()
        task = self.store.create_task("Task", "x" * 1_000_000, Role.CLAUDE).id
        self.assertIs(dispatcher.launch(task, dispatcher.authorize(task, Role.CLAUDE, True)).status, Status.COMPLETED)

    def test_cancelling_the_task_ends_the_program_and_its_children_only(self):
        marker = self.path.with_name("alive")
        child = f"import time\nwhile True:\n    open({str(marker)!r}, 'a').write('x'); time.sleep(0.05)"
        code = ("import subprocess, sys, time; "
                f"subprocess.Popen([sys.executable, '-I', '-c', {child!r}]); time.sleep(60)")
        bystander = subprocess.Popen([sys.executable, "-I", "-c", "import time; time.sleep(60)"])
        self.addCleanup(bystander.wait)
        self.addCleanup(bystander.kill)
        task = self.new_task()

        def cancel() -> None:
            limit = time.monotonic() + 15
            while not marker.exists() and time.monotonic() < limit:
                time.sleep(0.05)
            other = Store(self.path)
            other.cancel(task)
            other.close()

        thread = threading.Thread(target=cancel)
        thread.start()
        dispatcher = self.dispatcher(FakeClaude(code))
        result = dispatcher.launch(task, dispatcher.authorize(task, Role.CLAUDE, True))
        thread.join()
        self.assertIs(result.status, Status.CANCELLED)
        size = marker.stat().st_size
        self.assertGreater(size, 0)
        time.sleep(0.4)
        self.assertEqual(marker.stat().st_size, size)
        self.assertIsNone(bystander.poll())

    def test_exhaustion_pauses_the_task_and_blocks_after_a_restart(self):
        info = {**REJECTED["rate_limit_info"], "rateLimitType": "five_hour"}
        confirmed, suspected = PauseReason.CONFIRMED_EXHAUSTED, PauseReason.SUSPECTED_EXHAUSTED
        cases = ((printing(REJECTED, ERROR, code=1), confirmed, "not reported"),
                 (printing({**REJECTED, "rate_limit_info": info}, code=1), confirmed, "five_hour"),
                 (printing({**ERROR, "api_error_status": 429}, code=1), suspected, "not reported"),
                 (printing({**ERROR, "result": "You've hit your limit"}, code=1), suspected, "not reported"))
        for code, reason, limit in cases:
            with self.subTest(reason=reason, limit=limit):
                self.store.close()
                self.path.unlink()
                self.open()
                task = self.launch(code)
                self.assertIs(task.pause_reason, reason)
                details = self.details(task)
                self.assertEqual((details["exhausted_agent"], details["limit_type"]), ("claude", limit))
                self.assertIsNone(details["observation"]["reset_at"])
                self.reopen()
                dispatcher, following = self.dispatcher(FakeClaude(), FakeCodex()), self.new_task()
                with self.assertRaisesRegex(LaunchBlocked, "exhausted; Recovery time unknown"):
                    dispatcher.launch(following, dispatcher.authorize(following, Role.CLAUDE, True))
                self.assertIs(self.store.get_task(following).status, Status.QUEUED)
                self.assertIs(dispatcher.quota(Role.CODEX).availability, Availability.UNKNOWN)
                available = Quota(Availability.AVAILABLE, datetime.now(timezone.utc), "owner")
                dispatcher.record_quota(Role.CLAUDE, available)
                dispatcher.launch(following, dispatcher.authorize(following, Role.CLAUDE, False))
                self.assertIs(self.dispatcher().quota(Role.CLAUDE).availability, Availability.UNKNOWN)

    def test_unreadable_exhaustion_record_blocks(self):
        task = self.new_task()
        self.store.pause(task, PauseReason.OWNER, {"exhausted_agent": "claude", "observation": {}})
        self.assertIs(self.dispatcher().quota(Role.CLAUDE).availability, Availability.SUSPECTED_EXHAUSTED)

    def test_restart_needs_the_owner_and_repeats_nothing(self):
        dispatcher, task = self.dispatcher(), self.new_task()
        with mock.patch.object(real, "run_process", side_effect=KeyboardInterrupt), \
                self.assertRaises(KeyboardInterrupt):
            dispatcher.launch(task, dispatcher.authorize(task, Role.CLAUDE, True))
        self.reopen()
        self.assertIs(self.store.get_task(task).status, Status.RUNNING)
        dispatcher = self.dispatcher()
        with self.assertRaisesRegex(LaunchBlocked, "running, not queued"):
            dispatcher.launch(task, dispatcher.authorize(task, Role.CLAUDE, True))
        with real.only_run(self.root), self.assertRaisesRegex(LaunchBlocked, "another real run"):
            dispatcher.recover(task)
        self.assertIs(dispatcher.recover(task).pause_reason, PauseReason.INTERRUPTED)
        self.check_file()
        with self.assertRaises(InvalidTransition):
            dispatcher.recover(task)
        self.store.requeue(task)
        with self.assertRaisesRegex(LaunchBlocked, "not authorized"):
            dispatcher.launch(task, None)
        self.assertEqual(self.path_of(task), ["queued", "running", "paused", "queued"])

    def test_emulated_run_is_not_recovered_as_real(self):
        task = self.new_task()
        self.store._start(task, {"agent": "claude", "emulated": True})
        with self.assertRaises(InvalidTransition):
            self.dispatcher().recover(task)


class CrashTest(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "win32", "Windows only")
    def test_program_ends_when_atm_is_killed(self):
        with tempfile.TemporaryDirectory() as folder:
            marker = Path(folder) / "alive"
            child = f"import time\nwhile True:\n    open({str(marker)!r}, 'a').write('x'); time.sleep(0.05)"
            code = ("import os, sys; from pathlib import Path; from atm_proto.process import run_process; "
                    f"run_process([sys.executable, '-I', '-c', {child!r}], Path({folder!r}), "
                    "dict(os.environ), b'', 60, lambda: True)")
            atm = subprocess.Popen([sys.executable, "-B", "-c", code], cwd=Path(real.__file__).parents[1])
            limit = time.monotonic() + 15
            while not marker.exists() and time.monotonic() < limit:
                time.sleep(0.05)
            atm.kill()
            atm.wait()
            time.sleep(0.5)
            size = marker.stat().st_size
            time.sleep(0.4)
            self.assertEqual(marker.stat().st_size, size)


class AdapterTest(unittest.TestCase):
    def test_only_a_program_file_with_a_full_path_is_found(self):
        full = r"C:\x\claude.exe"
        for found, expected in ((None, None), ("claude.exe", None), (r".\claude.exe", None),
                                (r"C:\x\claude.cmd", None), (full, Path(full))):
            with self.subTest(found=found), mock.patch.object(adapters.shutil, "which", return_value=found):
                self.assertEqual(ClaudeCode().find(), expected)

    def test_arguments_never_loosen_the_limits(self):
        sandbox = Path(r"C:\sandbox")
        claude, codex = ClaudeCode().arguments(sandbox), CodexCli().arguments(sandbox)
        self.assertEqual(claude[claude.index("--tools") + 1], "")
        self.assertEqual(codex[codex.index("--sandbox") + 1], "read-only")
        self.assertEqual(codex[codex.index("--cd") + 1], str(sandbox))
        for argument in (*claude, *codex):
            self.assertNotRegex(argument, "dangerous|bypass|full-access|yolo|add-dir|trust")

    def test_codex_output(self):
        answer = {"type": "item.completed", "item": {"type": "agent_message", "text": "ok"}}
        done, failed = {"type": "turn.completed"}, {"type": "turn.failed", "error": {"message": "broken"}}
        limited = {"type": "error", "message": "You've hit your usage limit"}
        for code, events, kind in ((0, (answer, done), Kind.SUCCESS), (1, (answer, done), Kind.AMBIGUOUS),
                                   (0, (done,), Kind.AMBIGUOUS), (0, (answer,), Kind.AMBIGUOUS),
                                   (1, (failed,), Kind.FAILURE), (1, (limited,), Kind.SUSPECTED_EXHAUSTED),
                                   (0, (answer, {"type": "error", "message": "x"}, done), Kind.AMBIGUOUS),
                                   (0, ({"type": "item.completed"}, done), Kind.AMBIGUOUS)):
            with self.subTest(events=events, code=code):
                self.assertIs(CodexCli().interpret(code, lines(*events)).kind, kind)

    def test_secrets_are_removed_and_text_is_limited(self):
        secrets = ("sk-" + "a1" * 12, "ghp_" + "b2" * 12, "AKIA" + "C3" * 8, "eyJhbGciOi.eyJzdWIi.c2ln",
                   "Bearer abc.def", "API_KEY=value123", '"password": "two words"', "someone@example.com",
                   "-----BEGIN PRIVATE KEY-----\nabc\n-----END PRIVATE KEY-----")
        for secret in secrets:
            with self.subTest(secret=secret[:8]):
                self.assertEqual(clean(f"before {secret} after"), "before [REDACTED] after")
        self.assertEqual(clean("Reviewed 3 files."), "Reviewed 3 files.")
        self.assertLess(len(clean("x " * 100_000)), adapters.MAX_TEXT + 20)
        clean("\ud800").encode()

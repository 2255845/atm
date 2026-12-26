"""Real-launch code with fake programs only: the Python interpreter plays the CLI. No real CLI is ever started."""
import contextlib
import gc
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import uuid
import warnings
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from atm_proto import adapters, process, real
from atm_proto.adapters import ClaudeCode, CodexCli, Kind, clean
from atm_proto.controller import Controller
from atm_proto.models import (Availability, InvalidTransition, PauseReason, Quota, Role, Status, UnorderedQuota,
                              utc_text)
from atm_proto.process import LaunchBlocked
from atm_proto.real import RealDispatcher, UnsafeSandbox
from atm_proto.store import Store
from atm_proto.validation import validate
from tests.support import StoreCase

ANSWER = {"type": "result", "subtype": "success", "is_error": False, "result": "done"}
ERROR = {**ANSWER, "is_error": True, "result": "Something broke"}
ALLOWED = {"type": "rate_limit_event", "rate_limit_info": {"status": "allowed"}}
REJECTED = {"type": "rate_limit_event", "rate_limit_info": {"status": "rejected", "resetsAt": 1893456000}}


def lines(*events: object) -> bytes:
    return "\n".join(json.dumps(event) for event in events).encode()


def printing(*events: object, code: int = 0) -> str:
    return f"import sys; sys.stdout.buffer.write({lines(*events)!r}); sys.exit({code})"


class Fake:
    """Keeps the real adapter's reading of the output, but starts Python with the given code."""
    code = printing(ANSWER)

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
        for module, name, value in ((process, "REAL_LAUNCHES_AVAILABLE", True), (real, "SANDBOX_ROOT", self.root),
                                    (process, "RUN_NAME", f"Local\\ATM-test-{uuid.uuid4()}")):
            patch = mock.patch.object(module, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def dispatcher(self, *fakes, timeout: float = 20) -> RealDispatcher:
        return RealDispatcher(self.store, fakes or [FakeClaude()], timeout)

    def start(self, dispatcher: RealDispatcher, task: str):
        """One launch with its own ticket and accepted unknown quota."""
        return dispatcher.launch(task, dispatcher.issue_ticket(task, Role.CLAUDE, True))

    def launch(self, code: str = Fake.code, **options):
        result = self.start(self.dispatcher(FakeClaude(code), **options), self.new_task())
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

    def new_database(self) -> None:
        self.store.close()
        self.path = self.path.with_name(f"{uuid.uuid4()}.db")
        self.open()

    def forget_account(self) -> None:
        for path in self.root.glob("exhausted-*.json"):
            path.unlink()

    def cancel(self, task: str) -> None:
        """As the window would do it, through another connection."""
        other = Store(self.path)
        try:
            other.cancel(task)
        finally:
            other.close()

    def folders(self) -> list[str]:
        return [path.name for path in self.root.iterdir() if path.is_dir()]

    @contextlib.contextmanager
    def started_programs(self):
        """Every program that is created here must be gone afterwards, with all its pipes closed."""
        programs, create = [], subprocess.Popen

        def remember(*arguments, **options):
            programs.append(create(*arguments, **options))
            return programs[-1]

        with mock.patch.object(process.subprocess, "Popen", side_effect=remember):
            yield programs
        for program in programs:
            self.assertIsNotNone(program.returncode)
            for pipe in (program.stdin, program.stdout, program.stderr):
                self.assertTrue(pipe.closed)


class GateTest(RealCase):
    def blocked(self, dispatcher: RealDispatcher, task: str, ticket, reason: str) -> None:
        before = self.store.events(task)
        with mock.patch.object(real, "run_process", side_effect=AssertionError("a program was started")):
            with self.assertRaisesRegex(LaunchBlocked, reason):
                dispatcher.launch(task, ticket)
        self.assertEqual(self.store.events(task), before)

    def test_unavailable_without_the_test_patch(self):
        with mock.patch.object(process, "REAL_LAUNCHES_AVAILABLE", False):
            dispatcher, task = self.dispatcher(), self.new_task()
            self.blocked(dispatcher, task, dispatcher.issue_ticket(task, Role.CLAUDE, True),
                         "^real execution is disabled, because this prototype has no trusted way to confirm a decision "
                         "of the owner$")
            with self.started_programs() as programs, self.assertRaisesRegex(LaunchBlocked, "disabled"):
                process.run_process([sys.executable], self.root, {}, b"", 1, contextlib.nullcontext, lambda: True)
            self.assertEqual(programs, [])
        with self.assertRaises(TypeError):
            RealDispatcher(self.store, enabled=True)
        source = "".join(path.read_text("utf-8") for path in Path(real.__file__).parent.glob("*.py"))
        self.assertEqual(source.count("REAL_LAUNCHES_AVAILABLE ="), 1)
        self.assertIn("\nREAL_LAUNCHES_AVAILABLE = False\n", source)

    def test_each_launch_needs_its_own_fresh_ticket(self):
        dispatcher, first, second = self.dispatcher(), self.new_task(), self.new_task()
        not_authorized = "owner has not authorized"
        self.blocked(dispatcher, first, None, not_authorized)
        self.blocked(dispatcher, second, dispatcher.issue_ticket(first, Role.CLAUDE, True), not_authorized)
        self.blocked(dispatcher, first, dispatcher.issue_ticket(first, Role.CODEX, True), not_authorized)
        old = dispatcher.issue_ticket(first, Role.CLAUDE, True)
        copy = real.LaunchTicket(**vars(dispatcher.issue_ticket(first, Role.CLAUDE, True)))
        self.blocked(dispatcher, first, copy, not_authorized)
        dispatcher.issue_ticket(first, Role.CLAUDE, True)
        self.blocked(dispatcher, first, old, not_authorized)
        with mock.patch.object(real, "TICKET_LIFETIME", timedelta(0)):
            expired = dispatcher.issue_ticket(first, Role.CLAUDE, True)
        self.blocked(dispatcher, first, expired, not_authorized)
        self.blocked(dispatcher, first, self.dispatcher().issue_ticket(first, Role.CLAUDE, True), not_authorized)
        earlier = dispatcher.issue_ticket(first, Role.CLAUDE, True)
        self.store.pause(first, PauseReason.OWNER)
        self.store.requeue(first)
        self.blocked(dispatcher, first, earlier, not_authorized)
        used = dispatcher.issue_ticket(first, Role.CLAUDE, True)
        self.assertIs(dispatcher.launch(first, used).status, Status.COMPLETED)
        self.blocked(dispatcher, second, used, not_authorized)
        with self.assertRaises(TypeError):
            dispatcher.issue_ticket(first, Role.CLAUDE, "yes")

    def test_every_attempt_uses_up_the_ticket(self):
        dispatcher, task = self.dispatcher(), self.new_task()
        ticket = dispatcher.issue_ticket(task, Role.CLAUDE, False)
        self.blocked(dispatcher, task, ticket, "quota is unknown")
        self.blocked(dispatcher, task, ticket, "owner has not authorized")
        ticket = dispatcher.issue_ticket(task, Role.CLAUDE, True)
        with self.assertRaises(KeyError):
            dispatcher.launch("missing", ticket)
        self.blocked(dispatcher, task, ticket, "owner has not authorized")
        fake = FakeClaude()
        dispatcher, inner = self.dispatcher(fake), []

        def find():
            with self.assertRaises(LaunchBlocked) as caught:  # a second use while the first is still being checked
                fake.find = lambda: Path(sys.executable)
                dispatcher.launch(task, ticket)
            inner.append(str(caught.exception))
            raise RuntimeError("lookup failed")

        fake.find = find
        ticket = dispatcher.issue_ticket(task, Role.CLAUDE, True)
        with self.assertRaisesRegex(RuntimeError, "lookup failed"):
            dispatcher.launch(task, ticket)
        self.assertRegex(inner[0], "owner has not authorized")
        self.blocked(dispatcher, task, ticket, "owner has not authorized")

    def test_exhausted_and_stale_quota_block(self):
        now, confirmed = datetime.now(timezone.utc), Availability.CONFIRMED_EXHAUSTED
        future = {"reset_at": now + timedelta(hours=1), "reset_is_reliable": True}
        cases = ((Quota(confirmed, now, "test"), "confirmed_exhausted; Recovery time unknown"),
                 (Quota(confirmed, now, "test", "", **future), "confirmed_exhausted; Reset in 0:"),
                 (Quota(Availability.SUSPECTED_EXHAUSTED, now, "test"), "suspected_exhausted"))
        for quota, reason in cases:
            with self.subTest(reason=reason):
                self.new_database()
                self.forget_account()
                dispatcher, task = self.dispatcher(), self.new_task()
                dispatcher.record_quota(Role.CLAUDE, quota)
                for each in (dispatcher, self.dispatcher()):  # the second one stands for a restart
                    self.blocked(each, task, each.issue_ticket(task, Role.CLAUDE, True), reason)
                    for availability in (Availability.UNKNOWN, Availability.AVAILABLE):
                        with self.assertRaises(UnorderedQuota):
                            each.record_quota(Role.CLAUDE, Quota(availability, datetime.now(timezone.utc), "test"))
        self.forget_account()
        dispatcher, task = self.dispatcher(), self.new_task()
        dispatcher.record_quota(Role.CLAUDE, Quota(Availability.AVAILABLE, now - timedelta(minutes=6), "test"))
        self.blocked(dispatcher, task, dispatcher.issue_ticket(task, Role.CLAUDE, False), "observation is stale")

    def test_available_quota_counts_for_one_launch(self):
        dispatcher, task = self.dispatcher(), self.new_task()
        dispatcher.record_quota(Role.CLAUDE, Quota(Availability.AVAILABLE, datetime.now(timezone.utc), "test"))
        self.assertIs(dispatcher.launch(task, dispatcher.issue_ticket(task, Role.CLAUDE, False)).status,
                      Status.COMPLETED)
        self.assertIs(self.store.events(task)[1].details["quota_override"], False)
        self.check_file()
        self.assertIs(dispatcher.quota(Role.CLAUDE).availability, Availability.UNKNOWN)

    def test_missing_program_never_moves_the_task_to_the_other_agent(self):
        claude, codex = FakeClaude(), FakeCodex()
        claude.find = lambda: None
        dispatcher, task = self.dispatcher(claude, codex), self.new_task()
        self.blocked(dispatcher, task, dispatcher.issue_ticket(task, Role.CLAUDE, True), "Claude Code was not found")
        only_codex = self.dispatcher(codex)
        self.blocked(only_codex, task, only_codex.issue_ticket(task, Role.CLAUDE, True), "no real CLI is configured")

    def test_codex_is_blocked_whatever_adapter_is_used(self):
        fake = FakeCodex()
        fake.unconfined = ""
        dispatcher, task = self.dispatcher(fake), self.new_task(Role.CODEX)
        self.blocked(dispatcher, task, dispatcher.issue_ticket(task, Role.CODEX, True), "^codex cannot be confined")

    def test_only_a_queued_task(self):
        dispatcher, task = self.dispatcher(), self.new_task()
        self.store.cancel(task)
        self.blocked(dispatcher, task, dispatcher.issue_ticket(task, Role.CLAUDE, True), "cancelled, not queued")

    def test_one_real_run_at_a_time_whatever_the_folder(self):
        dispatcher, task = self.dispatcher(), self.new_task()
        with process.only_run():
            for root in (self.root, self.root.with_name("other")):
                with mock.patch.object(real, "SANDBOX_ROOT", root):
                    self.blocked(dispatcher, task, dispatcher.issue_ticket(task, Role.CLAUDE, True),
                                 "another real run is active")
            code = (f"from atm_proto import process; process.RUN_NAME = {process.RUN_NAME!r}; "
                    "process.only_run().__enter__()")
            other = subprocess.run([sys.executable, "-B", "-c", code], cwd=Path(real.__file__).parents[1],
                                   capture_output=True, text=True)
            self.assertIn("another real run is active", other.stderr)
        self.assertIs(self.start(dispatcher, task).status, Status.COMPLETED)

    def test_ordinary_dispatch_never_reaches_a_real_program(self):
        controller = Controller()
        self.addCleanup(controller.close)
        controller.open(self.path.with_name("window.db"), create=True)
        started = AssertionError("a program was started")
        with mock.patch.object(real, "run_process", side_effect=started), \
                mock.patch.object(process, "REAL_LAUNCHES_AVAILABLE", False), \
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
                with mock.patch.object(real, "SANDBOX_ROOT", root), \
                        self.assertRaisesRegex(LaunchBlocked, "sandbox is not valid"):
                    self.start(self.dispatcher(), self.new_task())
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
        self.assertEqual(list(self.root.iterdir()), [])

    def test_the_checked_program_is_the_one_that_starts(self):
        fake, calls = FakeClaude(), []
        fake.find = lambda: calls.append(1) or Path(sys.executable if len(calls) == 1 else self.path)
        with self.started_programs() as programs:
            self.assertIs(self.start(self.dispatcher(fake), self.new_task()).status, Status.COMPLETED)
        self.assertEqual((len(calls), programs[0].args[0]), (1, str(Path(sys.executable).resolve())))

    def test_change_between_the_check_and_the_start_stops_the_launch(self):
        def replace_folder(folder: Path) -> None:
            folder.rename(folder.with_name("moved"))
            folder.mkdir()

        program = self.path.with_name("program.exe")
        cases = {"program": (lambda folder: program.write_bytes(b"changed"), "program file changed"),
                 "folder replaced": (replace_folder, "folder was replaced"),
                 "folder used": (lambda folder: (folder / "file").touch(), "UnsafeSandbox"),
                 "time": (lambda folder: clock.start(), "permission expired")}
        for name, (change, cause) in cases.items():
            with self.subTest(case=name):
                program.write_bytes(b"original")
                clock = mock.patch.object(real.time, "monotonic", return_value=float("inf"))
                fake, original = FakeClaude(), real.run_process
                fake.find = lambda: program

                def changing(command, folder, *rest):
                    change(folder)
                    return original(command, folder, *rest)

                with self.started_programs() as programs, mock.patch.object(real, "run_process", side_effect=changing):
                    try:
                        task = self.start(self.dispatcher(fake), self.new_task())
                    finally:
                        if name == "time":
                            clock.stop()
                self.assertEqual(programs, [])
                self.assertIs(task.pause_reason, PauseReason.INTERRUPTED)
                self.assertIn(cause, self.details(task)["cause"])
                self.check_file()

    def test_folder_removal(self):
        outside = self.path.with_name("outside")
        outside.mkdir()
        (outside / "keep").touch()
        code = (f"import subprocess; open('left', 'w').close(); subprocess.run(['cmd', '/c', 'mklink', '/J', 'link', "
                f"{str(outside)!r}], check=True, stdout=subprocess.DEVNULL);" + Fake.code)
        self.assertIs(self.launch(code).status, Status.COMPLETED)
        self.assertEqual(self.folders(), [])
        self.assertTrue((outside / "keep").exists())
        with mock.patch.object(real.shutil, "rmtree", side_effect=PermissionError):
            task = self.launch()
        self.assertIs(task.pause_reason, PauseReason.INTERRUPTED)
        self.assertIn("could not be removed", self.details(task)["cause"])

    def test_folder_is_removed_if_the_start_cannot_be_recorded(self):
        for name, target, error in (("journal", self.store, sqlite3.OperationalError("disk full")),
                                    ("prompt", FakeClaude, RuntimeError("prompt"))):
            with self.subTest(case=name):
                task = self.new_task()
                method = "_start" if name == "journal" else "prompt"
                with mock.patch.object(target, method, side_effect=error), self.assertRaises(type(error)):
                    self.start(self.dispatcher(), task)
                self.assertEqual(self.folders(), [])
                self.assertIs(self.store.get_task(task).status, Status.QUEUED)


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

    def refused_on_open(self, details: list[dict[str, object]], reason: PauseReason | None, message: str) -> None:
        """Write this history, then check that the window refuses it and keeps its bytes and the current session."""
        path = self.path.with_name(f"{uuid.uuid4()}.db")
        store = Store(path)
        task = store.create_task("Task", "", Role.CLAUDE).id
        store._start(task, details[0])
        if reason:
            store.pause(task, reason, details[1])
        store.close()
        before, controller = path.read_bytes(), Controller()
        self.addCleanup(controller.close)
        controller.open(self.path.with_name(f"{uuid.uuid4()}.db"), create=True)
        session = controller.store
        with self.assertRaisesRegex(ValueError, f"damaged or incomplete.*{message}"):
            controller.open(path, create=False)
        self.assertEqual(path.read_bytes(), before)
        self.assertIs(controller.store, session)
        controller.record_quota("claude", "available", "", False)
        self.assertIn("completed", controller.dispatch(controller.create_task("Task", "", "claude").id))

    def test_contradictory_real_start_is_refused_on_open(self):
        now = datetime.now(timezone.utc)

        def seen(availability: Availability, **ago) -> dict[str, object]:
            return {"quota": Quota(availability, now - timedelta(**ago), "test").as_dict()}

        available = {"quota_override": False}
        cases = ({"quota_override": False}, {"quota_override": 1}, {"emulated": 0}, {"agent": "codex"}, {"extra": 1},
                 {"ticket_at": utc_text(now + timedelta(hours=1))}, {"ticket_at": utc_text(now - timedelta(days=1))},
                 {"ticket_at": "2026-01-01"}, {"ticket_at": None}, {"quota": {}},
                 seen(Availability.CONFIRMED_EXHAUSTED), seen(Availability.AVAILABLE),
                 {**available, **seen(Availability.AVAILABLE, days=2)}, seen(Availability.UNKNOWN, days=2),
                 seen(Availability.UNKNOWN, hours=-1))
        good = {**self.store.events(self.launch().id)[1].details, "ticket_at": utc_text(now),
                **seen(Availability.UNKNOWN)}
        for change in cases:
            with self.subTest(change=change):
                self.refused_on_open([{**good, **change}], None, "")

    def test_contradictory_real_pause_is_refused_on_open(self):
        now = datetime.now(timezone.utc)
        start = {**self.store.events(self.launch().id)[1].details, "ticket_at": utc_text(now),
                 "quota": Quota(Availability.UNKNOWN, now, "test").as_dict()}
        interrupted = self.details(self.launch("pass"))
        limited = self.details(self.launch(printing(REJECTED, code=1)))  # last, because it blocks later launches
        for details in (limited, interrupted):
            details.pop("reason")
        limited["real_run"] = interrupted["real_run"] = 2
        confirmed, other = PauseReason.CONFIRMED_EXHAUSTED, PauseReason.SUSPECTED_EXHAUSTED
        good = {**limited["observation"]}
        cases = [(confirmed, limited, change) for change in (
            {"real_run": 0}, {"real_run": 2.0}, {"exhausted_agent": "codex"}, {"limit_type": ""}, {"limit_type": 5},
            {"account_record": 1}, {"extra": 1}, {"observation": None}, {"observation": {**good, "source": ""}},
            {"observation": {**good, "availability": "available"}},
            {"observation": {**good, "observed_at": "2020-01-01T00:00:00.000000+00:00"}},
            {"observation": {**good, "observed_at": "2999-01-01T00:00:00.000000+00:00"}})]
        cases += [(PauseReason.INTERRUPTED, interrupted, change) for change in (
            {"real_run": 1}, {"real_run": True}, {"cause": ""}, {"cause": None}, {"exit_code": True},
            {"exit_code": "1"}, {"exhausted_agent": "claude"})]
        fresh = {**good, "observed_at": utc_text(datetime.now(timezone.utc))}
        cases += [(other, limited, {"observation": fresh}), (PauseReason.OWNER, limited, {"observation": fresh}),
                  (PauseReason.WAITING_FOR_QUOTA_POLICY, limited, {"observation": fresh}),
                  (PauseReason.INTERRUPTED, limited, {"observation": fresh})]
        for reason, details, change in cases:
            with self.subTest(reason=reason.value, change=change):
                self.refused_on_open([start, {**details, **change}], reason, "")
        for reason in (confirmed, other, PauseReason.WAITING_FOR_QUOTA_POLICY):
            with self.subTest(reason=reason.value, change="no evidence"):
                self.refused_on_open([start, {}], reason, "KeyError")

    def test_manual_pauses_are_still_accepted(self):
        now = datetime.now(timezone.utc)
        for notes in ({"note": "stop"}, {}, {"quota": "owner note"}):
            task = self.new_task()
            self.store._start(task, {"agent": "claude", "emulated": False, "quota_override": True, "quota": Quota(
                Availability.UNKNOWN, now, "test").as_dict(), "ticket_at": utc_text(now)})
            self.store.pause(task, PauseReason.OWNER, notes)
        self.store.pause(self.new_task(), PauseReason.OWNER, {"cause": "lunch", "real_run": "no"})  # as in Step 2
        self.check_file()

    def test_unclear_endings_are_paused_and_never_successful(self):
        cases = {
            "crash": ("import os; os._exit(3)", "no single final result"),
            "answer, then a crash": (printing(ANSWER, code=3), "contradicts"),
            "error, but a normal exit": (printing(ERROR), "contradicts"),
            "answer with an API error": (printing({**ANSWER, "api_error_status": 500}), "contradicts"),
            "error after the answer": (printing(ANSWER, {"type": "error"}), "no single final result"),
            "more after the answer": (printing(ANSWER, {"type": "assistant"}), "more output"),
            "unknown limit status": (printing({**ALLOWED, "rate_limit_info": {"status": True}}, ANSWER), "malformed"),
            "limit without status": (printing({**ALLOWED, "rate_limit_info": {}}, ANSWER), "malformed"),
            "limit without details": (printing({"type": "rate_limit_event"}, ANSWER), "malformed"),
            "no type": (printing({"x": 1}, ANSWER), "malformed"),
            "number as error flag": (printing({**ANSWER, "is_error": 0}), "malformed"),
            "damaged line before the answer": ("print('{');" + Fake.code, "malformed"),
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
        fake.find = lambda: Path(__file__)  # a file, but not a program
        result = self.start(self.dispatcher(fake), self.new_task())
        self.assertIs(result.pause_reason, PauseReason.INTERRUPTED)
        self.assertIn("could not be run", self.details(result)["cause"])

    def test_timeout_and_too_much_output(self):
        started = time.monotonic()
        self.assertEqual(self.details(self.launch("import time; time.sleep(60)", timeout=1))["cause"], "timeout")
        both = "import sys; sys.stderr.write('x' * 600); sys.stdout.write('x' * 600)"
        with mock.patch.object(process, "MAX_OUTPUT", 1000):
            for code in ("while True: print('x' * 100)", "print('x' * 5000)", both,
                         "import sys\nwhile True: sys.stderr.write('x' * 100)",
                         "import sys; sys.stderr.write('x' * 5000);" + Fake.code):
                self.assertEqual(self.details(self.launch(code))["cause"], "too much output")
        self.assertLess(time.monotonic() - started, 30)

    def test_error_output_is_not_stored(self):
        task = self.launch("import sys; sys.stderr.write('private-value ' * 20000);" + Fake.code)
        self.assertIs(task.status, Status.COMPLETED)
        self.assertNotIn(b"private-value", self.path.read_bytes())

    def test_large_prompt(self):
        for code, status in (("import sys; sys.stdin.read();" + Fake.code, Status.COMPLETED),
                             (Fake.code, Status.PAUSED)):
            with self.subTest(status=status):
                task = self.store.create_task("Task", "x" * 1_000_000, Role.CLAUDE).id
                result = self.start(self.dispatcher(FakeClaude(code)), task)
                self.assertIs(result.status, status)
        self.assertEqual(self.details(result)["cause"], "the program did not take the whole prompt")

    def test_failed_reader_is_never_a_success(self):
        class Broken(process.Streams):
            def _collect(self, pipe, keep):
                super()._collect(pipe, keep)
                if keep == broken:
                    raise ValueError("private-value")

        for broken in (True, False):
            with self.subTest(standard_output=broken), mock.patch.object(process, "Streams", Broken):
                task = self.launch()
                self.assertEqual(self.details(task)["cause"], "the output could not be read: ValueError")

    def test_failed_setup_leaves_no_program_and_no_open_pipe(self):
        failure = OSError("private-value")
        cases = {"job": mock.patch.object(process, "Job", side_effect=failure),
                 "create": mock.patch.object(process.subprocess, "Popen", side_effect=failure),
                 "assign": mock.patch.object(process.Job, "adopt", side_effect=failure),
                 "resume": mock.patch.object(process, "resume", side_effect=failure)}
        real_thread, count = process.Thread, []

        def second_fails(**options):
            count.append(1)
            if len(count) == 2:
                raise RuntimeError("no more threads")
            return real_thread(**options)

        cases["threads"] = mock.patch.object(process, "Thread", side_effect=second_fails)
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            for name, patch in cases.items():
                with self.subTest(case=name), self.started_programs() as programs, patch:
                    task = self.launch()
                    self.assertIn("could not be run", self.details(task)["cause"])
                self.assertEqual(len(programs), 0 if name in ("job", "create") else 1)
                self.assertEqual(self.folders(), [])
                self.assertNotIn(b"private-value", self.path.read_bytes())
            programs = task = None
            gc.collect()
        self.assertEqual([str(each.message) for each in caught], [])

    def test_failed_cleanup_is_an_interruption_and_hides_no_error(self):
        close = process.Job.close
        with self.started_programs(), mock.patch.object(process.Job, "close", lambda job: close(job) and False):
            self.assertIn("ended cleanly", self.details(self.launch())["cause"])
            with mock.patch.object(process, "resume", side_effect=ArithmeticError):
                self.assertIn("ArithmeticError", self.details(self.launch())["cause"])

    def test_cancelled_before_the_start(self):
        """At every step before the program may run. It must never run, although it may already exist suspended."""
        marker = self.path.with_name("ran")
        code = f"open({str(marker)!r}, 'w').close();" + Fake.code
        steps = {"arguments": (FakeClaude, "arguments"), "prompt": (FakeClaude, "prompt"), "journal": (real, "_unused"),
                 "job": (process, "Job"), "assign": (process.Job, "adopt"), "threads": (process.Streams, "start")}
        for name, (owner, method) in steps.items():
            with self.subTest(step=name), self.started_programs() as programs:
                task = self.new_task()
                if name == "journal":
                    owner, method = real, "run_process"
                original = getattr(owner, method)

                def cancelling(*arguments, **options):
                    self.cancel(task)
                    return original(*arguments, **options)

                with mock.patch.object(owner, method, cancelling):
                    if name in ("arguments", "prompt"):
                        with self.assertRaisesRegex(LaunchBlocked, "changed before the start"):
                            self.start(self.dispatcher(FakeClaude(code)), task)
                    else:
                        self.assertIs(self.start(self.dispatcher(FakeClaude(code)), task).status, Status.CANCELLED)
                self.assertEqual(len(programs), 1 if name in ("assign", "threads", "job") else 0)
            self.assertFalse(marker.exists())
            self.assertIs(self.store.get_task(task).status, Status.CANCELLED)
            self.assertEqual(self.folders(), [])
        self.check_file()

    def test_cancellation_waits_while_the_program_is_being_started(self):
        task, resume, seen = self.new_task(), process.resume, []

        def resuming(program):
            other = sqlite3.connect(self.path, timeout=0)
            try:
                other.execute("BEGIN IMMEDIATE")
            except sqlite3.OperationalError as error:
                seen.append(str(error))
            finally:
                other.close()
            resume(program)

        with mock.patch.object(process, "resume", resuming):
            self.assertIs(self.start(self.dispatcher(), task).status, Status.COMPLETED)
        self.assertEqual(seen, ["database is locked"])

    def test_cancelled_after_the_run(self):
        """While the answer is read and just before it is stored. The cancellation stands."""
        for owner, method in ((FakeClaude, "interpret"), (Store, "_finish"), (Store, "pause")):
            for answer in (ANSWER, ERROR):
                task, original = self.new_task(), getattr(owner, method)

                def cancelling(*arguments, **options):
                    self.cancel(task)
                    return original(*arguments, **options)

                code = "pass" if method == "pause" else printing(answer, code=int(answer is ERROR))
                with self.subTest(step=method, answer=answer), mock.patch.object(owner, method, cancelling):
                    result = self.start(self.dispatcher(FakeClaude(code)), task)
                    self.assertEqual((result.status, result.result), (Status.CANCELLED, None))
        self.check_file()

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
            self.cancel(task)

        thread = threading.Thread(target=cancel)
        thread.start()
        dispatcher = self.dispatcher(FakeClaude(code))
        result = self.start(dispatcher, task)
        thread.join()
        self.assertIs(result.status, Status.CANCELLED)
        size = marker.stat().st_size
        self.assertGreater(size, 0)
        time.sleep(0.4)
        self.assertEqual(marker.stat().st_size, size)
        self.assertIsNone(bystander.poll())

    def assert_exhausted(self) -> None:
        """For another task, after a restart, and in another database."""
        for change in (lambda: None, self.reopen, self.new_database):
            change()
            dispatcher, task = self.dispatcher(), self.new_task()
            with self.assertRaisesRegex(LaunchBlocked, "exhausted; Recovery time unknown"):
                self.start(dispatcher, task)
            self.assertIs(self.store.get_task(task).status, Status.QUEUED)
            for availability in (Availability.UNKNOWN, Availability.AVAILABLE):
                with self.assertRaises(UnorderedQuota):
                    dispatcher.record_quota(Role.CLAUDE, Quota(availability, datetime.now(timezone.utc), "caller"))
            self.assertIs(dispatcher.quota(Role.CODEX).availability, Availability.UNKNOWN)

    def test_reported_limit_always_wins_and_stays(self):
        named = {**REJECTED, "rate_limit_info": {**REJECTED["rate_limit_info"], "rateLimitType": "five_hour"}}
        confirmed, suspected = PauseReason.CONFIRMED_EXHAUSTED, PauseReason.SUSPECTED_EXHAUSTED
        cases = {"with an error": (printing(REJECTED, ERROR, code=1), confirmed, "not reported"),
                 "named limit, no result": (printing(named, code=1), confirmed, "five_hour"),
                 "before a success": (printing(REJECTED, ANSWER), confirmed, "not reported"),
                 "after a success": (printing(ANSWER, REJECTED), confirmed, "not reported"),
                 "then allowed": (printing(REJECTED, ALLOWED, ANSWER), confirmed, "not reported"),
                 "with damaged output": (printing(REJECTED)[:-len("sys.exit(0)")] + "print('\\n{')", confirmed,
                                         "not reported"),
                 "HTTP 429": (printing({**ERROR, "api_error_status": 429}, code=1), suspected, "not reported"),
                 "wording": (printing({**ERROR, "result": "You've hit your limit"}, code=1), suspected, "not reported")}
        for name, (code, reason, limit) in cases.items():
            with self.subTest(case=name):
                self.new_database()
                self.forget_account()
                task = self.launch(code)
                self.assertIs(task.pause_reason, reason)
                details = self.details(task)
                self.assertEqual((details["exhausted_agent"], details["limit_type"], details["account_record"]),
                                 ("claude", limit, True))
                self.assertIsNone(details["observation"]["reset_at"])
                self.assert_exhausted()

    def test_limit_is_kept_if_the_run_is_stopped_or_cancelled(self):
        report = f"import sys, time; sys.stdout.buffer.write({lines(REJECTED) + b'\n'!r}); sys.stdout.flush(); "
        task = self.launch(report + "time.sleep(60)", timeout=2)
        self.assertIs(task.pause_reason, PauseReason.CONFIRMED_EXHAUSTED)
        self.assert_exhausted()
        self.forget_account()
        self.new_database()
        task, original = self.new_task(), FakeClaude.interpret

        def cancelling(*arguments):
            self.cancel(task)
            return original(*arguments)

        with mock.patch.object(FakeClaude, "interpret", cancelling):
            self.assertIs(self.start(self.dispatcher(FakeClaude(printing(REJECTED))), task).status, Status.CANCELLED)
        self.assert_exhausted()

    def test_later_real_runs_do_not_end_an_exhausted_state(self):
        limited = self.launch(printing(REJECTED, code=1)).id
        self.forget_account()
        for code in ("pass", printing(ERROR, code=1), Fake.code):  # could only happen through a gap elsewhere
            with mock.patch.object(RealDispatcher, "_from_history", return_value=None):
                self.launch(code)
            self.assertIs(self.dispatcher().quota(Role.CLAUDE).availability, Availability.CONFIRMED_EXHAUSTED)
        self.store.requeue(limited)
        self.store.cancel(limited)
        self.assert_exhausted_here()

    def assert_exhausted_here(self) -> None:
        with self.assertRaisesRegex(LaunchBlocked, "confirmed_exhausted"):
            self.start(self.dispatcher(), self.new_task())

    def test_unwritable_account_record(self):
        with mock.patch.object(Path, "write_text", side_effect=PermissionError):
            task = self.launch(printing(REJECTED, code=1))
        self.assertIs(self.details(task)["account_record"], False)
        self.reopen()
        self.assert_exhausted_here()

    def test_unreadable_exhaustion_records_block(self):
        self.root.mkdir()
        for content in (b"", b"{", b"\xff", b"[]", b"{}", json.dumps(Quota(
                Availability.AVAILABLE, datetime.now(timezone.utc), "test").as_dict()).encode()):
            with self.subTest(content=content[:12]):
                (self.root / "exhausted-claude.json").write_bytes(content)
                self.assertIs(self.dispatcher().quota(Role.CLAUDE).availability, Availability.SUSPECTED_EXHAUSTED)
        self.forget_account()
        self.store.pause(self.new_task(), PauseReason.OWNER, {"exhausted_agent": "claude", "observation": {}})
        self.assertIs(self.dispatcher().quota(Role.CLAUDE).availability, Availability.SUSPECTED_EXHAUSTED)

    def test_restart_needs_the_owner_and_repeats_nothing(self):
        dispatcher, task = self.dispatcher(), self.new_task()
        with mock.patch.object(real, "run_process", side_effect=KeyboardInterrupt), \
                self.assertRaises(KeyboardInterrupt):
            self.start(dispatcher, task)
        self.assertEqual(self.folders(), [])
        self.reopen()
        self.assertIs(self.store.get_task(task).status, Status.RUNNING)
        dispatcher = self.dispatcher()
        with self.assertRaisesRegex(LaunchBlocked, "running, not queued"):
            self.start(dispatcher, task)
        with process.only_run(), self.assertRaisesRegex(LaunchBlocked, "another real run"):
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
            code = ("import contextlib, os, sys; from pathlib import Path; from atm_proto import process; "
                    "process.REAL_LAUNCHES_AVAILABLE = True; "
                    f"process.run_process([sys.executable, '-I', '-c', {child!r}], Path({folder!r}), "
                    "dict(os.environ), b'', 60, contextlib.nullcontext, lambda: True)")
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
        error, limited = {"type": "error", "message": "x"}, {"type": "error", "message": "You've hit your usage limit"}
        work = {"type": "item.completed", "item": {"type": "reasoning"}}
        success, ambiguous, limit = Kind.SUCCESS, Kind.AMBIGUOUS, Kind.SUSPECTED_EXHAUSTED
        for code, events, kind in ((0, (work, answer, done), success), (1, (answer, done), ambiguous),
                                   (0, (done,), ambiguous), (0, (answer,), ambiguous), (0, (done, answer), ambiguous),
                                   (0, (answer, answer, done), ambiguous), (0, (answer, done, done), ambiguous),
                                   (0, (answer, done, failed), ambiguous), (1, (failed, answer, done), ambiguous),
                                   (0, (answer, error, done), ambiguous), (1, (failed, failed), ambiguous),
                                   (1, (error,), ambiguous), (0, (failed,), ambiguous), (0, (), ambiguous),
                                   (0, ({"type": "item.completed"}, answer, done), ambiguous),
                                   (1, (failed,), Kind.FAILURE), (1, (error, failed), Kind.FAILURE),
                                   (1, (limited,), limit), (1, (limited, failed), limit),
                                   (0, (limited, answer, done), limit), (0, (answer, done, limited), limit)):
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

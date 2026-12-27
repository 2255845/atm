"""Real-launch code with fake programs only: the Python interpreter plays the CLI. No real CLI is ever started."""
import contextlib
import gc
import io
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
from ctypes import wintypes
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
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


class ShortPipe:
    """Takes only the first byte, without an error."""

    def __init__(self, pipe) -> None:
        self.pipe = pipe

    def write(self, data: bytes) -> int:
        return self.pipe.write(data[:1])

    def close(self) -> None:
        self.pipe.close()

    @property
    def closed(self) -> bool:
        return self.pipe.closed

    def __enter__(self):
        return self

    def __exit__(self, *error) -> None:
        self.close()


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
        self.establish_continuity()

    def establish_continuity(self) -> None:
        """What nothing in ATM can do: declare that no earlier limit was lost. Without it nothing is launched."""
        for role in Role:
            proof = process.shared_event(f"{process.RUN_NAME}-continuity-{role.value}")
            self.assertTrue(process.windows_function("kernel32", "SetEvent", wintypes.BOOL, wintypes.HANDLE)(proof))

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

    def test_folder_that_cannot_be_identified_is_left_in_place(self):
        task = self.new_task()
        with mock.patch.object(real, "identity", side_effect=[(1,), PermissionError("private-value")]), \
                self.assertRaisesRegex(UnsafeSandbox, "left in place: PermissionError") as caught:
            self.start(self.dispatcher(), task)
        self.assertEqual(len(self.folders()), 1)
        self.assertIn(self.folders()[0], str(caught.exception))
        self.assertNotIn("private-value", str(caught.exception))
        self.assertIs(self.store.get_task(task).status, Status.QUEUED)
        self.assertEqual(list(self.root.glob("exhausted-*")), [])
        self.assertIs(self.start(self.dispatcher(), task).status, Status.COMPLETED)

    def test_folder_that_was_replaced_is_never_removed(self):
        """Right after it was identified, and between the check and the start event."""
        identity = real.identity

        def replace(folder: Path) -> None:
            folder.rename(folder.with_name(f"moved-{folder.name}"))
            folder.mkdir()
            (folder / "keep").touch()

        def replacing(path: Path):
            seen = identity(path)
            if path.parent == self.root and not list(self.root.glob("moved-*")):
                replace(path)
            return seen

        with mock.patch.object(real, "identity", replacing), self.assertRaises(UnsafeSandbox) as caught:
            self.start(self.dispatcher(), self.new_task())
        self.assertEqual(caught.exception.__notes__, ["cleanup: the sandbox folder was replaced"])

        def prompt(fake, task):
            replace(next(path for path in self.root.iterdir() if not list(path.glob("keep"))
                         and not path.name.startswith("moved-")))
            raise RuntimeError("prompt")

        with mock.patch.object(FakeClaude, "prompt", prompt), self.assertRaisesRegex(RuntimeError, "prompt") as caught:
            self.start(self.dispatcher(), self.new_task())
        self.assertEqual(caught.exception.__notes__, ["cleanup: the sandbox folder was replaced"])
        self.assertEqual(len(list(self.root.glob("*/keep"))), 2)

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
        self.new_database()
        self.forget_account()  # both this run and the one before it block later launches
        limited = self.details(self.launch(printing(REJECTED, code=1)))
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
                self.new_database()
                self.forget_account()
                task = self.launch(code)
                self.assertEqual((task.status, task.pause_reason), (Status.PAUSED, PauseReason.INTERRUPTED))
                self.assertIn(cause, self.details(task)["cause"])

    def test_contradictory_output_is_never_completed(self):
        """The cases of R65-01, from the program to the journal and the next launch."""
        answer, allowed = lines(ANSWER), lines(ALLOWED)
        both = b'{"type": "rate_limit_event", "rate_limit_info": {"status": "rejected", "status": "allowed"}}'
        cases = {"rejected and allowed": (both + b"\n" + answer, PauseReason.SUSPECTED_EXHAUSTED),
                 "allowed and rejected": (answer + b"\n" + both.replace(b"rejected", b"x").replace(
                     b"allowed", b"rejected"), PauseReason.SUSPECTED_EXHAUSTED),
                 "two error flags": (answer.replace(b'"is_error": false', b'"is_error": true, "is_error": false'),
                                     PauseReason.INTERRUPTED),
                 "errors in a success": (lines({**ANSWER, "errors": ["broken"]}), PauseReason.INTERRUPTED),
                 "Boolean reset time": (allowed.replace(b'"allowed"', b'"allowed", "resetsAt": true') + b"\n" + answer,
                                        PauseReason.INTERRUPTED)}
        for name, (output, reason) in cases.items():
            with self.subTest(case=name):
                self.new_database()
                self.forget_account()
                task = self.launch(f"import sys; sys.stdout.buffer.write({output!r})")
                self.assertEqual((task.status, task.pause_reason), (Status.PAUSED, reason))
                if reason is PauseReason.SUSPECTED_EXHAUSTED:
                    self.assert_exhausted()

    def test_reported_error_leaves_the_quota_unresolved(self):
        """R3 M1: no material shows which errors rule out a limit, so not even a clear one gives a result."""
        cases = {"R3 fixture": ERROR, "error subtype": {**ERROR, "subtype": "error_during_execution"},
                 "list of errors": {"type": "result", "subtype": "error_max_turns", "is_error": True,
                                    "errors": ["broke"]},
                 "only a subtype": {"type": "result", "subtype": "error_max_turns", "is_error": True},
                 "API error": {**ERROR, "api_error_status": 500},
                 "completed": {**ERROR, "terminal_reason": "completed"}}
        for name, event in cases.items():
            with self.subTest(case=name):
                self.new_database()
                self.forget_account()
                task = self.launch(printing(event, code=1))
                self.assertEqual((task.status, task.pause_reason, task.error),
                                 (Status.PAUSED, PauseReason.INTERRUPTED, None))
                self.assertRegex(self.details(task)["cause"], "^the CLI reported an error: (.*broke|error_max_turns$)")
                self.assertIs(self.dispatcher().quota(Role.CLAUDE).availability, Availability.SUSPECTED_EXHAUSTED)
                self.assert_exhausted()  # also in another database

    def test_secrets_in_an_answer_are_not_stored(self):
        secret = "sk-" + "a1" * 12
        for event, code in (({**ANSWER, "result": f"key {secret}"}, 0), ({**ERROR, "result": f"key {secret}"}, 1),
                            ({**ERROR, "result": f"usage limit, key {secret}"}, 1)):
            with self.subTest(event=event):
                self.forget_account()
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
                self.new_database()
                self.forget_account()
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

    def test_short_prompt_write_is_never_a_success(self):
        class Short(process.Streams):
            def start(self, prompt):
                self.process.stdin = ShortPipe(self.process.stdin)
                super().start(prompt)

        with self.started_programs(), mock.patch.object(process, "Streams", Short):
            task = self.launch("import sys; sys.stdin.read();" + Fake.code)
        self.assertIs(task.pause_reason, PauseReason.INTERRUPTED)
        self.assertEqual(self.details(task)["cause"], "the program did not take the whole prompt")

    def test_failed_reader_is_never_a_success(self):
        class Broken(process.Streams):
            def _collect(self, pipe, keep):
                super()._collect(pipe, keep)
                if keep == broken:
                    raise ValueError("private-value")

        for broken in (True, False):
            with self.subTest(standard_output=broken), mock.patch.object(process, "Streams", Broken):
                self.new_database()
                self.forget_account()
                task = self.launch()
                self.assertEqual(self.details(task)["cause"], "the output could not be read: ValueError")
                self.assert_exhausted()  # what was not read may have been a limit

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
                self.new_database()
                self.forget_account()
                with self.subTest(case=name), self.started_programs() as programs, patch:
                    task = self.launch()
                    self.assertIn("could not be run", self.details(task)["cause"])
                self.assertEqual(len(programs), 0 if name in ("job", "create") else 1)
                self.assertIs(self.dispatcher().quota(Role.CLAUDE).availability is Availability.UNKNOWN,
                              name != "resume")  # only there may the program have run
                self.assertEqual(self.folders(), [])
                self.assertNotIn(b"private-value", self.path.read_bytes())
            programs = task = None
            gc.collect()
        self.assertEqual([str(each.message) for each in caught], [])

    def test_failed_cleanup_is_an_interruption_and_hides_no_error(self):
        close = process.Job.close
        with self.started_programs(), mock.patch.object(process.Job, "close", lambda job: close(job) and False):
            self.assertIn("ended cleanly", self.details(self.launch())["cause"])
            self.forget_account()
            self.new_database()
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
            for answer in (ANSWER,) if method == "_finish" else (ANSWER, ERROR):  # an error is stored as a pause
                self.new_database()
                self.forget_account()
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
        output = lines(REJECTED) + b"\n"  # Python 3.11 allows no backslash inside the braces below
        report = f"import sys, time; sys.stdout.buffer.write({output!r}); sys.stdout.flush(); "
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
            self.forget_account()
            with mock.patch.object(RealDispatcher, "_from_history", return_value=None):
                self.start(self.dispatcher(FakeClaude(code)), self.new_task())
            with self.assertRaisesRegex(ValueError, "started after the exhausted limit"):
                self.check_file()  # such a history is refused, whatever that run ended with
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

    def test_new_block_before_the_start_stops_the_launch(self):
        """Recorded after the first check, by this dispatcher or by one for another database. The program never runs."""
        marker = self.path.with_name("ran")
        code = f"open({str(marker)!r}, 'w').close();" + Fake.code
        for owner, method in ((process, "Job"), (process.Job, "adopt"), (process.Streams, "start")):
            for availability in (Availability.CONFIRMED_EXHAUSTED, Availability.SUSPECTED_EXHAUSTED):
                for elsewhere in (False, True):
                    with self.subTest(step=method, state=availability.value, elsewhere=elsewhere):
                        self.new_database()
                        self.forget_account()
                        dispatcher, original = self.dispatcher(FakeClaude(code)), getattr(owner, method)
                        other = Store(self.path.with_name(f"{uuid.uuid4()}.db"))
                        self.addCleanup(other.close)
                        dispatcher.record_quota(Role.CLAUDE, Quota(Availability.AVAILABLE, datetime.now(timezone.utc),
                                                                   "test"))

                        def recording(*arguments, **options):
                            (RealDispatcher(other) if elsewhere else dispatcher).record_quota(
                                Role.CLAUDE, Quota(availability, datetime.now(timezone.utc), "test"))
                            return original(*arguments, **options)

                        with self.started_programs(), mock.patch.object(owner, method, recording):
                            task = self.start(dispatcher, self.new_task())
                        self.assertIs(task.pause_reason, PauseReason.INTERRUPTED)
                        self.assertIn(f"quota became {availability.value}", self.details(task)["cause"])
                        self.assertFalse(marker.exists())
                        self.check_file()
                        self.assert_exhausted()

    def test_new_block_waits_while_the_program_is_being_started(self):
        dispatcher, resume, order, threads = self.dispatcher(), process.resume, [], []

        def record() -> None:
            dispatcher.record_quota(Role.CLAUDE, Quota(Availability.CONFIRMED_EXHAUSTED, datetime.now(timezone.utc),
                                                       "test"))
            order.append("recorded")

        def resuming(program) -> None:
            threads.append(threading.Thread(target=record))
            threads[0].start()
            threads[0].join(0.3)
            order.append("started")
            resume(program)

        with mock.patch.object(process, "resume", resuming):
            self.assertIs(self.start(dispatcher, self.new_task()).status, Status.COMPLETED)
        threads[0].join()
        self.assertEqual(order, ["started", "recorded"])
        self.assert_exhausted()

    def test_account_guard_covers_other_processes(self):
        code = (f"from atm_proto import process; process.RUN_NAME = {process.RUN_NAME!r}; "
                "process.GUARD_SECONDS = 0.2\n"
                "try:\n with process.account_guard(): print('acquired')\n"
                "except TimeoutError as error: print(error)\n"
                "else: print('released')")
        for held, expected in ((True, "the account guard is busy"), (False, "acquired\nreleased")):
            with self.subTest(held=held), process.account_guard() if held else contextlib.nullcontext():
                other = subprocess.run([sys.executable, "-B", "-c", code], cwd=Path(real.__file__).parents[1],
                                       capture_output=True, text=True)
                self.assertEqual((other.stdout.strip(), other.stderr, other.returncode), (expected, "", 0))

    def test_unavailable_guard_stops_the_launch_and_keeps_the_block(self):
        busy = mock.patch.object(real, "account_guard", side_effect=TimeoutError)
        original = real.run_process

        def running(*arguments):
            with busy:
                return original(*arguments)

        with self.started_programs() as programs, mock.patch.object(real, "run_process", side_effect=running):
            task = self.launch()
        self.assertEqual((programs, task.pause_reason), ([], PauseReason.INTERRUPTED))
        dispatcher = self.dispatcher()
        with busy, self.assertRaises(TimeoutError):  # neither record could be written, and the caller learns it
            dispatcher.record_quota(Role.CLAUDE, Quota(Availability.CONFIRMED_EXHAUSTED, datetime.now(timezone.utc),
                                                       "test"))
        self.assertIs(dispatcher.quota(Role.CLAUDE).availability, Availability.CONFIRMED_EXHAUSTED)

    def test_limit_survives_a_lost_task_and_an_unwritable_account_record(self):
        """R65-03: rejected limit, the task changes while the answer is read, and the account file cannot be written."""
        def cancel(store: Store, task: str) -> None:
            store.cancel(task)

        def pause(store: Store, task: str) -> None:
            store.pause(task, PauseReason.OWNER)

        def requeue(store: Store, task: str) -> None:
            pause(store, task)
            store.requeue(task)

        denied = mock.patch.object(Path, "write_text", side_effect=PermissionError)
        for change, status in ((cancel, Status.CANCELLED), (pause, Status.PAUSED), (requeue, Status.QUEUED)):
            for writable in (False, True):
                with self.subTest(change=change.__name__, writable=writable):
                    self.new_database()
                    self.forget_account()
                    task, original = self.new_task(), FakeClaude.interpret

                    def changing(*arguments):
                        other = Store(self.path)
                        try:
                            change(other, task)
                        finally:
                            other.close()
                        return original(*arguments)

                    dispatcher = self.dispatcher(FakeClaude(printing(REJECTED, ANSWER)))
                    with mock.patch.object(FakeClaude, "interpret", changing), \
                            contextlib.nullcontext() if writable else denied:
                        self.assertIs(self.start(dispatcher, task).status, status)
                    self.assertEqual(self.path_of(task)[:2], ["queued", "running"])
                    self.check_file()
                    with self.assertRaisesRegex(LaunchBlocked, "exhausted"):
                        self.start(dispatcher, self.new_task())
                    path = self.path
                    self.assert_exhausted()  # ends in a second database, blocked by the account record
                    self.forget_account()
                    self.store.close()
                    self.path = path
                    self.open()
                    self.assert_exhausted_here()  # the first one is blocked by its own journal alone
                    self.assertIs(self.store.get_task(task).status, status)
                    kept = [each for each in self.store.tasks() if each.title.startswith("Exhausted limit")]
                    self.assertEqual(len(kept), 1)
                    self.assertIs(self.details(kept[0])["account_record"], writable)

    def test_unwritable_account_record_blocks_a_second_database(self):
        with mock.patch.object(Path, "write_text", side_effect=PermissionError):
            self.launch(printing(REJECTED, code=1))
        self.new_database()
        self.assertIs(self.dispatcher().quota(Role.CLAUDE).availability, Availability.SUSPECTED_EXHAUSTED)
        with self.assertRaisesRegex(LaunchBlocked, "suspected_exhausted"):
            self.start(self.dispatcher(), self.new_task())

    def test_no_launch_without_a_writable_account_record(self):
        original, task = Path.open, self.new_task()

        def refusing(path, mode="r", *arguments, **options):
            if mode == "x":
                raise PermissionError("private-value")
            return original(path, mode, *arguments, **options)

        with self.started_programs() as programs, mock.patch.object(Path, "open", refusing), \
                self.assertRaisesRegex(LaunchBlocked, "account record cannot be written: PermissionError$"):
            self.start(self.dispatcher(), task)
        self.assertEqual((programs, list(self.root.iterdir())), ([], []))
        self.assertIs(self.store.get_task(task).status, Status.QUEUED)

    def test_changed_account_record_during_the_start_stops_the_launch(self):
        for name, change, cause in (("missing", Path.unlink, "record of this run is missing"),
                                    ("damaged", lambda path: path.write_bytes(b"{"), "became suspected_exhausted")):
            with self.subTest(case=name):
                self.forget_account()
                original = process.Job

                def changing():
                    change(self.root / "exhausted-claude.json")
                    return original()

                with self.started_programs(), mock.patch.object(process, "Job", changing):
                    self.assertIn(cause, self.details(self.launch())["cause"])
        self.assertIs(self.dispatcher().quota(Role.CLAUDE).availability, Availability.SUSPECTED_EXHAUSTED)

    def test_unrecorded_end_blocks_every_database(self):
        """A crash of ATM, or a journal that cannot be written: the claim made before the start stays."""
        for target, method, error in ((real, "run_process", KeyboardInterrupt),
                                      (Store, "_finish", sqlite3.OperationalError)):
            with self.subTest(step=method):
                self.new_database()
                self.forget_account()
                dispatcher = self.dispatcher()
                with mock.patch.object(target, method, side_effect=error), self.assertRaises(error):
                    self.start(dispatcher, self.new_task())
                self.assertIs(dispatcher.quota(Role.CLAUDE).availability, Availability.SUSPECTED_EXHAUSTED)
                self.assert_exhausted()

    def test_reported_block_that_cannot_be_written_is_kept_in_the_journal(self):
        with mock.patch.object(Path, "write_text", side_effect=PermissionError):
            self.dispatcher().record_quota(Role.CLAUDE, Quota(Availability.SUSPECTED_EXHAUSTED,
                                                              datetime.now(timezone.utc), "test"))
        self.reopen()
        self.check_file()
        with self.assertRaisesRegex(LaunchBlocked, "suspected_exhausted"):
            self.start(self.dispatcher(), self.new_task())

    def test_limit_is_kept_if_the_task_cannot_be_checked(self):
        report = f"import sys, time; sys.stdout.buffer.write({lines(REJECTED)!r}); sys.stdout.flush(); time.sleep(60)"
        original = real.run_process

        def failing(*arguments):
            started = time.monotonic()

            def wanted() -> bool:
                if time.monotonic() - started > 2:
                    raise sqlite3.OperationalError("private-value")
                return True

            return original(*arguments[:-1], wanted)

        with mock.patch.object(real, "run_process", side_effect=failing):
            self.assertIs(self.launch(report).pause_reason, PauseReason.CONFIRMED_EXHAUSTED)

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

    @contextlib.contextmanager
    def denied(self, every_file: bool = True):
        """The usual account record cannot be written, or no file in the root at all."""
        original = Path.open

        def refusing(path, mode="r", *arguments, **options):
            if mode == "x":
                raise PermissionError("private-value")
            return original(path, mode, *arguments, **options)

        with mock.patch.object(Path, "write_text", side_effect=PermissionError), \
                mock.patch.object(Path, "open", refusing) if every_file else contextlib.nullcontext():
            yield

    def all_processes_ended(self) -> None:
        """A named Windows object is gone once nobody uses it, so only files and journals are left."""
        process.RUN_NAME = f"Local\\ATM-test-{uuid.uuid4()}"  # restored by setUp's cleanup

    def child(self, code: str, *arguments: object) -> subprocess.Popen:
        """Another ATM process, with a database of its own (the first argument) and the same account.

        `attempt` prints why a launch is refused, or "admitted" if it reaches the point where a program would start.
        """
        prelude = f"""
import sqlite3, sys
from contextlib import nullcontext
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock
from atm_proto import process, real
from atm_proto.models import Availability, Quota, Role
from atm_proto.store import Store
from tests.test_real import FakeClaude, RunTest
process.REAL_LAUNCHES_AVAILABLE, process.RUN_NAME = True, {process.RUN_NAME!r}
real.SANDBOX_ROOT = Path({str(self.root)!r})
store, case = Store(Path(sys.argv[1])), RunTest()
def quota(availability):
    return Quota(availability, datetime.now(timezone.utc), "test")
def attempt():
    task = store.create_task("Task", "Synthetic", Role.CLAUDE).id
    with mock.patch.object(real, "run_process", side_effect=process.NotStarted("admitted")):
        try:
            dispatcher.launch(task, dispatcher.issue_ticket(task, Role.CLAUDE, True))
            print(store.events(task)[-1].details["cause"], flush=True)
        except process.LaunchBlocked as error:
            print(error, flush=True)
"""
        program = subprocess.Popen([sys.executable, "-B", "-c", prelude + code, *map(str, arguments)],
                                   cwd=Path(real.__file__).parents[1], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True)
        self.addCleanup(program.communicate)
        self.addCleanup(program.kill)
        return program

    def answer(self, code: str, *arguments: object) -> str:
        output, errors = self.child(code, *arguments).communicate(timeout=60)
        self.assertEqual(errors, "")
        return output.strip()

    def test_lost_limit_blocks_a_fresh_process_that_opens_another_database(self):
        """R69 H1: no file can be written, all processes end, and the other database is opened first."""
        opened = "dispatcher = real.RealDispatcher(store, [FakeClaude()])\n"
        report = opened + """
case.establish_continuity()
attempt()
sys.stdin.readline()
failing = mock.patch.object(Store, "_add_event", side_effect=sqlite3.OperationalError)
try:
    with case.denied(), failing if sys.argv[2] == "lost" else nullcontext():
        dispatcher.record_quota(Role.CLAUDE, quota(Availability.CONFIRMED_EXHAUSTED))
    print("recorded", flush=True)
except sqlite3.OperationalError:
    print("failed", flush=True)
sys.stdin.readline()
"""
        attempt = opened + "attempt()"
        look = opened + "print(dispatcher.quota(Role.CLAUDE).availability.value)"  # a refused launch writes a record
        for journal, answer in (("kept", "recorded"), ("lost", "failed")):
            with self.subTest(journal=journal):
                self.forget_account()
                self.all_processes_ended()
                first, second = (self.path.with_name(f"{journal}-{name}.db") for name in "ab")
                self.assertEqual(self.answer(attempt, second), real.UNPROVEN)  # nothing has been established
                with self.child(report, first, journal) as reporter:
                    self.assertEqual(reporter.stdout.readline(), "admitted\n")  # so only the lost limit blocks it
                    reporter.stdin.write("\n")
                    reporter.stdin.flush()
                    self.assertEqual(reporter.stdout.readline(), f"{answer}\n")
                    self.assertEqual(self.answer(look, second), "suspected_exhausted")
                    self.assertEqual(list(self.root.glob("*.json")), [])
                    output, errors = reporter.communicate("\n", timeout=60)
                    self.assertEqual((output, errors, reporter.returncode), ("", "", 0))
                self.assertEqual(self.answer(attempt, second), real.UNPROVEN)
                self.assertEqual(self.answer(attempt, self.path.with_name(f"{journal}-c.db")), real.UNPROVEN)
                self.assertIn("confirmed_exhausted" if journal == "kept" else real.UNPROVEN,
                              self.answer(attempt, first))
                self.assertIn("exhausted" if journal == "kept" else real.UNPROVEN, self.answer(attempt, second))

    # Answers each line it reads. An observation counts for one launch, so each launch gets a new one
    OBSERVER = """
case.establish_continuity()
dispatcher = real.RealDispatcher(store, [FakeClaude()])
for command in map(str.strip, sys.stdin):
    if dispatcher.quota(Role.CLAUDE).availability not in real.BLOCKING:
        dispatcher.record_quota(Role.CLAUDE, quota(Availability.AVAILABLE))
    wait, unreadable = process.wait, process._events.get(f"{process.RUN_NAME}-{command}")
    with mock.patch.object(process, "wait", lambda handle, time: 0xFFFFFFFF if handle == unreadable
                           else wait(handle, time)):
        print(dispatcher.quota(Role.CLAUDE).availability.value, process.continuous("claude"), flush=True)
        attempt()
"""

    def ask(self, observer: subprocess.Popen, command: str = "") -> tuple[str, str]:
        observer.stdin.write(f"{command}\n")
        observer.stdin.flush()
        return observer.stdout.readline().strip(), observer.stdout.readline().strip()

    def test_reporter_that_can_change_nothing_leaves_no_other_process_eligible(self):
        """R3 H1: both files and both events fail in one process while another one holds a fresh observation."""
        report = """
dispatcher, change = real.RealDispatcher(store, [FakeClaude()]), process.change_event
tried = []
def refusing(function, name):
    tried.append((function, name.removeprefix(process.RUN_NAME)))
    return False
failing = mock.patch.object(Store, "_add_event", side_effect=sqlite3.OperationalError)
guard = mock.patch.object(process, "account_guard", side_effect=OSError("no guard"))
with case.denied(), mock.patch.object(process, "change_event", refusing), \\
        failing if sys.argv[2] == "lost" else nullcontext(), guard if sys.argv[3] == "True" else nullcontext():
    try:
        dispatcher.record_quota(Role.CLAUDE, quota(Availability.CONFIRMED_EXHAUSTED))
        print("acknowledged", flush=True)
    except real.NotShared:
        print("not shared", flush=True)
assert set(tried) == {("ResetEvent", "-continuity-claude"), ("SetEvent", "-unrecorded-claude")}, tried
print(dispatcher.quota(Role.CLAUDE).availability.value, flush=True)
sys.stdin.readline()
"""
        fresh = "dispatcher = real.RealDispatcher(store, [FakeClaude()]); attempt()"
        for journal, no_guard in (("kept", False), ("lost", False), ("kept", True)):
            with self.subTest(journal=journal, no_guard=no_guard):
                self.forget_account()
                self.all_processes_ended()
                first, second, third = (self.path.with_name(f"{journal}-{no_guard}-{name}.db") for name in "abc")
                with self.child(self.OBSERVER, second) as observer:
                    self.assertEqual(self.ask(observer), ("available True", "admitted"))
                    with self.child(report, first, journal, no_guard) as reporter:
                        self.assertEqual(reporter.stdout.readline(), "not shared\n")
                        self.assertEqual(reporter.stdout.readline(), "confirmed_exhausted\n")
                        self.assertEqual(list(self.root.glob("*.json")), [])  # so no file told the observer
                        self.assertEqual(self.ask(observer), ("unknown False", real.UNPROVEN))
                        self.assertEqual(reporter.communicate("\n", timeout=60), ("", ""))
                    self.assertEqual(self.ask(observer), ("unknown False", real.UNPROVEN))  # the reporter has ended
                    self.assertEqual(self.answer(fresh, third), real.UNPROVEN)
                    self.assertEqual(observer.communicate(timeout=60), ("", ""))
                self.assertEqual(self.answer(fresh, second), real.UNPROVEN)  # after all processes have ended
                if journal == "kept":
                    self.assertIn("confirmed_exhausted", self.answer(fresh, first))
                    self.assertIn("confirmed_exhausted", self.answer(fresh, third))  # restored from that journal

    def test_failed_read_of_any_shared_event_blocks_a_running_process(self):
        """R3 H1: Windows answers WAIT_FAILED for one event in a process that could launch otherwise."""
        with self.child(self.OBSERVER, self.path.with_name("reader.db")) as observer:
            for name, state in (("continuity-claude", "unknown False"), ("several", "unknown False"),
                                ("unrecorded-claude", "suspected_exhausted False")):  # last, because it stays blocked
                with self.subTest(event=name):
                    self.assertEqual(self.ask(observer), ("available True", "admitted"))
                    availability, reasons = self.ask(observer, name)
                    self.assertEqual(availability, state)
                    self.assertIn(real.UNPROVEN, reasons)
            self.assertEqual(observer.communicate(timeout=60), ("", ""))

    def test_only_two_answers_of_a_wait_are_understood(self):
        event = process.shared_event(f"{process.RUN_NAME}-unrecorded-claude")
        dispatcher = self.dispatcher()
        for result in (0xFFFFFFFF, process.WAIT_ABANDONED, 1, 0x101, 0xC0):
            with self.subTest(result=result), mock.patch.object(process, "wait", return_value=result):
                with self.assertRaisesRegex(OSError, "could not be read"):
                    process.is_set(event)
                self.assertFalse(process.continuous("claude"))
                with self.assertRaises(OSError):
                    process.latch("claude")
                self.assertIs(dispatcher.quota(Role.CLAUDE).availability, Availability.SUSPECTED_EXHAUSTED)
        for result, expected in ((0, True), (0x102, False)):
            with mock.patch.object(process, "wait", return_value=result):
                self.assertIs(process.is_set(event), expected)
        for result, error in ((0x102, TimeoutError), (0xFFFFFFFF, OSError), (1, OSError)):
            with self.subTest(guard=result), mock.patch.object(process, "wait", return_value=result), \
                    self.assertRaises(OSError) as caught, process.account_guard():
                self.fail("the guard was not taken")
            self.assertIs(type(caught.exception), error)
        with mock.patch.object(process, "wait", return_value=0xFFFFFFFF), self.assertRaises(OSError):
            process.wait_for_handoff()  # and does not try for ever

    def test_process_that_cannot_announce_itself_can_do_nothing(self):
        """Then it cannot report a limit either, so the process that runs already may rely on its proof."""
        code = """
for name, broken in (("change_event", lambda function, name: False), ("wait", lambda handle, time: 0xFFFFFFFF),
                     ("shared_event", mock.Mock(side_effect=OSError("refused")))):
    with mock.patch.object(process, name, broken):
        try:
            real.RealDispatcher(store)
            print("opened")
        except process.LaunchBlocked:
            print("refused")
"""
        with self.child(self.OBSERVER, self.path.with_name("one.db")) as observer:
            self.assertEqual(self.ask(observer), ("available True", "admitted"))
            self.assertEqual(self.answer(code, self.path.with_name("two.db")).split(), ["refused"] * 3)
            self.assertEqual(self.ask(observer), ("available True", "admitted"))
            self.assertEqual(self.answer("real.RealDispatcher(store)", self.path.with_name("two.db")), "")
            self.assertEqual(self.ask(observer), ("unknown False", real.UNPROVEN))
            self.assertEqual(observer.communicate(timeout=60), ("", ""))

    def test_proof_does_not_outlive_the_process_that_used_atm_first(self):
        """The one that established it still runs, but has only opened the event and never used ATM."""
        attempt = "dispatcher = real.RealDispatcher(store, [FakeClaude()]); attempt()"
        with self.child("case.establish_continuity(); print('set', flush=True); sys.stdin.readline()",
                        self.path.with_name("holder.db")) as holder:
            self.assertEqual(holder.stdout.readline(), "set\n")
            self.assertEqual(self.answer(attempt, self.path.with_name("one.db")), "admitted")
            self.assertEqual(self.answer(attempt, self.path.with_name("two.db")), real.UNPROVEN)
            self.assertEqual(holder.communicate("\n", timeout=60), ("", ""))

    def test_unshared_limit_of_a_run_or_a_recovery_is_reported(self):
        """The caller gets an error, after everything that could be written was written."""
        for output, reason in ((lines(REJECTED), PauseReason.CONFIRMED_EXHAUSTED), (b"", PauseReason.INTERRUPTED)):
            for claim in (True, False):
                with self.subTest(reason=reason, claim=claim):
                    self.all_processes_ended()
                    self.establish_continuity()
                    self.new_database()
                    self.forget_account()
                    task = self.new_task()

                    def ending(*arguments):
                        if not claim:
                            self.forget_account()
                        broken.enter_context(self.denied())
                        broken.enter_context(mock.patch.object(process, "change_event", return_value=False))
                        return process.Finished(1, output)

                    with contextlib.ExitStack() as broken, mock.patch.object(real, "run_process", side_effect=ending):
                        # The record made before the start blocks the other databases, as long as it is there
                        with contextlib.nullcontext() if claim else self.assertRaises(real.NotShared):
                            self.start(self.dispatcher(), task)
                    self.assertIs(self.store.get_task(task).pause_reason, reason)
                    self.check_file()
        task = self.new_task()
        self.store._start(task, {"agent": "claude", "emulated": False})
        with self.denied(), mock.patch.object(process, "change_event", return_value=False), \
                self.assertRaises(real.NotShared):
            self.dispatcher().recover(task)
        self.assertIs(self.store.get_task(task).pause_reason, PauseReason.INTERRUPTED)
        self.assertIs(RealDispatcher(self.store).quota(Role.CLAUDE).availability, Availability.SUSPECTED_EXHAUSTED)

    def test_continuity_is_checked_at_every_step(self):
        marker = self.path.with_name("ran")
        code = f"open({str(marker)!r}, 'w').close();" + Fake.code
        original, established = process.continuous, process.RUN_NAME
        for step, programs in ((1, 0), (2, 0), (3, 0), (4, 1)):  # the check, the claim and both gates
            with self.subTest(step=step):
                process.RUN_NAME = established
                self.new_database()
                calls = []

                def losing(role: str) -> bool:
                    calls.append(role)
                    if len(calls) == step:
                        self.all_processes_ended()
                    return original(role)

                task, dispatcher = self.new_task(), self.dispatcher(FakeClaude(code))
                with self.started_programs() as started, mock.patch.object(process, "continuous", losing):
                    if step < 3:
                        with self.assertRaisesRegex(LaunchBlocked, f"^{real.UNPROVEN}$"):
                            self.start(dispatcher, task)
                    else:
                        self.assertEqual(self.details(self.start(dispatcher, task))["cause"], real.UNPROVEN)
                self.assertEqual((len(calls), len(started), marker.exists()), (step, programs, False))
        with mock.patch.object(process, "shared_event", side_effect=OSError):
            self.assertFalse(original("claude"))

    def late_report(self) -> subprocess.Popen:
        """Another process that cannot get the guard. It is still waiting for it when this returns.

        It reports each step, so the order does not depend on how long anything takes.
        """
        code = f"""
import sys
from datetime import datetime, timezone
from pathlib import Path
from atm_proto import process, real
from atm_proto.models import Availability, Quota, Role
from atm_proto.store import Store
process.RUN_NAME, process.GUARD_SECONDS = {process.RUN_NAME!r}, 0.05
real.SANDBOX_ROOT = Path({str(self.root)!r})
guard, told = process.account_guard, []
def waiting():
    if not told:
        print("written", flush=True)
    if len(told) == 1:
        print("waiting", flush=True)  # one whole attempt has failed, and it has not returned
    told.append(True)
    return guard()
process.account_guard = waiting  # used only to wait: the dispatcher has its own reference
dispatcher = real.RealDispatcher(Store(Path({str(self.path.with_name(f"{uuid.uuid4()}.db"))!r})))
dispatcher.record_quota(Role.CLAUDE, Quota(Availability.CONFIRMED_EXHAUSTED, datetime.now(timezone.utc), "test"))
print("returned", flush=True)
"""
        reporter = subprocess.Popen([sys.executable, "-B", "-c", code], cwd=Path(real.__file__).parents[1],
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(reporter.communicate)
        self.addCleanup(reporter.kill)
        self.assertEqual(reporter.stdout.readline(), "written\n")
        self.assertEqual(len(list(self.root.glob("exhausted-claude-*.json"))), 1)
        self.assertEqual(reporter.stdout.readline(), "waiting\n")
        return reporter

    def test_block_written_without_the_guard_is_ordered_with_the_start(self):
        """R69 H3a: before the last quota check it stops the start. After it, its writer waits for the start."""
        marker = self.path.with_name("ran")
        code = f"open({str(marker)!r}, 'w').close();" + Fake.code
        resume, begin, check, reporters, armed = process.resume, process.Streams.start, real.check_sandbox, [], []

        def beginning(*arguments) -> None:
            begin(*arguments)
            armed.append(True)  # the next check of the folder is part of the last gate, which holds the guard

        def before(*arguments) -> None:
            check(*arguments)
            if armed:
                reporters.append(self.late_report())

        with mock.patch.object(process.Streams, "start", beginning), mock.patch.object(real, "check_sandbox", before):
            task = self.start(self.dispatcher(FakeClaude(code)), self.new_task())
        self.assertIn("quota became suspected_exhausted", self.details(task)["cause"])
        self.assertFalse(marker.exists())
        self.assertEqual(reporters.pop().communicate(timeout=60), ("returned\n", ""))
        self.assert_exhausted()

        self.all_processes_ended()  # another process has used ATM, and that alone withdraws the proof
        self.establish_continuity()
        self.new_database()
        self.forget_account()

        def after(program) -> None:
            reporters.append(self.late_report())
            resume(program)

        with mock.patch.object(process, "resume", after):
            self.assertIs(self.start(self.dispatcher(FakeClaude(code)), self.new_task()).status, Status.COMPLETED)
        self.assertTrue(marker.exists())
        self.assertEqual(reporters.pop().communicate(timeout=60), ("returned\n", ""))
        self.assert_exhausted()

    def test_wait_for_the_start_that_is_refused_withdraws_the_proof(self):
        failed = mock.patch.object(process, "account_guard", side_effect=OSError("no guard"))
        with mock.patch.object(real, "account_guard", side_effect=TimeoutError), failed, \
                self.assertRaisesRegex(OSError, "no guard"):
            self.dispatcher().record_quota(Role.CLAUDE, Quota(Availability.CONFIRMED_EXHAUSTED,
                                                              datetime.now(timezone.utc), "test"))
        self.assertFalse(process.continuous("claude"))
        self.assertFalse(process.is_set(process.shared_event(f"{process.RUN_NAME}-continuity-claude")))
        self.assertTrue(process.continuous("codex"))

    def test_failed_record_of_a_limit_survives_every_end_of_a_run(self):
        """R67 H1: reported during a run, by its own dispatcher or for another database, but not writable."""
        def cancelled(task: str) -> process.Finished:
            self.cancel(task)
            return process.Finished(1, b"", "cancelled")

        ends = {"success": (lambda task: process.Finished(0, lines(ANSWER)), Status.COMPLETED),
                "failure": (lambda task: process.Finished(1, lines(ERROR)), Status.PAUSED),
                "interruption": (lambda task: process.Finished(1, b"", "timeout"), Status.PAUSED),
                "cancellation": (cancelled, Status.CANCELLED)}
        for name, (end, status) in ends.items():
            for elsewhere in (False, True):
                for every_file in (False, True):
                    with self.subTest(end=name, elsewhere=elsewhere, every_file=every_file):
                        self.new_database()
                        self.all_processes_ended()
                        self.establish_continuity()
                        self.forget_account()
                        dispatcher, task = self.dispatcher(), self.new_task()
                        other = Store(self.path.with_name(f"{uuid.uuid4()}.db"))
                        self.addCleanup(other.close)

                        def running(*arguments):
                            with self.denied(every_file):
                                (RealDispatcher(other) if elsewhere else dispatcher).record_quota(Role.CLAUDE, Quota(
                                    Availability.CONFIRMED_EXHAUSTED, datetime.now(timezone.utc), "test"))
                            return end(task)

                        with mock.patch.object(real, "run_process", side_effect=running):
                            self.assertIs(self.start(dispatcher, task).status, status)
                        self.all_processes_ended()
                        self.new_database()  # only a file can block it, and nothing has written one since the run
                        self.assertIs(self.dispatcher().quota(Role.CLAUDE).availability,
                                      Availability.SUSPECTED_EXHAUSTED)
                        self.assert_exhausted()

    def test_limit_without_any_file_blocks_other_databases_and_processes(self):
        first = self.dispatcher()
        with self.denied():
            first.record_quota(Role.CLAUDE, Quota(Availability.CONFIRMED_EXHAUSTED, datetime.now(timezone.utc), "test"))
        self.assertEqual(list(self.root.glob("*.json")), [])
        path = self.path
        self.assertIs(RealDispatcher(self.store).quota(Role.CLAUDE).availability, Availability.CONFIRMED_EXHAUSTED)
        self.new_database()
        self.assertIs(self.dispatcher().quota(Role.CLAUDE).availability, Availability.SUSPECTED_EXHAUSTED)
        self.assertIs(self.dispatcher().quota(Role.CODEX).availability, Availability.UNKNOWN)
        code = (f"from atm_proto import process; process.RUN_NAME = {process.RUN_NAME!r}; "
                "print(process.latch('claude'), process.latch('codex'))")
        other = subprocess.run([sys.executable, "-B", "-c", code], cwd=Path(real.__file__).parents[1],
                               capture_output=True, text=True)
        self.assertEqual((other.stdout.strip(), other.stderr), ("True False", ""))
        self.all_processes_ended()
        self.store.close()
        self.path = path
        self.open()
        self.assert_exhausted()  # a refused launch in the first database writes the record for the others

    def test_limit_is_shared_although_the_guard_is_unavailable(self):
        with mock.patch.object(real, "account_guard", side_effect=TimeoutError), self.assertRaises(TimeoutError):
            self.dispatcher().record_quota(Role.CLAUDE, Quota(Availability.CONFIRMED_EXHAUSTED,
                                                              datetime.now(timezone.utc), "test"))
        self.assert_exhausted()

    def test_unusable_latch_or_root_blocks(self):
        for owner, name in ((process, "latch"), (real.os, "listdir")):
            with self.subTest(name=name), mock.patch.object(owner, name, side_effect=PermissionError):
                self.assertIs(self.dispatcher().quota(Role.CLAUDE).availability, Availability.SUSPECTED_EXHAUSTED)
        self.assertIs(self.dispatcher().quota(Role.CLAUDE).availability, Availability.UNKNOWN)

    def test_answer_of_a_program_that_atm_ended_is_never_complete(self):
        """An error answer fits the exit code that ATM itself causes, but more output could have followed."""
        self.new_database()
        code = f"import sys, time; sys.stdout.buffer.write({lines(ERROR)!r}); sys.stdout.flush(); time.sleep(60)"
        task = self.launch(code, timeout=2)
        self.assertEqual((task.pause_reason, self.details(task)["cause"]), (PauseReason.INTERRUPTED, "timeout"))
        self.assert_exhausted()

    def test_observation_cannot_replace_the_missing_proof(self):
        for lose in (self.all_processes_ended, lambda: process.latch("claude", block=True)):
            with self.subTest(lose=lose):
                self.new_database()
                dispatcher, task = self.dispatcher(), self.new_task()
                dispatcher.record_quota(Role.CLAUDE, Quota(Availability.AVAILABLE, datetime.now(timezone.utc), "test"))
                self.assertIs(dispatcher.quota(Role.CLAUDE).availability, Availability.AVAILABLE)
                lose()
                self.assertIsNot(dispatcher.quota(Role.CLAUDE).availability, Availability.AVAILABLE)
                with self.assertRaisesRegex(LaunchBlocked, real.UNPROVEN):
                    dispatcher.launch(task, dispatcher.issue_ticket(task, Role.CLAUDE, True))
                self.all_processes_ended()
                self.establish_continuity()

    def test_nothing_in_atm_gives_the_missing_proof(self):
        """Every public method of the dispatcher, what the window calls, and the one place that sets events."""
        self.all_processes_ended()
        controller = Controller()
        self.addCleanup(controller.close)
        controller.open(self.path.with_name("window.db"), create=True)
        with mock.patch.object(real, "run_process", side_effect=AssertionError("a program was started")):
            for role in Role:
                shown = controller.create_task("Task", "", role.value)
                controller.record_quota(role.value, "available", "", False)
                self.assertIn(real.UNPROVEN, controller.check_real(shown.id))
                controller.dispatch(shown.id)
                dispatcher, task = self.dispatcher(FakeClaude(), FakeCodex()), self.new_task(role)
                dispatcher.record_quota(role, Quota(Availability.AVAILABLE, datetime.now(timezone.utc), "test"))
                ticket = dispatcher.issue_ticket(task, role, True)
                self.assertIn(real.UNPROVEN, dispatcher.blocks(task))
                with self.assertRaisesRegex(LaunchBlocked, real.UNPROVEN):
                    dispatcher.launch(task, ticket)
                self.store._start(task, {"agent": role.value, "emulated": False})
                dispatcher.recover(task)
                dispatcher.record_quota(role, Quota(Availability.CONFIRMED_EXHAUSTED, datetime.now(timezone.utc), "x"))
                self.assertFalse(process.is_set(process.shared_event(f"{process.RUN_NAME}-continuity-{role.value}")))
        source = {path.name: path.read_text("utf-8") for path in Path(real.__file__).parent.glob("*.py")}
        self.assertEqual({name: text.count('"SetEvent"') for name, text in source.items() if "SetEvent" in text},
                         {"process.py": 2})  # what blocks: a lost limit, and a second process
        self.assertIn('change_event("SetEvent", name)]', source["process.py"])
        self.assertIn('change_event("SetEvent", several)', source["process.py"])
        self.assertEqual({name: text.count("run_process(") for name, text in source.items() if "run_process(" in text},
                         {"process.py": 1, "real.py": 1})  # its definition, and the one call behind both gates
        self.assertEqual([name for name, text in source.items() if "Popen(" in text], ["process.py"])

    def test_each_shared_event_is_changed_although_the_other_fails(self):
        change, names = process.change_event, {"ResetEvent": "continuity", "SetEvent": "unrecorded"}
        for refused in names:
            with self.subTest(refused=refused):
                self.all_processes_ended()
                self.establish_continuity()
                with mock.patch.object(process, "change_event",
                                       lambda function, name: function != refused and change(function, name)), \
                        self.assertRaises(OSError):
                    process.latch("claude", block=True)
                proof, lost = (process.is_set(process.shared_event(f"{process.RUN_NAME}-{name}-claude"))
                               for name in names.values())
                self.assertEqual((proof, lost), (refused == "ResetEvent", refused == "ResetEvent"))

    def test_suspicion_does_not_replace_a_confirmed_record(self):
        dispatcher, now = self.dispatcher(), datetime.now(timezone.utc)
        for availability in (Availability.CONFIRMED_EXHAUSTED, Availability.SUSPECTED_EXHAUSTED):
            dispatcher.record_quota(Role.CLAUDE, Quota(availability, now, "test"))
        self.new_database()
        self.assertIs(self.dispatcher().quota(Role.CLAUDE).availability, Availability.CONFIRMED_EXHAUSTED)

    def test_recovery_restores_a_lost_record(self):
        dispatcher, task = self.dispatcher(), self.new_task()
        with mock.patch.object(real, "run_process", side_effect=KeyboardInterrupt), \
                self.assertRaises(KeyboardInterrupt):
            self.start(dispatcher, task)
        self.forget_account()
        self.reopen()
        self.assertIs(self.dispatcher().recover(task).pause_reason, PauseReason.INTERRUPTED)
        self.check_file()
        path = self.path
        self.assert_exhausted()
        self.forget_account()
        self.store.close()
        self.path = path
        self.open()
        with self.assertRaisesRegex(LaunchBlocked, "suspected_exhausted"):  # by its own journal alone
            self.start(self.dispatcher(), self.new_task())

    def test_unclear_output_keeps_the_account_blocked(self):
        """R67 H2 and M2, R69 H2 and H4: only a complete and consistent answer shows that no limit was missed."""
        escaped = (b'{"type": "rate_limit_event", "rate_limit_info": '
                   b'{"status": "reje\\u0063ted", "status": "allowed"}}\n' + lines(ANSWER))
        interrupted, suspected = PauseReason.INTERRUPTED, PauseReason.SUSPECTED_EXHAUSTED
        cases = {"escaped rejection": (escaped, "", False, suspected, True),
                 "malformed count": (lines({**ANSWER, "num_turns": 1.5}), "", False, interrupted, True),
                 "malformed denial": (lines({**ANSWER, "permission_denials": [42]}), "", False, interrupted, True),
                 "two results": (lines(ANSWER, ANSWER), "", False, interrupted, True),
                 "cut line at a timeout": (b'{"type": "rate_lim', "timeout", False, interrupted, True),
                 "malformed at a timeout": (lines({**ANSWER, "num_turns": -1}), "timeout", False, interrupted, True),
                 "lost output": (lines(ANSWER), "too much output", True, interrupted, True),
                 "no result": (b"", "", False, interrupted, True),
                 "no result at a timeout": (b"", "timeout", False, interrupted, True),
                 "only a limit record": (lines(ALLOWED), "timeout", False, interrupted, True),
                 "two answers at a timeout": (lines(ANSWER, ANSWER), "timeout", False, interrupted, True),
                 "error, then an answer": (lines({"type": "error"}, ANSWER), "timeout", False, interrupted, True),
                 "cancelled": (lines(ALLOWED), "cancelled", False, interrupted, True),
                 "vertical tab": (lines(ANSWER) + b"\n\x0b", "", False, interrupted, True),
                 "assistant with an error": (lines({"type": "assistant", "is_error": True}, ANSWER), "", False,
                                             interrupted, True),
                 "whole answer, prompt not taken": (lines(ANSWER), "short prompt", False, interrupted, False)}
        for name, (output, stopped, lost, reason, blocked) in cases.items():
            with self.subTest(case=name):
                self.new_database()
                self.forget_account()
                finished = process.Finished(0, output, stopped, lost)
                with mock.patch.object(real, "run_process", return_value=finished):
                    self.assertIs(self.launch().pause_reason, reason)
                if blocked:
                    self.assert_exhausted()
                else:
                    self.assertIs(self.dispatcher().quota(Role.CLAUDE).availability, Availability.UNKNOWN)
        self.new_database()
        self.forget_account()
        with mock.patch.object(real, "run_process", side_effect=process.NotStarted("refused")):
            self.assertEqual(self.details(self.launch())["cause"], "refused")
        self.new_database()  # nothing ran, so nothing can have been missed
        self.assertIs(self.dispatcher().quota(Role.CLAUDE).availability, Availability.UNKNOWN)

    def test_invalid_white_space_never_completes_a_task(self):
        """R69 H4, with a program: from its output to the journal and another database."""
        for byte in (b"\x0b", b"\x0c", b"\x1c", b"\x85", b"\xa0", b"\x00", b"\xef\xbb\xbf"):
            for output in (lines(ANSWER) + b"\n" + byte, byte + lines(ANSWER), lines(ANSWER) + byte + b"\n"):
                with self.subTest(output=output):
                    self.new_database()
                    self.forget_account()
                    finished = process.Finished(0, output)
                    with mock.patch.object(real, "run_process", return_value=finished):
                        task = self.launch()
                    self.assertEqual((task.status, task.pause_reason, task.result),
                                     (Status.PAUSED, PauseReason.INTERRUPTED, None))
                    self.assertNotIn("completed", self.path_of(task.id))
        self.assert_exhausted()
        self.new_database()
        self.forget_account()
        output = lines(ANSWER) + b"\n\x0b"
        self.assertIs(self.launch(f"import sys; sys.stdout.buffer.write({output!r})").status, Status.PAUSED)
        self.assert_exhausted()

    def test_error_after_the_start_keeps_the_account_blocked(self):
        original = process.resume

        def failing(program) -> None:
            original(program)
            program.poll = mock.Mock(side_effect=[ValueError("private-value"), *[None] * 9])

        with mock.patch.object(process, "resume", failing):
            task = self.launch()
        self.assertEqual(self.details(task)["cause"], "the program could not be run: ValueError")
        self.assert_exhausted()

    def test_permission_that_expires_during_the_last_checks(self):
        """R67 H3: the clocks move only while one of the checks around the start is at work."""
        marker = self.path.with_name("ran")
        code = f"open({str(marker)!r}, 'w').close();" + Fake.code
        checks = ((RealDispatcher, "_live"), (RealDispatcher, "_from_history"), (RealDispatcher, "_from_account"),
                  (Path, "read_text"), (real, "identity"), (real, "check_sandbox"))
        for gate, (owner, method) in ((gate, check) for gate in (1, 2) for check in checks):
            for accept, step, cause in ((True, timedelta(minutes=3), "permission expired"),
                                        (False, timedelta(minutes=6), "observation became stale")):
                with self.subTest(gate=gate, check=method, cause=cause):
                    self.new_database()
                    self.forget_account()
                    started = (real, "run_process") if gate == 1 else (process.Streams, "start")
                    now, armed = [datetime.now(timezone.utc), 1000.0], []

                    class Clock(datetime):
                        @classmethod
                        def now(cls, tz=None):
                            return now[0]

                    def arming(*arguments, begin=getattr(*started)):  # the next check is part of the gate
                        if gate == 1:
                            armed.append(True)
                        result = begin(*arguments)
                        if gate == 2:
                            armed.append(True)
                        return result

                    original = getattr(owner, method)

                    def slow(*arguments, **options):
                        result = original(*arguments, **options)
                        if armed:
                            armed.clear()
                            now[:] = now[0] + step, now[1] + (step.total_seconds() if accept else 0)
                        return result

                    dispatcher, task = self.dispatcher(FakeClaude(code)), self.new_task()
                    if not accept:
                        dispatcher.record_quota(Role.CLAUDE, Quota(Availability.AVAILABLE, now[0], "test"))
                    with self.started_programs() as programs, mock.patch.object(real, "datetime", Clock), \
                            mock.patch.object(real.time, "monotonic", lambda: now[1]), \
                            mock.patch.object(*started, arming), \
                            mock.patch.object(owner, method, slow):
                        result = dispatcher.launch(task, dispatcher.issue_ticket(task, Role.CLAUDE, accept))
                    self.assertEqual((len(programs), armed), (gate - 1, []))
                    self.assertIs(result.pause_reason, PauseReason.INTERRUPTED)
                    self.assertIn(cause, self.details(result)["cause"])
                    self.assertFalse(marker.exists())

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


class JournalTest(StoreCase):
    """Histories that no dispatcher could have written. They need no program, so they run on every system."""

    def begin(self, role: Role = Role.CLAUDE, task: str | None = None, ago: float = 0, **changes) -> str:
        task, now = task or self.new_task(role), datetime.now(timezone.utc)
        self.store._start(task, {"agent": role.value, "emulated": False, "quota_override": True, "quota": Quota(
            Availability.UNKNOWN, now, "test").as_dict(), "ticket_at": utc_text(now - timedelta(seconds=ago)),
            **changes})
        return task

    def limit(self, task: str) -> None:
        run = self.store.events(task)[-1].id
        self.store.pause(task, PauseReason.CONFIRMED_EXHAUSTED, {
            "real_run": run, "exhausted_agent": self.store.get_task(task).role.value, "limit_type": "x",
            "account_record": True, "observation": Quota(Availability.CONFIRMED_EXHAUSTED, datetime.now(timezone.utc),
                                                         "test").as_dict()})

    def interrupt(self, task: str, exit_code: int | None = None) -> None:
        self.store.pause(task, PauseReason.INTERRUPTED, {
            "real_run": self.store.events(task)[-1].id, "cause": "test", "exit_code": exit_code})

    def check(self, message: str = "") -> None:
        """Open it as the window does. A refused file keeps its bytes and the current session."""
        self.store.close()
        before, controller = self.path.read_bytes(), Controller()
        self.addCleanup(controller.close)
        controller.open(self.path.with_name(f"{uuid.uuid4()}.db"), create=True)
        session = controller.store
        if message:
            with self.assertRaisesRegex(ValueError, f"damaged or incomplete.*{message}"):
                controller.open(self.path, create=False)
            self.assertIs(controller.store, session)
        else:
            controller.open(self.path, create=False)
        self.assertEqual(self.path.read_bytes(), before)
        controller.close()
        self.path = self.path.with_name(f"{uuid.uuid4()}.db")
        self.open()

    def test_real_codex_run_is_refused(self):
        self.begin(Role.CODEX)
        self.check("codex may not have a real run")

    def test_real_run_after_an_exhausted_limit_is_refused(self):
        def same_task(task: str) -> None:
            self.store.requeue(task)
            self.begin(task=task)

        def other_task(task: str) -> None:
            self.begin()

        def after_an_end(task: str) -> None:
            self.store.requeue(task)
            self.store.cancel(task)
            self.interrupt(self.begin())

        for again in (same_task, other_task, after_an_end):
            with self.subTest(again=again.__name__):
                task = self.begin()
                self.limit(task)
                again(task)
                self.check("started after the exhausted limit in event 3")
        self.store.pause(self.new_task(), PauseReason.SUSPECTED_EXHAUSTED, {"exhausted_agent": "claude"})
        self.begin()
        self.check("started after the exhausted limit in event 2")

    def test_histories_that_stay_valid(self):
        early, task = self.begin(), self.begin()
        self.limit(task)
        self.interrupt(early)  # it began before the limit
        self.store.requeue(task)
        self.orchestrator().dispatch(task)  # an emulator, which the limit of a real CLI does not concern
        self.check()
        blocked = self.new_task()
        self.orchestrator(availability=Availability.CONFIRMED_EXHAUSTED).dispatch(blocked)  # simulated
        self.store.pause(self.new_task(), PauseReason.CONFIRMED_EXHAUSTED, {"note": "manual"})
        self.interrupt(self.begin())
        self.check()

    def test_late_start_must_end_without_a_program(self):
        now = datetime.now(timezone.utc)
        stale = {"ago": 0, "quota_override": False, "quota": Quota(Availability.AVAILABLE, now - timedelta(
            seconds=310), "test").as_dict()}
        endings = {"completed": lambda task: self.store._finish(task, self.store.events(task)[-1].id,
                                                                real.EmulatorResult(True, "done")),
                   "failed": lambda task: self.store._finish(task, self.store.events(task)[-1].id,
                                                             real.EmulatorResult(False, "broken")),
                   "limit": self.limit, "exit code": lambda task: self.interrupt(task, 0), "none": lambda task: None}
        allowed = {"interrupted": self.interrupt, "cancelled": lambda task: self.store.cancel(task),
                   "manual pause": lambda task: self.store.pause(task, PauseReason.OWNER)}
        for name, late in (("ticket", {"ago": 125}), ("quota", stale)):
            for ending, end in {**endings, **allowed}.items():
                with self.subTest(late=name, ending=ending):
                    end(self.begin(**late))
                    self.check("" if ending in allowed else "without a valid permission")
        self.interrupt(self.begin(ago=200))
        self.check("wrong times")


class StreamsTest(unittest.TestCase):
    def test_only_a_whole_prompt_counts(self):
        class Pipe(io.BytesIO):
            def __init__(self, count) -> None:
                super().__init__()
                self.count = count

            def write(self, data):
                super().write(data)
                return self.count

        for count in (0, 1, 5, 7, None, 6):
            with self.subTest(count=count):
                program = SimpleNamespace(stdin=Pipe(count), stdout=io.BytesIO(b"out"), stderr=io.BytesIO())
                streams = process.Streams(program)
                streams.start(b"prompt")
                self.assertEqual(streams.finish(),
                                 "" if count == 6 else "the program did not take the whole prompt")
                self.assertTrue(program.stdin.closed and program.stdout.closed and program.stderr.closed)


    def test_output_up_to_the_cap_is_kept(self):
        """R67 H2: a limit in the same read that crosses the cap, just before, at and after it."""
        report, cap = lines(REJECTED) + b"\n", process.MAX_OUTPUT
        confirmed, suspected = Kind.CONFIRMED_EXHAUSTED, Kind.SUSPECTED_EXHAUSTED
        for start, kind in ((983_041, confirmed), (cap - len(report) - 1, confirmed), (cap - len(report), confirmed),
                            (cap - len(report) + 1, confirmed), (cap - len(report) + 3, suspected),
                            (cap - 1, Kind.AMBIGUOUS), (cap, Kind.AMBIGUOUS), (cap + 1, Kind.AMBIGUOUS)):
            with self.subTest(start=start):
                output = b" " * (start - 1) + b"\n" + report + b" " * 20_000
                program = SimpleNamespace(stdin=io.BytesIO(), stdout=io.BytesIO(output), stderr=io.BytesIO())
                streams = process.Streams(program)
                streams.start(b"")
                streams.finish()
                self.assertEqual(bytes(streams.output), output[:cap])
                self.assertTrue(streams.full.is_set() and streams.lost)
                outcome = ClaudeCode().interpret_stopped("too much output", 1, bytes(streams.output), streams.lost)
                self.assertIs(outcome.kind, kind)
                self.assertTrue(outcome.unresolved or kind is not Kind.AMBIGUOUS)

    def test_exactly_full_output_is_not_lost(self):
        program = SimpleNamespace(stdin=io.BytesIO(), stdout=io.BytesIO(b"x" * process.MAX_OUTPUT), stderr=io.BytesIO())
        streams = process.Streams(program)
        streams.start(b"")
        self.assertEqual((streams.finish(), streams.lost, len(streams.output)), ("", False, process.MAX_OUTPUT))


class AdapterTest(unittest.TestCase):
    def test_a_stop_is_never_less_strict_than_a_normal_end(self):
        start = {"type": "system", "subtype": "init"}
        for events in ((), (start,), (ALLOWED,), (ANSWER,), (ERROR,), (ANSWER, ANSWER), (ANSWER, ERROR),
                       (ERROR, ANSWER), ({"type": "error"}, ANSWER), (ANSWER, {"type": "error"}),
                       (ANSWER, start), (REJECTED, ANSWER),
                       (start, ALLOWED, ANSWER), ({"type": "other"}, ANSWER)):
            for code in (0, 1, None):
                with self.subTest(events=events, code=code):
                    normal = ClaudeCode().interpret(code, lines(*events))
                    stopped = ClaudeCode().interpret_stopped("timeout", code, lines(*events), False)
                    self.assertIsNot(stopped.kind, Kind.SUCCESS)
                    self.assertEqual(normal.unresolved, normal.kind is Kind.AMBIGUOUS)
                    self.assertEqual(stopped.unresolved, normal.unresolved)
                    self.assertTrue(ClaudeCode().interpret_stopped("x", code, lines(*events), True).unresolved
                                    or events[0] is REJECTED)

    def test_only_one_combination_is_a_complete_answer(self):
        """R3 M1: every other combination of the fields that say how a run ended leaves the quota unresolved."""
        for code in (0, 1, -1, None):
            for failed in (False, True):
                for subtype in ("success", "error_max_turns", "error_during_execution", "other"):
                    for change in ({}, {"errors": ["x"]}, {"api_error_status": 500}, {"terminal_reason": "aborted"},
                                   {"stop_reason": "max_tokens"}):
                        for events in ((), (ALLOWED,), ({"type": "error"},), ({"type": "assistant"},)):
                            result = {**ANSWER, "is_error": failed, "subtype": subtype, **change}
                            with self.subTest(code=code, result=result, events=events):
                                outcome = ClaudeCode().interpret(code, lines(*events, result))
                                complete = (code, failed, subtype, change) == (0, False, "success", {}) and (
                                    {"type": "error"} not in events)
                                self.assertEqual((outcome.kind, outcome.unresolved), (
                                    Kind.SUCCESS if complete else Kind.AMBIGUOUS, not complete))

    def test_unknown_records_are_refused(self):
        """R69 H4: a record or field that no material of this project describes."""
        text = {"type": "item.completed", "item": {"type": "agent_message", "text": "ok"}}
        done, start = {"type": "turn.completed"}, {"type": "system", "subtype": "init", "session_id": "s"}
        self.assertIs(ClaudeCode().interpret(0, lines(start, {"type": "assistant"}, ANSWER)).kind, Kind.SUCCESS)
        self.assertIs(CodexCli().interpret(0, lines(text, done)).kind, Kind.SUCCESS)
        for event in ({"type": "assistant", "is_error": True}, {"type": "assistant", "is_error": False},
                      {"type": "assistant", "message": {}}, {"type": "user"}, {"type": "other"}, {"type": ""},
                      {"type": "system"} | {"subtype": "error"}, {**start, "is_error": True}, {**start, "other": 1}):
            with self.subTest(event=event):
                outcome = ClaudeCode().interpret(0, lines(event, ANSWER))
                self.assertEqual((outcome.kind, outcome.unresolved), (Kind.AMBIGUOUS, True))
        self.assertIs(ClaudeCode().interpret(0, lines(ANSWER, start)).kind, Kind.AMBIGUOUS)
        limited = {"type": "assistant", "is_error": True, "text": "usage limit"}
        self.assertIs(ClaudeCode().interpret(0, lines(limited, ANSWER)).kind, Kind.SUSPECTED_EXHAUSTED)
        for event in ({"type": "other"}, {**text, "is_error": True}, {**text, "item": {**text["item"], "x": 1}},
                      {**text, "item": {"type": "other"}}):
            with self.subTest(event=event):
                self.assertIs(CodexCli().interpret(0, lines(event, text, done)).kind, Kind.AMBIGUOUS)

    def test_only_a_line_feed_ends_a_line(self):
        for separator, kind in ((b"\n", Kind.SUCCESS), (b"\r\n", Kind.SUCCESS), (b"\n \t\r\n", Kind.SUCCESS),
                                (b"\r", Kind.AMBIGUOUS), (b"\x0b\n", Kind.AMBIGUOUS), (b" ", Kind.AMBIGUOUS)):
            with self.subTest(separator=separator):
                output = lines(ALLOWED) + separator + lines(ANSWER) + b"\n"
                self.assertIs(ClaudeCode().interpret(0, output).kind, kind)

    def test_escaped_limit_in_a_damaged_line(self):
        r"""R67 H2: JSON may spell any character as \\uXXXX, in names and values, in whole and cut-off lines."""
        def escape(text: str) -> str:
            return "".join(f"\\u{ord(each):04x}" for each in text)

        both = '{"type": "rate_limit_event", "rate_limit_info": {"status": "rejected", "status": "allowed"}}'
        lost = '{"type": "error", "x": 1, "x": 1, "message": "usage limit"}'
        many = '{"type": "result", "x": 1, "x": 1, "is_error": true, "api_error_status": 429}'
        for line, words in ((both, ("rejected", "status", "rate_limit_event", "rate_limit_info")),
                            (lost, ("error", "type", "usage limit")), (many, ("api_error_status",))):
            for word in words:
                for text in (line.replace(word, escape(word)), line.replace(word, escape(word[0]) + word[1:])):
                    for output in (text, text[:-1]):
                        with self.subTest(output=output):
                            self.assertIs(ClaudeCode().interpret(0, output.encode() + b"\n" + lines(ANSWER)).kind,
                                          Kind.SUSPECTED_EXHAUSTED)
        self.assertIs(ClaudeCode().interpret(0, many.replace("429", "4.29e2").encode()).kind, Kind.SUSPECTED_EXHAUSTED)
        quoted = lines({"type": "assistant", "text": json.dumps(REJECTED)}).replace(b'\\"', b"\\u0022")
        self.assertIs(ClaudeCode().interpret(0, quoted[:-1]).kind, Kind.AMBIGUOUS)

    def test_malformed_counts_and_details_are_refused(self):
        """R67 M2: neither a success nor a reason to end the block made before the run."""
        for change in ({"num_turns": 1.5}, {"num_turns": 1.0}, {"num_turns": -1}, {"usage": {"input_tokens": -1}},
                       {"usage": {"input_tokens": 1.5}}, {"usage": {"input_tokens": True}},
                       {"usage": {"input_tokens": None}}, {"usage": {"other": 1}}, {"usage": {"input_tokens": {}}},
                       {"modelUsage": {"model": {}}}, {"permission_denials": [42]}, {"permission_denials": [{}]}):
            with self.subTest(change=change):
                outcome = ClaudeCode().interpret(0, lines({**ANSWER, **change}))
                self.assertEqual((outcome.kind, outcome.unresolved), (Kind.AMBIGUOUS, True))
                stopped = ClaudeCode().interpret_stopped("timeout", 0, lines({**ANSWER, **change}), False)
                self.assertEqual((stopped.kind, stopped.unresolved), (Kind.AMBIGUOUS, True))
        for change in ({"num_turns": 0}, {"usage": {}}, {"usage": {"input_tokens": 0}}, {"permission_denials": []}):
            with self.subTest(change=change):
                self.assertIs(ClaudeCode().interpret(0, lines({**ANSWER, **change})).kind, Kind.SUCCESS)

    def test_contradictory_claude_output(self):
        def limit(**info) -> dict[str, object]:
            return {**ALLOWED, "rate_limit_info": {"status": "allowed", **info}}

        full = {**ANSWER, "uuid": "u", "session_id": "s", "duration_ms": 10, "duration_api_ms": 9.5, "num_turns": 1,
                "total_cost_usd": 0.01, "usage": {"input_tokens": 1}, "modelUsage": {}, "permission_denials": [],
                "stop_reason": "end_turn", "terminal_reason": "completed", "api_error_status": None, "errors": []}
        known = limit(resetsAt=1893456000, rateLimitType="five_hour", utilization=0.5, overageStatus="rejected",
                      overageDisabledReason="org", isUsingOverage=False)
        start = {"type": "system", "subtype": "init", "session_id": "s"}
        self.assertIs(ClaudeCode().interpret(0, lines(start, known, full)).kind, Kind.SUCCESS)
        bad_limits = (limit(resetsAt=True), limit(resetsAt="soon"), limit(resetsAt=-1), limit(rateLimitType=5),
                      limit(utilization="low"), limit(isUsingOverage=1), limit(overageStatus="other"), limit(other=1),
                      limit(isUsingOverage=True, overageStatus="rejected"), {**ALLOWED, "other": 1},
                      {**start, "session_id": "t"}, {"type": "assistant", "error": "server_error"})
        bad_results = tuple({**full, **change} for change in (
            {"errors": ["broken"]}, {"errors": "broken"}, {"errors": [1]}, {"is_error": None}, {"is_error": "false"},
            {"api_error_status": 500}, {"api_error_status": True}, {"terminal_reason": "aborted"},
            {"terminal_reason": 5}, {"stop_reason": "max_tokens"}, {"stop_reason": 1}, {"subtype": "error_max_turns"},
            {"subtype": None}, {"result": ["done"]}, {"num_turns": True}, {"duration_ms": "1"}, {"usage": []},
            {"unexpected": 1}))
        for events in (*((each, full) for each in bad_limits), *((start, each) for each in bad_results)):
            with self.subTest(events=events):
                self.assertIs(ClaudeCode().interpret(0, lines(*events)).kind, Kind.AMBIGUOUS)

    def test_repeated_keys_and_numbers_that_are_not_json(self):
        answer = lines(ANSWER).decode()
        codex = lines({"type": "item.completed", "item": {"type": "agent_message", "text": "ok"}},
                      {"type": "turn.completed"}).decode()
        cases = [(ClaudeCode(), answer, change) for change in (
            ('"is_error": false', '"is_error": true, "is_error": false'),
            ('"is_error": false', '"is_error": false, "is_err\\u006fr": false'),
            ('"type": "result"', '"type": "error", "type": "result"'),
            ("}", ', "usage": {"a": {"b": 1, "b": 1}}}'), ("}", ', "duration_ms": NaN}'),
            ("}", ', "duration_ms": 1e999}'), ("}", ', "usage": {"a": Infinity}}'))]
        cases += [(CodexCli(), codex, change) for change in (
            ('"text": "ok"', '"text": "no", "text": "ok"'), ('"type": "turn.completed"',
                                                             '"type": "turn.failed", "type": "turn.completed"'))]
        for adapter, output, (old, new) in cases:
            with self.subTest(new=new):
                self.assertIs(adapter.interpret(0, output.encode()).kind, Kind.SUCCESS)
                self.assertIs(adapter.interpret(0, output.replace(old, new, 1).encode()).kind, Kind.AMBIGUOUS)

    def test_limit_in_a_damaged_line_still_blocks(self):
        rejected, answer = lines(REJECTED), lines(ANSWER)
        twice = b'{"type": "error", "type": "error", "message": "You\'ve hit your usage limit"}'
        suspected = (rejected[:-2], rejected.replace(b"{", b'{"x": 1, "x": 1, ', 1), twice, twice + b"}",
                     lines({**ERROR, "api_error_status": 429})[:-1] + b', "uuid": "a", "uuid": "b"}')
        for line in suspected:
            for output in (line + b"\n" + answer, answer + b"\n" + line):
                with self.subTest(output=output):
                    self.assertIs(ClaudeCode().interpret(0, output).kind, Kind.SUSPECTED_EXHAUSTED)
        self.assertIs(CodexCli().interpret(0, twice).kind, Kind.SUSPECTED_EXHAUSTED)
        self.assertIs(ClaudeCode().interpret(0, suspected[0] + b"\n" + rejected).kind, Kind.CONFIRMED_EXHAUSTED)
        for event, kind in (({**ANSWER, "errors": ["usage limit reached"]}, Kind.SUSPECTED_EXHAUSTED),
                            ({**ANSWER, "api_error_status": 429}, Kind.SUSPECTED_EXHAUSTED),
                            ({"type": "assistant", "error": "rate_limit"}, Kind.SUSPECTED_EXHAUSTED),
                            ({**ANSWER, "result": "A rate limit is a quota."}, Kind.SUCCESS),
                            ({**ANSWER, "result": "A quota.", "errors": ["x"]}, Kind.AMBIGUOUS)):
            with self.subTest(event=event):
                self.assertIs(ClaudeCode().interpret(0, lines(event)).kind, kind)
        quoted = lines({"type": "assistant", "text": rejected.decode()})  # talking about a limit is not a report
        self.assertIs(ClaudeCode().interpret(0, quoted[:-1]).kind, Kind.AMBIGUOUS)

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
                                   (1, (failed,), ambiguous), (1, (error, failed), ambiguous),
                                   (1, (answer, failed), ambiguous), (1, ({"type": "turn.failed"},), ambiguous),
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

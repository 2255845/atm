"""Gated launches of real CLIs. Disabled by default, and nothing in this prototype enables it.

A launch goes through the same Store and state machine as an emulator run, but its event says `"emulated": false`.
There is no retry, queue or fallback, and one run at a time on this computer.
"""
import os
import sys
import tempfile
import time
import uuid
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from stat import FILE_ATTRIBUTE_REPARSE_POINT

from .adapters import Adapter, ClaudeCode, CodexCli, Kind, Outcome, clean
from .models import (Availability, EmulatorResult, InvalidTransition, PauseReason, Quota, Role, Status, Task,
                     UnorderedQuota, utc_text)
from .process import run_process
from .store import Store
from .validation import read_quota

MAX_QUOTA_AGE = timedelta(minutes=5)
AUTHORIZATION_SECONDS = 120
# The CLIs find their own sign-in through the profile folders. ATM never reads it. API keys are not passed on.
ENVIRONMENT = ("SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "COMSPEC", "USERPROFILE", "HOMEDRIVE", "HOMEPATH", "APPDATA",
               "LOCALAPPDATA", "PROGRAMDATA")
EXHAUSTED = {Kind.CONFIRMED_EXHAUSTED: (Availability.CONFIRMED_EXHAUSTED, PauseReason.CONFIRMED_EXHAUSTED),
             Kind.SUSPECTED_EXHAUSTED: (Availability.SUSPECTED_EXHAUSTED, PauseReason.SUSPECTED_EXHAUSTED)}
BLOCKING = {availability for availability, _ in EXHAUSTED.values()}


class LaunchBlocked(Exception):
    """At least one condition for a real launch is not met. The task was not changed."""


class UnsafeSandbox(Exception):
    """The folder cannot be proven to be a plain folder inside the sandbox."""


def is_link(path: Path) -> bool:
    return bool(path.lstat().st_file_attributes & FILE_ATTRIBUTE_REPARSE_POINT)


def check_root(root: Path) -> None:
    source = Path(__file__).resolve().parent.parent
    if not root.is_absolute() or root.resolve() != root:
        raise UnsafeSandbox("the sandbox root is not a plain absolute path")
    if source.is_relative_to(root) or root.is_relative_to(source):
        raise UnsafeSandbox("the sandbox root overlaps the ATM source")
    if any((folder / ".git").exists() for folder in (root, *root.parents)):
        raise UnsafeSandbox("the sandbox root is inside a Git repository")
    if root.exists() and (is_link(root) or not root.is_dir()):
        raise UnsafeSandbox("the sandbox root is not a plain folder")


def check_sandbox(root: Path, folder: Path) -> None:
    """Accept only an empty plain folder directly in the root, with a name that ATM generates."""
    check_root(root)
    try:
        named = str(uuid.UUID(folder.name)) == folder.name
    except ValueError:
        named = False
    if not named or folder.parent != root:
        raise UnsafeSandbox("not a folder that ATM created")
    if is_link(folder) or not folder.is_dir() or folder.resolve(strict=True) != folder or any(folder.iterdir()):
        raise UnsafeSandbox("not an empty plain folder inside the sandbox root")


def safe_environment(sandbox: Path) -> dict[str, str]:
    system = Path(os.environ["SYSTEMROOT"]) / "System32"
    return {**{name: os.environ[name] for name in ENVIRONMENT if name in os.environ},
            "PATH": f"{system};{system / 'WindowsPowerShell' / 'v1.0'}", "TEMP": str(sandbox), "TMP": str(sandbox)}


@contextmanager
def only_run(root: Path) -> Iterator[None]:
    """Windows releases the lock when its owner ends, even after a crash."""
    import msvcrt
    check_root(root)
    root.mkdir(exist_ok=True)
    with open(root / "launch.lock", "ab") as file:
        file.seek(0)
        try:
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            raise LaunchBlocked("another real run is active") from None
        try:
            yield
        finally:
            file.seek(0)
            msvcrt.locking(file.fileno(), msvcrt.LK_UNLCK, 1)


@dataclass(frozen=True, eq=False)
class Authorization:
    """The owner's permission for one launch of one task. It is never stored."""
    task_id: str
    role: Role
    override_unknown_quota: bool
    at: datetime
    expires: float


class RealDispatcher:
    def __init__(self, store: Store, adapters: Iterable[Adapter] | None = None, root: Path | None = None,
                 enabled: bool = False, timeout: float = 300) -> None:
        self._store, self._enabled, self._timeout = store, enabled, timeout
        self._adapters = {each.role: each for each in ((ClaudeCode(), CodexCli()) if adapters is None else adapters)}
        self._root = root or Path(tempfile.gettempdir()).resolve() / "atm-synthetic-sandbox"
        self._observations: dict[Role, Quota] = {}
        self._authorization: Authorization | None = None

    def quota(self, role: Role) -> Quota:
        """No CLI reports its remaining quota, so this is unknown unless a run or the owner supplied an observation."""
        known = [each for each in (self._observations.get(role), self._last_exhaustion(role)) if each]
        now = datetime.now(timezone.utc)
        if not known:
            return Quota(Availability.UNKNOWN, now, "ATM", "no observation supplied")
        latest = max(known, key=lambda each: (each.observed_at, each.availability in BLOCKING))
        fresh = timedelta(0) <= now - latest.observed_at <= MAX_QUOTA_AGE
        if latest.availability is Availability.AVAILABLE and not fresh:
            return Quota(Availability.UNKNOWN, now, "ATM", "the last observation is stale")
        return latest

    def _last_exhaustion(self, role: Role) -> Quota | None:
        """From the event history, so that a restart does not forget it. A later real run replaces it."""
        events = [event for task in self._store.tasks() if task.role is role for event in self._store.events(task.id)]
        last = None
        for event in sorted(events, key=lambda each: each.id):
            if event.to_status is Status.RUNNING and event.details.get("emulated") is False:
                last = None
            elif event.to_status is Status.PAUSED and "exhausted_agent" in event.details:
                try:
                    last = read_quota(event.details["observation"])
                    if last.availability not in BLOCKING:
                        raise ValueError("not an exhausted state")
                except (ValueError, TypeError, LookupError):
                    last = Quota(Availability.SUSPECTED_EXHAUSTED, datetime.fromisoformat(event.at), "event history",
                                 "unreadable exhaustion record")
        return last

    def record_quota(self, role: Role, quota: Quota) -> None:
        """Only a newer observation counts, and not knowing does not end an exhausted state."""
        held = self.quota(role)
        if quota.observed_at > datetime.now(timezone.utc):
            raise UnorderedQuota("observation time is in the future")
        if held.availability in BLOCKING and (quota.observed_at <= held.observed_at
                                              or quota.availability is Availability.UNKNOWN):
            raise UnorderedQuota("this observation cannot replace an exhausted state")
        if role in self._observations and quota.observed_at < self._observations[role].observed_at:
            raise UnorderedQuota("older than the observation already held")
        self._observations[role] = quota

    def authorize(self, task_id: str, role: Role, override_unknown_quota: bool) -> Authorization:
        """Call this only for a direct decision of the owner. It replaces any earlier unused permission."""
        if type(override_unknown_quota) is not bool:
            raise TypeError("the quota decision must be True or False")
        self._authorization = Authorization(task_id, role, override_unknown_quota, datetime.now(timezone.utc),
                                            time.monotonic() + AUTHORIZATION_SECONDS)
        return self._authorization

    def blocks(self, task_id: str) -> list[str]:
        """Every reason why this task cannot be launched now. Starts nothing and changes nothing."""
        task = self._store.get_task(task_id)
        return self._reasons(task, self._authorization, self.quota(task.role))

    def _reasons(self, task: Task, authorization: Authorization | None, quota: Quota) -> list[str]:
        reasons, adapter = [], self._adapters.get(task.role)
        if not self._enabled:
            reasons.append("real execution is disabled in this version")
        if sys.platform != "win32":
            reasons.append("real execution is supported on Windows only")
        if task.status is not Status.QUEUED:
            reasons.append(f"the task is {task.status.value}, not queued")
        if adapter is None:
            reasons.append(f"no real CLI is configured for {task.role.value}")
        else:
            if adapter.find() is None:
                reasons.append(f"{adapter.name} was not found")
            if adapter.unconfined:
                reasons.append(f"{adapter.name} cannot be confined: {adapter.unconfined}")
        valid = (authorization is not None and authorization is self._authorization
                 and (authorization.task_id, authorization.role) == (task.id, task.role)
                 and time.monotonic() < authorization.expires)
        if not valid:
            reasons.append("the owner has not authorized this launch")
        if quota.availability in BLOCKING:
            reasons.append(f"{task.role.value} quota is {quota.availability.value}; "
                           f"{quota.recovery_text(datetime.now(timezone.utc))}")
        elif quota.availability is Availability.UNKNOWN and not (valid and authorization.override_unknown_quota):
            reasons.append(f"{task.role.value} quota is unknown ({quota.detail or quota.source}) and the owner has not "
                           "accepted that for this launch")
        try:
            check_root(self._root)
        except (UnsafeSandbox, OSError) as error:
            reasons.append(f"the sandbox is not valid: {error}")
        return reasons

    def launch(self, task_id: str, authorization: Authorization) -> Task:
        """Run a queued task once. Any attempt uses up the permission, even a blocked one."""
        task = self._store.get_task(task_id)
        quota = self.quota(task.role)
        reasons = self._reasons(task, authorization, quota)
        self._authorization = None
        if reasons:
            raise LaunchBlocked("; ".join(reasons))
        adapter = self._adapters[task.role]
        with only_run(self._root):
            sandbox = self._root / str(uuid.uuid4())
            sandbox.mkdir()
            check_sandbox(self._root, sandbox)
            command = [str(adapter.find()), *adapter.arguments(sandbox)]
            environment = safe_environment(sandbox)
            running, run = self._store._start(task_id, {
                "agent": task.role.value, "emulated": False, "quota": quota.as_dict(),
                "quota_override": quota.availability is Availability.UNKNOWN,
                "authorized_at": utc_text(authorization.at)})
            try:
                return self._run(adapter, running, run, command, sandbox, environment)
            except BaseException:
                self._store._abandon(task_id)  # stays running until the owner calls recover or cancels it
                raise
            finally:
                try:
                    sandbox.rmdir()
                except OSError:
                    pass  # files left by the run are kept for review

    def _run(self, adapter: Adapter, task: Task, run: int, command: list[str], sandbox: Path,
             environment: dict[str, str]) -> Task:
        def wanted() -> bool:  # another connection, such as the window, may cancel the task
            return self._store.get_task(task.id).status is Status.RUNNING

        try:
            finished = run_process(command, sandbox, environment, adapter.prompt(task), self._timeout, wanted)
        except OSError as error:
            return self._interrupted(task, run, f"the program could not be run: {type(error).__name__}", None)
        if not wanted():
            self._store._abandon(task.id)
            return self._store.get_task(task.id)
        if finished.stopped:
            return self._interrupted(task, run, finished.stopped, finished.exit_code)
        outcome = adapter.interpret(finished.exit_code, finished.output)
        if outcome.kind is Kind.AMBIGUOUS:
            return self._interrupted(task, run, outcome.text, finished.exit_code)
        if outcome.kind in EXHAUSTED:
            return self._exhausted(task, run, adapter, outcome)
        return self._store._finish(task.id, run, EmulatorResult(outcome.kind is Kind.SUCCESS, clean(outcome.text)))

    def _interrupted(self, task: Task, run: int, cause: str, exit_code: int | None) -> Task:
        return self._store.pause(task.id, PauseReason.INTERRUPTED,
                                 {"real_run": run, "cause": cause, "exit_code": exit_code})

    def _exhausted(self, task: Task, run: int, adapter: Adapter, outcome: Outcome) -> Task:
        availability, reason = EXHAUSTED[outcome.kind]
        observation = Quota(availability, datetime.now(timezone.utc), f"{adapter.name} output", clean(outcome.text))
        return self._store.pause(task.id, reason, {
            "real_run": run, "exhausted_agent": task.role.value, "limit_type": clean(outcome.limit_type),
            "observation": observation.as_dict()})

    def recover(self, task_id: str) -> Task:
        """After a crash of ATM: pause a real run that nobody is watching. It is not requeued or repeated."""
        last = self._store.events(task_id)[-1]
        if last.to_status is not Status.RUNNING or last.details.get("emulated") is not False:
            raise InvalidTransition("only an interrupted real run can be recovered")
        with only_run(self._root):
            return self._interrupted(self._store.get_task(task_id), last.id, "ATM stopped during the run", None)

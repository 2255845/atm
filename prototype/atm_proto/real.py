"""Launches of real CLIs, with every check in place but no way to use them: see REAL_LAUNCHES_AVAILABLE.

A launch goes through the same Store and state machine as an emulator run, but its event says `"emulated": false`.
There is no retry, queue or fallback, and one run at a time on this computer. The checks of paths, environment and
processes catch mistakes. They do not confine a program that runs under the user's own account.
"""
import json
import os
import shutil
import sqlite3
import tempfile
import time
import uuid
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from stat import FILE_ATTRIBUTE_REPARSE_POINT
from threading import Lock

from . import process
from .adapters import Adapter, ClaudeCode, CodexCli, Kind, clean
from .models import (Availability, EmulatorResult, InvalidTransition, PauseReason, Quota, Role, Status, Task,
                     UnorderedQuota, utc_text)
from .process import Finished, LaunchBlocked, NotStarted, account_guard, only_run, run_process
from .store import Store
from .validation import MAX_QUOTA_AGE, TICKET_LIFETIME, UNCONFINED, read_quota, reports_exhaustion

# Also holds the account-wide records of exhausted limits. Callers cannot choose another folder.
SANDBOX_ROOT = Path(tempfile.gettempdir()).resolve() / "atm-synthetic-sandbox"
# The CLIs find their own sign-in through the profile folders. ATM never reads it. API keys are not passed on.
ENVIRONMENT = ("SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "COMSPEC", "USERPROFILE", "HOMEDRIVE", "HOMEPATH", "APPDATA",
               "LOCALAPPDATA", "PROGRAMDATA")
EXHAUSTED = {Kind.CONFIRMED_EXHAUSTED: (Availability.CONFIRMED_EXHAUSTED, PauseReason.CONFIRMED_EXHAUSTED),
             Kind.SUSPECTED_EXHAUSTED: (Availability.SUSPECTED_EXHAUSTED, PauseReason.SUSPECTED_EXHAUSTED)}
EXHAUSTED_REASON = dict(EXHAUSTED.values())
BLOCKING = set(EXHAUSTED_REASON)
UNPROVEN = "it is unresolved whether an earlier limit was lost, and nothing in this prototype can establish that"


class NotShared(OSError):
    """A limit is known to this process, and to its journal if that worked, but maybe to no other database."""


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


def identity(path: Path) -> tuple[int, ...]:
    """Changes when the file is replaced or rewritten, or the folder is replaced."""
    seen = path.lstat()
    return (seen.st_dev, seen.st_ino, *((seen.st_size, seen.st_mtime_ns) if path.is_file() else ()))


def make_sandbox() -> tuple[Path, tuple[int, ...]]:
    check_root(SANDBOX_ROOT)
    SANDBOX_ROOT.mkdir(exist_ok=True)
    sandbox = SANDBOX_ROOT / str(uuid.uuid4())
    sandbox.mkdir()
    try:
        made = identity(sandbox)
    except OSError as error:  # nothing proves that the path still leads to the new folder, so it is not deleted
        raise UnsafeSandbox(f"the new sandbox folder {sandbox.name} could not be identified and was left in place: "
                            f"{type(error).__name__}") from error
    try:
        check_sandbox(SANDBOX_ROOT, sandbox)
    except BaseException as error:
        note_cleanup(error, remove_sandbox(sandbox, made))
        raise
    return sandbox, made


def strength(quota: Quota) -> tuple[bool, datetime]:
    """Of several blocks, a confirmed one counts before a later suspicion."""
    return quota.availability is Availability.CONFIRMED_EXHAUSTED, quota.observed_at


def note_cleanup(error: BaseException, problem: str) -> None:
    """A failed cleanup is reported with the first error, not instead of it."""
    if problem:
        error.add_note(f"cleanup: {problem}")


def remove_sandbox(sandbox: Path, made: tuple[int, ...]) -> str:
    """Remove only the folder that ATM made, with what the run left in it. Never raises an ordinary error."""
    for attempt in range(10):  # Windows may release the files of an ended program a moment later
        try:
            if identity(sandbox) != made or is_link(sandbox):
                return "the sandbox folder was replaced"
            shutil.rmtree(sandbox)
            return ""
        except OSError:
            time.sleep(0.05)
    return "the sandbox folder could not be removed"


@dataclass(frozen=True, eq=False)
class LaunchTicket:
    """Limits a caller to one launch of one queued task. It is NOT proof that the owner agreed: any code can ask for it.

    It is never stored.
    """
    task_id: str
    role: Role
    queued_event: int
    accept_unknown_quota: bool
    at: datetime
    expires: float


class RealDispatcher:
    def __init__(self, store: Store, adapters: Iterable[Adapter] | None = None, timeout: float = 300) -> None:
        self._store, self._timeout = store, timeout
        self._adapters = {each.role: each for each in ((ClaudeCode(), CodexCli()) if adapters is None else adapters)}
        self._observations: dict[Role, Quota] = {}
        self._ticket: LaunchTicket | None = None
        self._ticket_lock = Lock()
        self._claim_text: str | None = None  # the account record of this dispatcher's own unfinished run
        try:
            process.join()
        except OSError as error:  # it could learn of a limit that a launch elsewhere would never see
            raise LaunchBlocked(f"real launches cannot be checked, and nothing was started: {error}") from error

    def quota(self, role: Role) -> Quota:
        """No CLI reports its remaining quota, so this is unknown unless a run or the caller supplied an observation.

        An exhausted state never ends here, because nothing in this prototype can reliably show that it is over.
        """
        try:
            unrecorded = process.latch(role.value)
        except OSError:
            unrecorded = True
        held, now = self._observations.get(role), datetime.now(timezone.utc)
        exhausted = [each for each in (held, self._from_history(role), self._from_account(role))
                     if each and each.availability in BLOCKING]
        if exhausted:
            return max(exhausted, key=strength)
        if unrecorded:
            return Quota(Availability.SUSPECTED_EXHAUSTED, now, "ATM", "a limit could not be recorded")
        if held is None or held.availability is Availability.UNKNOWN:
            return Quota(Availability.UNKNOWN, now, "ATM", "no observation supplied")
        if not timedelta(0) <= now - held.observed_at <= MAX_QUOTA_AGE:
            return Quota(Availability.UNKNOWN, now, "ATM", "the last observation is stale")
        if not process.continuous(role.value):
            return Quota(Availability.UNKNOWN, now, "ATM", "an observation does not show that no limit was lost")
        return held

    def _from_history(self, role: Role) -> Quota | None:
        """The last exhausted limit in this database. Later runs do not end it, whatever their result."""
        return max((self._exhausted_quota(event.details.get("observation"), datetime.fromisoformat(event.at))
                    for task in self._store.tasks() if task.role is role for event in self._store.events(task.id)
                    if reports_exhaustion(event)), key=strength, default=None)

    def _from_account(self, role: Role) -> Quota | None:
        """The last exhausted limit in any database of this account, or a run whose end was never recorded."""
        found, now = [], datetime.now(timezone.utc)
        try:
            names = [name for name in os.listdir(SANDBOX_ROOT)
                     if name.startswith(f"exhausted-{role.value}") and name.endswith(".json")]
        except FileNotFoundError:
            names = []
        except OSError:
            names, found = [], [self._exhausted_quota(None, now)]
        for name in names:
            try:
                text = (SANDBOX_ROOT / name).read_text("utf-8")
            except FileNotFoundError:  # the claim of a run that has just ended
                continue
            except (OSError, ValueError):
                text = ""
            if text and text == self._claim_text:
                continue
            try:
                seen = json.loads(text)
            except (ValueError, RecursionError):
                seen = None
            found.append(self._exhausted_quota(seen, now))
        return max(found, key=strength, default=None)

    @staticmethod
    def _account_file(role: Role) -> Path:
        return SANDBOX_ROOT / f"exhausted-{role.value}.json"

    @staticmethod
    def _exhausted_quota(seen: object, at: datetime) -> Quota:
        try:
            quota = read_quota(seen)
            if quota.availability in BLOCKING:
                return quota
        except (ValueError, TypeError, LookupError, OverflowError):
            pass
        return Quota(Availability.SUSPECTED_EXHAUSTED, at, "ATM", "unreadable record of an exhausted limit")

    def _remember(self, role: Role, quota: Quota) -> bool:
        """False if the account record could not be written and read back. Then the block is shared in another way.

        In either case it returns only when every launch either sees the block or was started before. If that cannot be
        established, it raises NotShared: a wait or a journal does not show that another process knows of the block.
        """
        text = json.dumps(quota.as_dict())
        try:
            with account_guard():  # a launch in progress either sees this block or is past its last check
                self._observations[role] = quota
                check_root(SANDBOX_ROOT)
                SANDBOX_ROOT.mkdir(exist_ok=True)
                known = self._from_account(role)
                if known and strength(known)[0] > strength(quota)[0]:
                    return True  # a suspicion never replaces the record of a confirmed limit
                self._account_file(role).write_text(text, "utf-8")
                if self._account_file(role).read_text("utf-8") == text:
                    return True
        except (OSError, ValueError, UnsafeSandbox):
            self._observations[role] = quota
        shared = self._remember_elsewhere(role, quota) or self._holds_claim(role)
        try:
            process.wait_for_handoff()
        except OSError as error:
            try:
                process.latch(role.value, block=True)
            except OSError:
                pass  # reported below in any case
            raise NotShared(f"the limit may not be known to a launch in progress: {error}") from error
        if not shared:
            raise NotShared("the limit could not be shared with other databases and processes")
        return False

    def _try_to_remember(self, role: Role, quota: Quota) -> tuple[bool, NotShared | None]:
        """Like `_remember`, but the caller raises the error itself, after it has written its journal."""
        try:
            return self._remember(role, quota), None
        except NotShared as error:
            return False, error

    def _holds_claim(self, role: Role) -> bool:
        """Whether the record made before this dispatcher's own run is still there. It blocks all other databases."""
        try:
            return bool(self._claim_text) and self._account_file(role).read_text("utf-8") == self._claim_text
        except (OSError, ValueError):
            return False

    @staticmethod
    def _remember_elsewhere(role: Role, quota: Quota) -> bool:
        """In a file of its own, which needs no guard and which no run removes, or else in the shared latch.

        False if neither worked. This process still blocks then.
        """
        text = json.dumps(Quota(Availability.SUSPECTED_EXHAUSTED, quota.observed_at, "ATM",
                                f"{quota.availability.value}, but the usual record could not be written").as_dict())
        path = SANDBOX_ROOT / f"exhausted-{role.value}-{uuid.uuid4()}.json"
        try:
            check_root(SANDBOX_ROOT)
            SANDBOX_ROOT.mkdir(exist_ok=True)
            with path.open("x", encoding="utf-8") as file:
                file.write(text)
            if path.read_text("utf-8") == text:
                return True
        except (OSError, ValueError, UnsafeSandbox):
            pass
        try:
            return process.latch(role.value, block=True)
        except OSError:
            return False

    def _keep_in_journal(self, role: Role, reason: PauseReason, details: dict[str, object]) -> None:
        """Keep an exhausted limit that no task of its own can hold, e.g. because the task was cancelled.

        A separate paused task holds it, written in one transaction, so that the cancelled task stays as it is.
        """
        task_id = str(uuid.uuid4())
        with account_guard(), self._store._transaction():
            now = utc_text(datetime.now(timezone.utc))
            self._store._db.execute(
                "INSERT INTO tasks(id, title, description, role, status, pause_reason, created_at, updated_at)"
                " VALUES(?, ?, ?, ?, ?, ?, ?, ?)",
                (task_id, f"Exhausted limit of {role.value}", "Record made by ATM. It keeps real launches blocked.",
                 role.value, Status.PAUSED.value, reason.value, now, now))
            self._store._add_event(task_id, now, None, Status.QUEUED, {"role": role.value})
            self._store._add_event(task_id, now, Status.QUEUED, Status.PAUSED, {"reason": reason.value, **details})

    def _claim(self, role: Role) -> None:
        """Before a run: a record that blocks the whole account until the end of the run is recorded.

        So if ATM crashes, or a limit cannot be written afterwards, every database stays blocked. Without this
        record there is no launch. Call it with the account guard.
        """
        blocked = self.quota(role)
        if blocked.availability in BLOCKING:
            raise LaunchBlocked(f"{role.value} quota became {blocked.availability.value} before the start")
        if not process.continuous(role.value):
            raise LaunchBlocked(UNPROVEN)
        text = json.dumps(Quota(Availability.SUSPECTED_EXHAUSTED, datetime.now(timezone.utc), "ATM",
                                f"the end of real run {uuid.uuid4()} was not recorded").as_dict())
        try:
            with self._account_file(role).open("x", encoding="utf-8") as file:  # never replaces another record
                self._claim_text = text
                file.write(text)
            if self._account_file(role).read_text("utf-8") != text:
                raise OSError("the record differs")
        except (OSError, ValueError) as error:
            self._release(role)
            raise LaunchBlocked(f"the account record cannot be written: {type(error).__name__}") from error

    def _release(self, role: Role) -> None:
        """Remove only this dispatcher's own claim, and only if nothing else reports a limit.

        Such a report may exist only here or in the latch, and then the claim is what blocks the other databases.
        If anything fails, the claim stays and the account is blocked.
        """
        try:
            with account_guard():
                if (self._claim_text and self._account_file(role).read_text("utf-8") == self._claim_text
                        and self.quota(role).availability not in BLOCKING):
                    self._account_file(role).unlink()
        except (OSError, ValueError, sqlite3.Error):
            pass
        self._claim_text = None

    def record_quota(self, role: Role, quota: Quota) -> None:
        """An observation from the caller. It can report an exhausted limit, but cannot end one."""
        if quota.observed_at > datetime.now(timezone.utc):
            raise UnorderedQuota("observation time is in the future")
        if quota.availability in BLOCKING:
            everywhere, problem = self._try_to_remember(role, quota)
            try:
                if not everywhere:
                    self._keep_in_journal(role, EXHAUSTED_REASON[quota.availability], {
                        "exhausted_agent": role.value, "account_record": False, "observation": quota.as_dict()})
            finally:
                if problem:  # the more serious of the two errors
                    raise problem
            return
        with account_guard():
            if self.quota(role).availability in BLOCKING:
                raise UnorderedQuota("an exhausted state cannot be ended by an observation from the caller")
            if role in self._observations and quota.observed_at < self._observations[role].observed_at:
                raise UnorderedQuota("older than the observation already held")
            self._observations[role] = quota

    def issue_ticket(self, task_id: str, role: Role, accept_unknown_quota: bool) -> LaunchTicket:
        """Replaces any earlier unused ticket."""
        if type(accept_unknown_quota) is not bool:
            raise TypeError("the quota decision must be True or False")
        ticket = LaunchTicket(task_id, role, self._store.events(task_id)[-1].id, accept_unknown_quota,
                              datetime.now(timezone.utc), time.monotonic() + TICKET_LIFETIME.total_seconds())
        with self._ticket_lock:
            self._ticket = ticket
        return ticket

    def blocks(self, task_id: str) -> list[str]:
        """Every reason why this task cannot be launched now. Starts nothing and changes nothing."""
        task = self._store.get_task(task_id)
        return self._check(task, self._ticket, self.quota(task.role))[0]

    def _check(self, task: Task, ticket: LaunchTicket | None, quota: Quota) -> tuple[list[str], Path | None]:
        """The reasons against a launch, and the one program file that was checked."""
        reasons, adapter, program = [], self._adapters.get(task.role), None
        if not process.REAL_LAUNCHES_AVAILABLE:
            reasons.append("real execution is disabled, because this prototype has no trusted way to confirm a "
                           "decision of the owner")
        if task.status is not Status.QUEUED:
            reasons.append(f"the task is {task.status.value}, not queued")
        if task.role in UNCONFINED:
            reasons.append(f"{task.role.value} cannot be confined: {UNCONFINED[task.role]}")
        if adapter is None:
            reasons.append(f"no real CLI is configured for {task.role.value}")
        else:
            found = adapter.find()
            try:
                program = found.resolve(strict=True) if found else None
            except OSError:
                program = None
            if program is None:
                reasons.append(f"{adapter.name} was not found")
        valid = (ticket is not None and time.monotonic() < ticket.expires and (
            ticket.task_id, ticket.role, ticket.queued_event) == (task.id, task.role,
                                                                  self._store.events(task.id)[-1].id))
        if not valid:
            reasons.append("the owner has not authorized this launch")
        if quota.availability in BLOCKING:
            reasons.append(f"{task.role.value} quota is {quota.availability.value}; "
                           f"{quota.recovery_text(datetime.now(timezone.utc))}")
        elif quota.availability is Availability.UNKNOWN and not (valid and ticket.accept_unknown_quota):
            reasons.append(f"{task.role.value} quota is unknown ({quota.detail or quota.source}) and the owner has not "
                           "accepted that for this launch")
        if not process.continuous(task.role.value):
            reasons.append(UNPROVEN)
        try:
            check_root(SANDBOX_ROOT)
        except (UnsafeSandbox, OSError) as error:
            reasons.append(f"the sandbox is not valid: {error}")
        return reasons, program

    def launch(self, task_id: str, ticket: LaunchTicket | None) -> Task:
        """Run a queued task once. The ticket is used up first, so no later error can leave it usable."""
        with self._ticket_lock:
            held, self._ticket = self._ticket, None
        task = self._store.get_task(task_id)
        quota = self.quota(task.role)
        reasons, program = self._check(task, ticket if ticket is held else None, quota)
        if reasons:
            if quota.availability in BLOCKING and self._from_account(task.role) is None:
                # Known only here so far, e.g. from this journal after a restart
                problem = self._try_to_remember(task.role, quota)[1]
                if problem:
                    reasons.append(str(problem))
            raise LaunchBlocked("; ".join(reasons))
        with account_guard():
            held_quota = self._observations.get(task.role)
            if held_quota and held_quota.availability not in BLOCKING:
                del self._observations[task.role]  # it says nothing about the time after this run
        adapter = self._adapters[task.role]
        with only_run():
            approved = identity(program)
            sandbox, made = make_sandbox()
            try:
                command = [str(program), *adapter.arguments(sandbox)]
                environment, prompt = safe_environment(sandbox), adapter.prompt(task)
                with account_guard():
                    self._claim(task.role)
                    run = self._store._start(task_id, {
                        "agent": task.role.value, "emulated": False, "quota": quota.as_dict(),
                        "quota_override": quota.availability is Availability.UNKNOWN,
                        "ticket_at": utc_text(ticket.at)})[1]
            except BaseException as error:
                self._release(task.role)
                if isinstance(error, InvalidTransition):
                    error = LaunchBlocked("the task changed before the start")
                note_cleanup(error, remove_sandbox(sandbox, made))
                raise error

            def changed() -> str:
                if not self._live(task_id, run):
                    return "cancelled"
                if identity(program) != approved:
                    return "the program file changed before the start"
                check_sandbox(SANDBOX_ROOT, sandbox)
                if identity(sandbox) != made:
                    return "the sandbox folder was replaced"
                # Late, because a block can be written without the guard. One that is even later waits for the start
                current = self.quota(task.role).availability
                if current in BLOCKING:
                    return f"the quota became {current.value} before the start"
                if not self._account_file(task.role).exists():
                    return "the account record of this run is missing"
                if not process.continuous(task.role.value):
                    return UNPROVEN
                # Last, because every check above can take time: files and the database may be slow or locked
                if (quota.availability is Availability.AVAILABLE
                        and datetime.now(timezone.utc) - quota.observed_at > MAX_QUOTA_AGE):
                    return "the quota observation became stale before the start"
                return "the permission expired before the start" if time.monotonic() >= ticket.expires else ""

            entered = []

            @contextmanager
            def gate() -> Iterator[None]:
                # A cancellation or a new block is either seen here or waits until the start is over
                with account_guard(), self._store._transaction():
                    reason = changed()
                    if reason:
                        raise NotStarted(reason)
                    entered.append(True)  # before the program is allowed to run, so also if that fails half-way
                    yield

            try:
                finished = self._execute(lambda: run_process(command, sandbox, environment, prompt, self._timeout, gate,
                                                             lambda: self._live(task_id, run)), sandbox, made,
                                         lambda: len(entered) > 1)
                return self._settle(adapter, task, run, finished)
            except BaseException:
                self._store._abandon(task_id)  # stays running until the owner calls recover or cancels it
                raise
            finally:
                self._claim_text = None  # a claim that is still there blocks this dispatcher too

    def _live(self, task_id: str, run: int) -> bool:
        """Another connection, such as the window, may cancel the task at any time."""
        return self._store.events(task_id)[-1].id == run

    @staticmethod
    def _execute(start: Callable[[], Finished], sandbox: Path, made: tuple[int, ...],
                 started: Callable[[], bool]) -> Finished:
        try:
            finished = start()
        except NotStarted as error:
            finished = Finished(None, b"", str(error), started=False)
        except Exception as error:  # only the type: the text may contain paths
            ran = started()
            finished = Finished(None, b"", f"the program could not be run: {type(error).__name__}", ran, ran)
        finally:
            problem = remove_sandbox(sandbox, made)
        return replace(finished, stopped=finished.stopped or problem)

    def _settle(self, adapter: Adapter, task: Task, run: int, finished: Finished) -> Task:
        """A reported or possibly hidden limit is remembered, even if the task was cancelled or the run stopped."""
        if finished.stopped:
            outcome = adapter.interpret_stopped(finished.stopped, finished.exit_code, finished.output, finished.lost)
        else:
            outcome = adapter.interpret(finished.exit_code, finished.output)
        if outcome.kind in EXHAUSTED:
            availability, reason = EXHAUSTED[outcome.kind]
            observation = Quota(availability, datetime.now(timezone.utc), f"{adapter.name} output", clean(outcome.text))
            everywhere, problem = self._try_to_remember(task.role, observation)
            details = {"real_run": run, "exhausted_agent": task.role.value, "limit_type": clean(outcome.limit_type),
                       "account_record": everywhere, "observation": observation.as_dict()}
            if not self._close(task, run, lambda: self._store.pause(task.id, reason, details)):
                self._keep_in_journal(task.role, reason, details)
            if problem:
                raise problem
            return self._store.get_task(task.id)  # the claim is replaced by the limit, or stays if that failed
        if outcome.unresolved and finished.started:
            suspicion = Quota(Availability.SUSPECTED_EXHAUSTED, datetime.now(timezone.utc), f"{adapter.name} output",
                              "the output is not a complete and consistent answer, so a limit may have been missed")
            everywhere, problem = self._try_to_remember(task.role, suspicion)
            self._close(task, run, lambda: self._interrupt(task.id, run, clean(outcome.text), finished.exit_code))
            self._keep_in_journal(task.role, PauseReason.SUSPECTED_EXHAUSTED, {
                "real_run": run, "exhausted_agent": task.role.value, "limit_type": clean(outcome.limit_type),
                "account_record": everywhere, "observation": suspicion.as_dict()})
            if problem:
                raise problem
            return self._store.get_task(task.id)
        if outcome.kind is Kind.AMBIGUOUS:
            self._close(task, run, lambda: self._interrupt(task.id, run, outcome.text, finished.exit_code))
        else:
            self._close(task, run, lambda: self._store._finish(task.id, run, EmulatorResult(True, clean(outcome.text))))
        self._release(task.role)
        return self._store.get_task(task.id)

    def _close(self, task: Task, run: int, change: Callable[[], Task]) -> bool:
        """Whether the change was stored. If the task was cancelled meanwhile, that stands."""
        if self._live(task.id, run):
            try:
                change()
                return True
            except InvalidTransition:
                if self._live(task.id, run):
                    raise
        self._store._abandon(task.id)
        return False

    def _interrupt(self, task_id: str, run: int, cause: str, exit_code: int | None) -> Task:
        return self._store.pause(task_id, PauseReason.INTERRUPTED,
                                 {"real_run": run, "cause": cause, "exit_code": exit_code})

    def recover(self, task_id: str) -> Task:
        """After a crash of ATM: pause a real run that nobody is watching. It is not requeued or repeated.

        It may have reached a limit, so this journal and the account record keep a suspicion.
        """
        last = self._store.events(task_id)[-1]
        if last.to_status is not Status.RUNNING or last.details.get("emulated") is not False:
            raise InvalidTransition("only an interrupted real run can be recovered")
        with only_run():
            role = self._store.get_task(task_id).role
            suspicion = Quota(Availability.SUSPECTED_EXHAUSTED, datetime.now(timezone.utc), "ATM",
                              "the end of a run is unknown")
            everywhere, problem = self._try_to_remember(role, suspicion)
            self._keep_in_journal(role, PauseReason.SUSPECTED_EXHAUSTED, {
                "exhausted_agent": role.value, "account_record": everywhere, "observation": suspicion.as_dict()})
            task = self._interrupt(task_id, last.id, "ATM stopped during the run", None)
            if problem:
                raise problem
            return task

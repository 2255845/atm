"""Internal: runs one program without a shell, with limits on time and output. Windows only.

The program is started suspended and placed in a job object before it can do anything. Closing the job ends the
program and everything it started, and nothing else. Windows closes the job by itself if ATM crashes. A job does not
limit which files the program can open.
"""
import ctypes
import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path
from threading import Event, Lock, RLock, Thread
from typing import BinaryIO

# ATM has no trusted way to confirm that the owner decided on a launch: any Python code can call this module. So no
# launch is possible, and there is no setting for it. Only the tests replace this value, to run fake programs.
REAL_LAUNCHES_AVAILABLE = False
RUN_NAME = "Global\\ATM-prototype-real-run"
MAX_OUTPUT = 1_000_000  # both output streams together
CREATE_SUSPENDED = 0x4
KILL_ON_JOB_CLOSE = 0x2000
EXTENDED_LIMIT_INFORMATION = 9
ERROR_ALREADY_EXISTS = 183
WAIT_OBJECT_0, WAIT_ABANDONED, WAIT_TIMEOUT = 0, 0x80, 0x102
GUARD_SECONDS = 10
_guard = RLock()
_events: dict[str, int] = {}  # name -> handle, never closed, so that an event lasts as long as this process
_latched: set[str] = set()
_joined: dict[str, bool] = {}  # run name -> whether this process was the first one


class LaunchBlocked(Exception):
    """At least one condition for a real launch is not met. The task was not changed."""


class NotStarted(Exception):
    """A condition changed after the task was marked as running. The program did not run any code."""


class BasicLimits(ctypes.Structure):
    _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD)]


class ExtendedLimits(ctypes.Structure):
    _fields_ = [("Basic", BasicLimits), ("IoInfo", ctypes.c_uint64 * 6), ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t)]


def windows_function(library: str, name: str, result: type, *arguments: type) -> Callable:
    function = getattr(ctypes.WinDLL(library, use_last_error=True), name)
    function.restype, function.argtypes = result, arguments
    return function


def close_handle(handle: int) -> bool:
    return bool(windows_function("kernel32", "CloseHandle", wintypes.BOOL, wintypes.HANDLE)(handle))


@contextmanager
def only_run() -> Iterator[None]:
    """One real run on this computer, whatever database or folder it uses. Windows ends the claim after a crash."""
    if sys.platform != "win32":
        raise LaunchBlocked("real execution is supported on Windows only")
    create = windows_function("kernel32", "CreateMutexW", wintypes.HANDLE, wintypes.LPVOID, wintypes.BOOL,
                              wintypes.LPCWSTR)
    ctypes.set_last_error(0)
    handle = create(None, False, RUN_NAME)
    taken = not handle or ctypes.get_last_error() == ERROR_ALREADY_EXISTS
    try:
        if taken:
            raise LaunchBlocked("another real run is active")
        yield
    finally:
        if handle:
            close_handle(handle)


@contextmanager
def account_guard() -> Iterator[None]:
    """Held while a new block is published, and from the last quota check until the program may run.

    So one of them always sees the other. It covers all threads and, on Windows, all processes that use this module.
    Take it before a database transaction, never inside one. Raises OSError if it cannot be taken.
    """
    if not _guard.acquire(timeout=GUARD_SECONDS):
        raise TimeoutError("the account guard is busy")
    try:
        if sys.platform != "win32":  # no launch is possible there
            yield
            return
        handle = windows_function("kernel32", "CreateMutexW", wintypes.HANDLE, wintypes.LPVOID, wintypes.BOOL,
                                  wintypes.LPCWSTR)(None, False, f"{RUN_NAME}-account")
        if not handle:
            raise OSError("the account guard could not be created")
        try:
            # Abandoned means that its owner crashed. The records are read again afterwards, so that is no problem.
            result = wait(handle, int(GUARD_SECONDS * 1000))
            if result == WAIT_TIMEOUT:
                raise TimeoutError("the account guard is busy")
            if result not in (WAIT_OBJECT_0, WAIT_ABANDONED):
                raise OSError("the account guard could not be taken")
            try:
                yield
            finally:
                windows_function("kernel32", "ReleaseMutex", wintypes.BOOL, wintypes.HANDLE)(handle)
        finally:
            close_handle(handle)
    finally:
        _guard.release()


def wait_for_handoff() -> None:
    """Wait, without a limit, until no launch is between its last check and its start.

    A block that was written without the guard may be too late for that check. So nobody may be told that it is
    recorded before that launch is over. Raises OSError if Windows refuses.
    """
    while True:
        try:
            with account_guard():
                return
        except TimeoutError:
            continue


def wait(handle: int, milliseconds: int) -> int:
    return windows_function("kernel32", "WaitForSingleObject", wintypes.DWORD, wintypes.HANDLE, wintypes.DWORD)(
        handle, milliseconds)


def shared_event(name: str) -> int:
    """A named Windows event, clear when it is made, or 0 on another system. It is gone when no process uses it.

    The two events of `join` are opened before any other, so they last at least as long. One of them is a token:
    it is set when it is made, and the first process that waits for it clears it.
    """
    token = f"{RUN_NAME}-first"
    for each in (f"{RUN_NAME}-several", token, name):
        if not _events.get(each) and sys.platform == "win32":
            handle = windows_function("kernel32", "CreateEventW", wintypes.HANDLE, wintypes.LPVOID, wintypes.BOOL,
                                      wintypes.BOOL, wintypes.LPCWSTR)(None, each != token, each == token, each)
            if not handle:
                raise OSError("a shared event could not be opened")
            _events[each] = handle
    return _events.get(name, 0)


def is_set(event: int) -> bool:
    """Raises OSError if Windows does not clearly answer: a failed read must never look like a clear event."""
    if not event:
        return False
    result = wait(event, 0)
    if result not in (WAIT_OBJECT_0, WAIT_TIMEOUT):
        raise OSError("a shared event could not be read")
    return result == WAIT_OBJECT_0


def change_event(function: str, name: str) -> bool:
    try:
        event = shared_event(name)
    except OSError:
        return False
    return not event or bool(windows_function("kernel32", function, wintypes.BOOL, wintypes.HANDLE)(event))


def join() -> bool:
    """Whether this is the only process that has used this module since a moment when none was running.

    A process that learns of a limit may be unable to tell the others: every write can fail at that moment. So each
    process withdraws the proof of all others beforehand, when it starts to use this module, and can report nothing
    until that has worked. Raises OSError if it did not. What was withdrawn stays so while any of them runs.
    """
    with _guard:
        several = f"{RUN_NAME}-several"
        if RUN_NAME not in _joined:
            first = is_set(shared_event(f"{RUN_NAME}-first")) or sys.platform != "win32"
            if not first and not (change_event("SetEvent", several) and is_set(shared_event(several))):
                raise OSError("the other ATM processes could not be told that this one runs")
            _joined[RUN_NAME] = first
        return _joined[RUN_NAME] and not is_set(shared_event(several))


def continuous(role: str) -> bool:
    """Whether it is established that no limit of this role was lost before now. If not, nothing may be launched.

    A limit that no shared file could hold leaves no trace once every ATM process has ended, so a missing record never
    proves that there was no limit. The proof is a shared event, which is clear whenever the first process opens it and
    which `latch` clears. **Nothing in ATM sets it**: that needs a decision of the owner that ATM cannot confirm yet.
    Only the tests set it. It also counts only while this is the one process that has used this module, see `join`,
    because another one could know of a limit and fail to clear it.
    """
    with _guard:
        try:
            return join() and is_set(shared_event(f"{RUN_NAME}-continuity-{role}")) and not latch(role)
        except OSError:
            return False


def latch(role: str, block: bool = False) -> bool:
    """Whether a limit of this role could not be recorded in any shared file. `block` reports one. Nothing ends it.

    It tells every ATM process on this computer why it is blocked, but only while one that has used it runs. What
    blocks after that is that `continuous` is no longer true. Raises OSError if Windows refuses.
    """
    name = f"{RUN_NAME}-unrecorded-{role}"
    with _guard:
        if block:
            _latched.add(name)  # also blocks this process if Windows refuses
            changed = [change_event("ResetEvent", f"{RUN_NAME}-continuity-{role}"), change_event("SetEvent", name)]
            if not all(changed):  # both were tried, and either one is enough to block the other processes
                raise OSError("a shared event could not be changed")
        return name in _latched or is_set(shared_event(name))


class Job:
    def __init__(self) -> None:
        self._handle = windows_function("kernel32", "CreateJobObjectW", wintypes.HANDLE, wintypes.LPVOID,
                                        wintypes.LPCWSTR)(None, None)
        limits = ExtendedLimits()
        limits.Basic.LimitFlags = KILL_ON_JOB_CLOSE
        try:
            self._check(self._handle)
            self._check(windows_function("kernel32", "SetInformationJobObject", wintypes.BOOL, wintypes.HANDLE,
                                         ctypes.c_int, wintypes.LPVOID, wintypes.DWORD)(
                self._handle, EXTENDED_LIMIT_INFORMATION, ctypes.byref(limits), ctypes.sizeof(limits)))
        except BaseException:
            self.close()
            raise

    @staticmethod
    def _check(success: object) -> None:
        if not success:
            raise ctypes.WinError(ctypes.get_last_error())

    def adopt(self, process: subprocess.Popen) -> None:
        """Take over a suspended process."""
        self._check(windows_function("kernel32", "AssignProcessToJobObject", wintypes.BOOL, wintypes.HANDLE,
                                     wintypes.HANDLE)(self._handle, int(process._handle)))

    def close(self) -> bool:
        """End everything in the job. False if Windows reported a problem."""
        handle, self._handle = self._handle, None
        if not handle:
            return True
        ended = windows_function("kernel32", "TerminateJobObject", wintypes.BOOL, wintypes.HANDLE, wintypes.UINT)(
            handle, 1)
        return close_handle(handle) and bool(ended)


def resume(process: subprocess.Popen) -> None:
    """Undocumented by Windows, but Popen closes the thread handle that the documented function needs."""
    if windows_function("ntdll", "NtResumeProcess", ctypes.c_long, wintypes.HANDLE)(int(process._handle)):
        raise OSError("the process could not be resumed")


@dataclass(frozen=True)
class Finished:
    exit_code: int | None
    output: bytes
    stopped: str = ""  # why the run cannot be trusted as complete, or empty
    lost: bool = False  # part of the output may be missing, e.g. because ATM ended the program
    started: bool = True  # False only if it is certain that the program did not run any code


class Streams:
    """Feeds and reads the program in threads. A thread that fails makes the whole run incomplete."""

    def __init__(self, process: subprocess.Popen) -> None:
        self.process, self.output, self.full, self.problem = process, bytearray(), Event(), ""
        self.lost = False
        self._size, self._lock = 0, Lock()
        self._threads: dict[BinaryIO, Thread] = {}

    def start(self, prompt: bytes) -> None:
        for pipe, work in ((self.process.stdin, lambda: self._feed(prompt)),
                           (self.process.stdout, lambda: self._collect(self.process.stdout, True)),
                           (self.process.stderr, lambda: self._collect(self.process.stderr, False))):
            thread = Thread(target=self._guard, args=(work,), daemon=True)
            thread.start()
            self._threads[pipe] = thread

    def _guard(self, work: Callable[[], None]) -> None:
        try:
            work()
        except Exception as error:  # the text of the error is not kept, because it may contain program output
            self.lost = True
            self.problem = self.problem or f"the output could not be read: {type(error).__name__}"

    def _feed(self, prompt: bytes) -> None:
        try:
            with self.process.stdin as pipe:
                complete = pipe.write(prompt) == len(prompt)
        except OSError:
            complete = False
        if not complete:
            self.problem = self.problem or "the program did not take the whole prompt"

    def _collect(self, pipe: BinaryIO, keep: bool) -> None:
        """Read to the end so that the program never blocks. Error output only counts, as it may hold account data."""
        while chunk := pipe.read1(65536):
            with self._lock:
                if keep:  # also the part of a chunk that still fits, because it may report a limit
                    self.output += chunk[:max(MAX_OUTPUT - self._size, 0)]
                self._size += len(chunk)
                if self._size > MAX_OUTPUT:
                    self.lost = True
                    self.full.set()

    def finish(self) -> str:
        """Call after the program has ended. Closes every pipe, also those that never got a thread."""
        for pipe in (self.process.stdin, self.process.stdout, self.process.stderr):
            thread = self._threads.get(pipe)
            if thread:
                thread.join(10)
                if thread.is_alive():
                    self.lost = True
                    self.problem = self.problem or "the output could not be read to the end"
                    continue  # closing the pipe could block
            try:
                pipe.close()
            except OSError:
                pass  # an unsent rest of the prompt; already reported by the thread
        return "too much output" if self.full.is_set() else self.problem


def end(job: Job, process: subprocess.Popen | None, streams: Streams | None) -> str:
    """Never raises, so that it cannot hide the error that led here."""
    problem = "" if job.close() else "the program could not be ended cleanly"
    if process:
        try:
            if process.poll() is None:
                process.kill()  # needed if it never reached the job
            process.wait(10)
        except (OSError, subprocess.TimeoutExpired):
            problem = "the program could not be ended"
    unread = streams.finish() if streams else ""
    return problem or unread


def run_process(command: list[str], folder: Path, environment: dict[str, str], prompt: bytes, timeout: float,
                gate: Callable[[], AbstractContextManager[None]], wanted: Callable[[], bool]) -> Finished:
    """Call only from RealDispatcher. `gate` raises NotStarted if the launch is no longer allowed.

    It is passed twice: before the program is created, and around the moment it is allowed to run.
    """
    if not REAL_LAUNCHES_AVAILABLE:
        raise LaunchBlocked("real execution is disabled")
    if sys.platform != "win32":
        raise OSError("real programs are supported on Windows only")
    with gate():
        pass
    stopped, process, streams = "", None, None
    job = Job()
    try:
        process = subprocess.Popen(command, cwd=folder, env=environment, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, creationflags=subprocess.CREATE_NO_WINDOW | CREATE_SUSPENDED)
        streams = Streams(process)  # from here on, every pipe is closed whatever fails
        job.adopt(process)
        streams.start(prompt)
        with gate():
            resume(process)
        deadline = time.monotonic() + timeout
        while process.poll() is None and not stopped:
            if time.monotonic() >= deadline:
                stopped = "timeout"
            elif streams.full.is_set():
                stopped = "too much output"
            else:
                try:
                    stopped = "" if wanted() else "cancelled"
                except Exception as error:  # the output so far is kept, because it may report a limit
                    stopped = f"the task could not be checked: {type(error).__name__}"
                if not stopped:
                    time.sleep(0.05)
    finally:
        problem = end(job, process, streams)
    return Finished(process.returncode, bytes(streams.output), stopped or problem, streams.lost or bool(stopped))

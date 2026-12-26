"""Runs one program without a shell, with limits on time and output. Windows only.

The program is started suspended and placed in a job object before it can do anything. Closing the job ends the
program and everything it started, and nothing else. Windows closes the job by itself if ATM crashes.
"""
import ctypes
import subprocess
import sys
import time
from collections.abc import Callable
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path
from threading import Event, Thread
from typing import BinaryIO

MAX_OUTPUT = 1_000_000
CREATE_SUSPENDED = 0x4
KILL_ON_JOB_CLOSE = 0x2000
EXTENDED_LIMIT_INFORMATION = 9


class BasicLimits(ctypes.Structure):
    _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD)]


class ExtendedLimits(ctypes.Structure):
    _fields_ = [("Basic", BasicLimits), ("IoInfo", ctypes.c_uint64 * 6), ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t)]


class Job:
    def __init__(self) -> None:
        self._kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        self._kernel.CreateJobObjectW.restype = wintypes.HANDLE
        self._handle = wintypes.HANDLE(self._kernel.CreateJobObjectW(None, None))
        limits = ExtendedLimits()
        limits.Basic.LimitFlags = KILL_ON_JOB_CLOSE
        try:
            self._check(self._handle)
            self._check(self._kernel.SetInformationJobObject(
                self._handle, EXTENDED_LIMIT_INFORMATION, ctypes.byref(limits), ctypes.sizeof(limits)))
        except BaseException:
            self.close()
            raise

    @staticmethod
    def _check(success: object) -> None:
        if not success:
            raise ctypes.WinError(ctypes.get_last_error())

    def adopt(self, process: subprocess.Popen) -> None:
        """Take over a suspended process and let it run."""
        handle = wintypes.HANDLE(int(process._handle))  # Popen offers no public access to the handle
        self._check(self._kernel.AssignProcessToJobObject(self._handle, handle))
        if ctypes.WinDLL("ntdll").NtResumeProcess(handle):
            raise OSError("the process could not be resumed")

    def close(self) -> None:
        if self._handle:
            self._kernel.TerminateJobObject(self._handle, 1)
            self._kernel.CloseHandle(self._handle)
            self._handle = None


@dataclass(frozen=True)
class Finished:
    exit_code: int
    output: bytes
    stopped: str = ""  # why ATM ended the program, or empty if it ended by itself


def feed(pipe: BinaryIO, data: bytes) -> None:
    try:
        with pipe:
            pipe.write(data)
    except OSError:
        pass  # the program ended without reading everything; its exit code and output tell the rest


def collect(pipe: BinaryIO, kept: bytearray | None, full: Event) -> None:
    """Read to the end so that the program never blocks. Without `kept`, everything is discarded."""
    with pipe:
        while chunk := pipe.read1(65536):
            if kept is not None and not full.is_set():
                kept += chunk[:MAX_OUTPUT - len(kept)]
                if len(kept) == MAX_OUTPUT:
                    full.set()


def run_process(command: list[str], folder: Path, environment: dict[str, str], prompt: bytes, timeout: float,
                wanted: Callable[[], bool]) -> Finished:
    """Error output is discarded, because it may contain account data."""
    if sys.platform != "win32":
        raise OSError("real programs are supported on Windows only")
    output, full, stopped = bytearray(), Event(), ""
    job, process, threads = Job(), None, []
    try:
        process = subprocess.Popen(command, cwd=folder, env=environment, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, creationflags=subprocess.CREATE_NO_WINDOW | CREATE_SUSPENDED)
        try:
            job.adopt(process)
        except BaseException:
            process.kill()  # still suspended, and possibly not in the job yet
            raise
        threads = [Thread(target=feed, args=(process.stdin, prompt), daemon=True),
                   Thread(target=collect, args=(process.stdout, output, full), daemon=True),
                   Thread(target=collect, args=(process.stderr, None, full), daemon=True)]
        for thread in threads:
            thread.start()
        deadline = time.monotonic() + timeout
        while process.poll() is None and not stopped:
            if time.monotonic() >= deadline:
                stopped = "timeout"
            elif full.is_set():
                stopped = "too much output"
            elif not wanted():
                stopped = "cancelled"
            else:
                time.sleep(0.1)
    finally:
        job.close()
        if process:
            process.wait(10)
            for thread in threads:
                thread.join(10)
    if not stopped and full.is_set():
        stopped = "too much output"
    if not stopped and any(thread.is_alive() for thread in threads):
        stopped = "the output could not be read to the end"
    return Finished(process.returncode, bytes(output), stopped)

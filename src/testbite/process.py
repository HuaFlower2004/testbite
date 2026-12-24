"""Runs one command, within limits, and makes sure that nothing it started outlives it.

A mutant can hang, fork servers or allocate memory without end. On Windows every command gets a job
object, which counts the memory of the whole tree and which the kernel tears down even when testbite
itself is killed. Elsewhere it gets a process group of its own, whose memory is added up regularly.
"""

from __future__ import annotations

import contextlib
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

_POLL = 0.1
_LOOK_AGAIN = 0.5
"""Seconds between two looks at the memory where counting it means to visit every process."""
_KEPT_OUTPUT = 200_000


def runs_from_cache() -> bool:
    """Whether `uvx` has started testbite, in an environment that is not meant for anything else."""
    return "archive-v" in sys.prefix


def detached_environment() -> dict[str, str]:
    """Our environment without what is only true for testbite and the folder it was started in.

    Git sets variables for hooks. A test that runs `git commit` in its own temporary directory
    would otherwise commit to the repository that testbite was started from. uv lets PYTHONHOME
    point to the standard library of our interpreter, with which no other version can start, and
    `uvx` puts our own `python` first on the PATH.
    """
    pinned = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_PREFIX")
    kept = {k: v for k, v in os.environ.items() if k.upper() not in pinned}
    if _is_same(kept.get("PYTHONHOME", ""), sys.base_prefix):
        del kept["PYTHONHOME"]
    if runs_from_cache():
        ours = Path(sys.prefix, "Scripts" if sys.platform == "win32" else "bin")
        folders = kept.get("PATH", "").split(os.pathsep)
        kept["PATH"] = os.pathsep.join(f for f in folders if not _is_same(f, ours))
    return kept


def _is_same(one: str, other: str | Path) -> bool:
    return bool(one) and os.path.normcase(Path(one)) == os.path.normcase(Path(other))


class Cancelled(Exception):
    """The run was stopped by the user or by the budget."""


@dataclass(frozen=True)
class Finished:
    code: int | None
    """None when the command did not get to its end."""
    output: str
    """The end of stdout and stderr, interleaved."""
    seconds: float
    peak_memory: int = 0
    """The most bytes that the whole tree was seen to use."""
    stopped: str = ""
    """The limit that was exceeded: "timeout", "memory" or none."""


def run(
    command: str | Sequence[str | Path],
    *,
    cwd: Path,
    env: Mapping[str, str],
    timeout: float,
    memory: int,
    scratch: Path,
    cancelled: Callable[[], bool] = lambda: False,
    stalled: Callable[[], bool] = lambda: False,
    kept_output: int = _KEPT_OUTPUT,
) -> Finished:
    """Run to the end, to a limit or to cancellation, then kill whatever is left of the tree.

    A command in one piece is a Windows command line whose quoting has to stay as it is.
    `memory` is in bytes, for all processes together.
    `stalled` is asked regularly and ends the run like the timeout does.
    """
    words = command if isinstance(command, str) else [str(part) for part in command]
    # A file instead of a pipe: a grandchild that survives would keep a pipe open and block us.
    with tempfile.TemporaryFile(dir=scratch) as sink:
        started = time.monotonic()
        tree = _Tree(words, cwd, dict(env), sink, memory)
        code, stopped = None, ""
        try:
            while code is None and not stopped:
                if cancelled():
                    raise Cancelled
                left = started + timeout - time.monotonic()
                if left <= 0 or stalled():
                    stopped = "timeout"
                elif tree.peak_memory() > memory:
                    stopped = "memory"
                else:
                    with contextlib.suppress(subprocess.TimeoutExpired):
                        code = tree.process.wait(min(_POLL, left))
            peak = tree.peak_memory()
        finally:
            tree.kill()
        seconds = time.monotonic() - started
        size = sink.seek(0, os.SEEK_END)
        sink.seek(max(0, size - kept_output))
        output = sink.read().decode("utf-8", "replace").replace("\r\n", "\n")
        return Finished(code, output, seconds, peak, stopped)


if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _ntdll = ctypes.WinDLL("ntdll")
    _kernel32.CreateJobObjectW.restype = wintypes.HANDLE
    _kernel32.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
    _kernel32.OpenProcess.restype = wintypes.HANDLE
    _kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    _kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    _kernel32.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
    _kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    _kernel32.SetInformationJobObject.argtypes = [
        wintypes.HANDLE,
        ctypes.c_int,
        wintypes.LPVOID,
        wintypes.DWORD,
    ]
    _kernel32.QueryInformationJobObject.argtypes = [
        wintypes.HANDLE,
        ctypes.c_int,
        wintypes.LPVOID,
        wintypes.DWORD,
        wintypes.LPVOID,
    ]
    _kernel32.GlobalMemoryStatusEx.argtypes = [wintypes.LPVOID]
    _ntdll.NtResumeProcess.argtypes = [wintypes.HANDLE]

    _CREATE_SUSPENDED = 0x4
    _KILL_ON_CLOSE, _LIMIT_JOB_MEMORY = 0x2000, 0x200
    _EXTENDED_LIMITS = 9
    _QUOTA_TERMINATE_SUSPEND = 0x0100 | 0x0001 | 0x0800

    class _Limits(ctypes.Structure):
        """JOBOBJECT_EXTENDED_LIMIT_INFORMATION, with the fields that are not used spelled out."""

        _fields_ = (
            ("PerProcessUserTimeLimit", ctypes.c_int64),
            ("PerJobUserTimeLimit", ctypes.c_int64),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
            ("IoCounters", ctypes.c_uint64 * 6),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        )

    class _MemoryStatus(ctypes.Structure):
        """MEMORYSTATUSEX."""

        _fields_ = (
            ("Length", wintypes.DWORD),
            ("MemoryLoad", wintypes.DWORD),
            ("TotalPhysical", ctypes.c_uint64),
            ("AvailablePhysical", ctypes.c_uint64),
            ("TotalWithPageFile", ctypes.c_uint64),
            ("AvailableWithPageFile", ctypes.c_uint64),
            ("Virtual", ctypes.c_uint64 * 3),
        )

    def free_memory() -> int:
        """Bytes that nothing else on this machine needs at the moment."""
        status = _MemoryStatus(Length=ctypes.sizeof(_MemoryStatus))
        _kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
        return min(status.AvailablePhysical, status.AvailableWithPageFile)

    class _Tree:
        def __init__(
            self, command: str | list[str], cwd: Path, env: dict[str, str], sink, memory: int
        ) -> None:
            self._job = _kernel32.CreateJobObjectW(None, None)
            # A little above the limit the kernel refuses to give out more. That stops what is
            # faster than we look. Below the limit it would only turn into some error in a test.
            limits = _Limits(
                LimitFlags=_KILL_ON_CLOSE | _LIMIT_JOB_MEMORY, JobMemoryLimit=memory + memory // 4
            )
            _kernel32.SetInformationJobObject(
                self._job, _EXTENDED_LIMITS, ctypes.byref(limits), ctypes.sizeof(limits)
            )
            # Suspended until it is in the job, so that it cannot start a child outside of it.
            flags = _CREATE_SUSPENDED | subprocess.CREATE_NEW_PROCESS_GROUP
            try:
                self.process = subprocess.Popen(
                    command,
                    cwd=cwd,
                    env=env,
                    stdin=subprocess.DEVNULL,
                    stdout=sink,
                    stderr=sink,
                    creationflags=flags,
                )
            except OSError:
                _kernel32.CloseHandle(self._job)
                raise
            handle = _kernel32.OpenProcess(_QUOTA_TERMINATE_SUSPEND, False, self.process.pid)
            _kernel32.AssignProcessToJobObject(self._job, handle)
            _ntdll.NtResumeProcess(handle)
            _kernel32.CloseHandle(handle)

        def peak_memory(self) -> int:
            limits = _Limits()
            _kernel32.QueryInformationJobObject(
                self._job, _EXTENDED_LIMITS, ctypes.byref(limits), ctypes.sizeof(limits), None
            )
            return limits.PeakJobMemoryUsed

        def kill(self) -> None:
            _kernel32.TerminateJobObject(self._job, 1)
            _kernel32.CloseHandle(self._job)
            self.process.wait()

else:

    def free_memory() -> int:
        """Bytes that nothing else on this machine needs at the moment, or a guess."""
        with contextlib.suppress(OSError):
            for line in Path("/proc/meminfo").read_text().splitlines():
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) * 1024
        with contextlib.suppress(OSError, ValueError):
            return os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") // 2
        return 0

    def _memory_of(group: int) -> int:
        """Bytes that all processes of a group use, or 0 when the system does not tell.

        A limit that the kernel enforces would be RLIMIT_AS, but it counts addresses. V8, the JVM
        and the sanitizers reserve far more of those than they use and would not even start.
        """
        total = 0
        if sys.platform.startswith("linux"):
            for process in Path("/proc").glob("[0-9]*"):
                with contextlib.suppress(OSError):  # it has ended in the meantime
                    # The name of the program comes second, in brackets, and may hold anything.
                    fields = (process / "stat").read_bytes().rpartition(b")")[2].split()
                    if int(fields[2]) == group:
                        status = (process / "status").read_bytes()
                        held = re.findall(rb"^Vm(?:RSS|Swap):\s+(\d+) kB", status, re.MULTILINE)
                        total += 1024 * sum(map(int, held))
            return total
        with contextlib.suppress(OSError):
            listed = subprocess.run(["ps", "-A", "-o", "pgid=", "-o", "rss="], capture_output=True)
            for line in listed.stdout.splitlines():
                owner, kilobytes = line.split()
                total += int(kilobytes) * 1024 if int(owner) == group else 0
        return total

    class _Tree:
        def __init__(
            self, command: str | list[str], cwd: Path, env: dict[str, str], sink, memory: int
        ) -> None:
            self._limit = memory
            self._peak = 0
            self._next_look = 0.0
            self.process = subprocess.Popen(
                command,
                cwd=cwd,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=sink,
                stderr=sink,
                start_new_session=True,
            )

        def peak_memory(self) -> int:
            if time.monotonic() >= self._next_look:
                used = _memory_of(self.process.pid)
                self._peak = max(self._peak, used)
                pause = _LOOK_AGAIN if used < self._limit / 2 else 0
                self._next_look = time.monotonic() + pause
            return self._peak

        def kill(self) -> None:
            # The lookup fails when everything in the group has already exited.
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(self.process.pid, signal.SIGKILL)
            self.process.wait()

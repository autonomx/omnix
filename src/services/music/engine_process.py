"""The engine's process, seen from the service: started, spoken to, and ended with everything it started.

On Windows it runs in a job object that ends with its last handle, so nothing stays behind if the service itself dies.
"""
from __future__ import annotations

import contextlib
import json
import logging
import os
import queue
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from app.models import packs

logger = logging.getLogger(__name__)

Event = dict[str, Any]
_END_SECONDS = 15.0
_CREATE_SUSPENDED = 0x4


class _Job:
    """A Windows job object that ends its processes with it."""

    def __init__(self) -> None:
        self._handle: Any = None
        if sys.platform != "win32":
            return
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

        class Basic(ctypes.Structure):
            _fields_ = [
                ("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD)]

        class Extended(ctypes.Structure):
            _fields_ = [
                ("BasicLimitInformation", Basic), ("IoInfo", ctypes.c_ulonglong * 6),
                ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

        class Accounting(ctypes.Structure):
            _fields_ = [
                ("TotalUserTime", ctypes.c_int64), ("TotalKernelTime", ctypes.c_int64),
                ("ThisPeriodTotalUserTime", ctypes.c_int64), ("ThisPeriodTotalKernelTime", ctypes.c_int64),
                ("TotalPageFaultCount", wintypes.DWORD), ("TotalProcesses", wintypes.DWORD),
                ("ActiveProcesses", wintypes.DWORD), ("TotalTerminatedProcesses", wintypes.DWORD)]

        kernel32.CreateJobObjectW.restype = wintypes.HANDLE
        kernel32.CreateJobObjectW.argtypes = (ctypes.c_void_p, wintypes.LPCWSTR)
        kernel32.SetInformationJobObject.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)
        kernel32.QueryInformationJobObject.argtypes = (
            wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p)
        kernel32.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
        kernel32.TerminateJobObject.argtypes = (wintypes.HANDLE, wintypes.UINT)
        kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
        self._kernel32, self._ctypes, self._accounting = kernel32, ctypes, Accounting
        handle = kernel32.CreateJobObjectW(None, None)
        limits = Extended()
        limits.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not handle or not kernel32.SetInformationJobObject(
                handle, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
            raise ctypes.WinError(ctypes.get_last_error())
        self._handle = handle

    def add(self, process: subprocess.Popen[str]) -> None:
        if self._handle is not None and not self._kernel32.AssignProcessToJobObject(
                self._handle, int(process._handle)):  # type: ignore[attr-defined]
            raise self._ctypes.WinError(self._ctypes.get_last_error())

    def resume(self, process: subprocess.Popen[str]) -> None:
        if self._handle is None:
            return
        resume = self._ctypes.WinDLL("ntdll").NtResumeProcess
        resume.argtypes = (self._ctypes.c_void_p,)
        if resume(int(process._handle)):  # type: ignore[attr-defined]
            raise OSError("The music engine's process could not be started.")

    def running(self) -> int:
        if self._handle is None:
            return 0
        counts = self._accounting()
        if not self._kernel32.QueryInformationJobObject(
                self._handle, 1, self._ctypes.byref(counts), self._ctypes.sizeof(counts), None):
            return 0
        return int(counts.ActiveProcesses)

    def end(self) -> None:
        if self._handle is not None:
            self._kernel32.TerminateJobObject(self._handle, 1)

    def close(self) -> None:
        handle, self._handle = self._handle, None
        if handle is not None:
            self._kernel32.CloseHandle(handle)


def engine_command(engine: str, python: str = "") -> list[str]:
    """How the engine's process is started, in the service's own Python unless ``python`` names another one."""
    if not python and packs.desktop_mode():
        # The desktop app: the bundled interpreter with the music runtime pack alone, as the service itself.
        return [sys.executable, "-S", "-m", "app.desktop.service_boot", "music-engine", engine]
    return [python or sys.executable, "-m", "services.music.engine_child", engine]


class EngineProcess:
    """One engine process. ``on_event`` gets its answers, and ``{"event": "exit"}`` when it ends by itself.

    ``python`` is the interpreter of an engine with an environment of its own; the service's own otherwise.
    """

    def __init__(self, engine: str, on_event: Callable[[EngineProcess, Event], None], *,
                 python: str = "", environ: dict[str, str] | None = None) -> None:
        self._on_event = on_event
        self._ending = False
        self._mutex = threading.Lock()
        self._job = _Job()
        options: dict[str, Any] = {} if sys.platform == "win32" else {"start_new_session": True}
        if sys.platform == "win32":
            options["creationflags"] = subprocess.CREATE_NO_WINDOW | _CREATE_SUSPENDED
        # Started suspended: an environment's python.exe may only start the real Python, which must be in the job too.
        self._process = subprocess.Popen(
            engine_command(engine, python), stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", bufsize=1,
            cwd=Path(__file__).resolve().parents[2], env=environ, **options)
        try:
            self._job.add(self._process)
            self._job.resume(self._process)
        except BaseException:
            self._process.kill()
            raise
        self._commands: queue.SimpleQueue[str | None] = queue.SimpleQueue()
        self._writer = threading.Thread(target=self._write, name="music-engine-commands", daemon=True)
        self._writer.start()
        threading.Thread(target=self._read, name="music-engine-answers", daemon=True).start()

    @property
    def pid(self) -> int:
        return self._process.pid

    def send(self, command: dict[str, Any]) -> None:
        """Returns at once: a long command fills the pipe, and waits there until the child reads it."""
        with self._mutex:
            if not self._ending:
                self._commands.put(json.dumps(command) + "\n")

    def _write(self) -> None:
        assert self._process.stdin is not None
        while (line := self._commands.get()) is not None:
            with contextlib.suppress(OSError, ValueError):
                # A child that has just died: its exit is reported by the reader.
                self._process.stdin.write(line)
                self._process.stdin.flush()

    def _read(self) -> None:
        assert self._process.stdout is not None
        for line in self._process.stdout:
            try:
                event = json.loads(line)
            except ValueError:
                logger.warning("The music engine wrote something that isn't an answer")
                continue
            if not self._ending:
                self._on_event(self, event)
        code = self._process.wait()
        if not self._ending:
            self._on_event(self, {"event": "exit", "code": code})

    def end(self) -> bool:
        """End the process and everything it started. ``True`` when nothing of it is left."""
        with self._mutex:
            self._ending = True
        self._commands.put(None)
        self._job.end()
        if sys.platform != "win32":
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(self._process.pid, signal.SIGKILL)
        with contextlib.suppress(OSError):
            self._process.kill()
        deadline = time.monotonic() + _END_SECONDS
        try:
            self._process.wait(timeout=_END_SECONDS)
        except subprocess.TimeoutExpired:
            return False
        while self._job.running() and time.monotonic() < deadline:
            time.sleep(0.05)
        if self._job.running():
            # Asked again, the job must still know what is left of it.
            return False
        self._job.close()
        self._writer.join(timeout=2.0)
        with contextlib.suppress(OSError):
            if self._process.stdin is not None:
                self._process.stdin.close()
        return True

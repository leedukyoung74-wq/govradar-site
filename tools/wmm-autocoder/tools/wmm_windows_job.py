#!/usr/bin/env python3
"""Fail-closed Windows Job Object containment for one approved AutoCoder child.

A kill-on-close job ensures the worker family is terminated if the supervisor
process dies *after assignment*. This is defense in depth; initial Popen to
AssignProcessToJobObject is not atomic. Persistent WORKER_LAUNCH_INTENT still
prevents automatic duplicate launches after a crash in that window.

Only the foreground supervisor uses this module; it never runs a scheduler.
No packages besides Python's standard library are needed.
"""
from __future__ import annotations

import os
import subprocess

from wmm_local_autocoder import Blocked


def _is_windows():
    return os.name == 'nt'


def _kernel32():
    if not _is_windows():
        raise Blocked('WINDOWS_JOB_REQUIRES_WINDOWS')
    import ctypes
    from ctypes import wintypes

    class BasicLimit(ctypes.Structure):
        _fields_ = [
            ('PerProcessUserTimeLimit', ctypes.c_longlong),
            ('PerJobUserTimeLimit', ctypes.c_longlong),
            ('LimitFlags', wintypes.DWORD),
            ('MinimumWorkingSetSize', ctypes.c_size_t),
            ('MaximumWorkingSetSize', ctypes.c_size_t),
            ('ActiveProcessLimit', wintypes.DWORD),
            ('Affinity', ctypes.c_size_t),
            ('PriorityClass', wintypes.DWORD),
            ('SchedulingClass', wintypes.DWORD),
        ]

    class IoCounters(ctypes.Structure):
        _fields_ = [
            ('ReadOperationCount', ctypes.c_ulonglong),
            ('WriteOperationCount', ctypes.c_ulonglong),
            ('OtherOperationCount', ctypes.c_ulonglong),
            ('ReadTransferCount', ctypes.c_ulonglong),
            ('WriteTransferCount', ctypes.c_ulonglong),
            ('OtherTransferCount', ctypes.c_ulonglong),
        ]

    class ExtendedLimit(ctypes.Structure):
        _fields_ = [
            ('BasicLimitInformation', BasicLimit),
            ('IoInfo', IoCounters),
            ('ProcessMemoryLimit', ctypes.c_size_t),
            ('JobMemoryLimit', ctypes.c_size_t),
            ('PeakProcessMemoryUsed', ctypes.c_size_t),
            ('PeakJobMemoryUsed', ctypes.c_size_t),
        ]

    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    kernel.SetInformationJobObject.argtypes = [wintypes.HANDLE, wintypes.INT,
                                                wintypes.LPVOID, wintypes.DWORD]
    kernel.SetInformationJobObject.restype = wintypes.BOOL
    kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    kernel.AssignProcessToJobObject.restype = wintypes.BOOL
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL
    return ctypes, kernel, ExtendedLimit


class WindowsKillOnCloseJob:
    """Exclusive, noninheritable Job handle. No permissive breakaway flag."""

    def __init__(self):
        ctypes, kernel, extended = _kernel32()
        handle = kernel.CreateJobObjectW(None, None)
        if not handle:
            raise Blocked('WINDOWS_JOB_CREATE_FAILED')
        self._handle = handle
        self._kernel = kernel
        self._ctypes = ctypes
        limits = extended()
        # Windows JobObjectExtendedLimitInformation = 9.
        # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000.
        limits.BasicLimitInformation.LimitFlags = 0x2000
        if not kernel.SetInformationJobObject(handle, 9, ctypes.byref(limits),
                                              ctypes.sizeof(limits)):
            self.close()
            raise Blocked('WINDOWS_JOB_LIMIT_SETUP_FAILED')

    def assign(self, child):
        if self._handle is None:
            raise Blocked('WINDOWS_JOB_ALREADY_CLOSED')
        process_handle = getattr(child, '_handle', None)
        if process_handle is None:
            raise Blocked('WINDOWS_PROCESS_HANDLE_MISSING')
        if not self._kernel.AssignProcessToJobObject(
                self._handle, self._ctypes.c_void_p(int(process_handle))):
            raise Blocked('WINDOWS_JOB_ASSIGN_FAILED')

    def close(self):
        handle, self._handle = self._handle, None
        if handle is not None and not self._kernel.CloseHandle(handle):
            raise Blocked('WINDOWS_JOB_CLOSE_FAILED')


class JobBoundChild:
    """Wait for the shell; close job to terminate any remaining descendants."""

    _wmm_job_owned = True

    def __init__(self, process, job):
        self._process = process
        self._job = job
        self.pid = process.pid

    def close_job(self):
        self._job.close()

    def poll(self):
        return self._process.poll()

    def wait(self, timeout=None):
        try:
            if timeout is None:
                return self._process.wait()
            return self._process.wait(timeout=timeout)
        finally:
            # Even successful powershell.exe exit does not prove that its
            # Python descendants exited. Job close kills any remaining ones.
            self.close_job()


def spawn_guarded_windows_child(cmd, *, cwd, popen=subprocess.Popen,
                                job_factory=WindowsKillOnCloseJob):
    """Spawn and attach a child; never return an uncontained worker.

    If assignment fails after Popen, request termination of the exact child
    tree, then signal HOLD. Persistent launch intent stops automatic replay.
    The initial spawn-to-assign window cannot be eliminated with Popen alone.
    """
    if not _is_windows():
        raise Blocked('WINDOWS_JOB_REQUIRES_WINDOWS')
    job = job_factory()  # Before spawning; fail closed if OS disallows jobs.
    child = None
    try:
        child = popen(cmd, cwd=cwd, stdin=None, stdout=None, stderr=None)
        try:
            job.assign(child)
        except BaseException as exc:
            # Do not leave an uncontained PowerShell/Python family on a
            # failed assignment. Target only the PID we just spawned.
            from wmm_supervisor import stop_active_child_tree
            try:
                stop_active_child_tree(child, windows=True)
            except BaseException:
                raise Blocked('WINDOWS_JOB_ASSIGN_AND_TERMINATION_UNCERTAIN') from exc
            raise Blocked('WINDOWS_JOB_ASSIGN_DENIED_CHILD_STOPPED') from exc
        return JobBoundChild(child, job)
    except BaseException:
        job.close()
        raise

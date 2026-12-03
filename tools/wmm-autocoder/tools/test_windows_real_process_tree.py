"""Windows Actions-only subprocess smoke test: kill a synthetic process TREE.

Runs two short-lived local Python processes. No model/network/deploy.
This test intentionally terminates ONLY the subprocess tree it created.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

if os.name != 'nt':
    raise SystemExit('Windows CI only; not runnable on Linux')

from wmm_supervisor import stop_active_child_tree

KERNEL = ctypes.WinDLL('kernel32', use_last_error=True)
KERNEL.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
KERNEL.OpenProcess.restype = wintypes.HANDLE
KERNEL.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
KERNEL.GetExitCodeProcess.restype = wintypes.BOOL
KERNEL.CloseHandle.argtypes = [wintypes.HANDLE]
KERNEL.CloseHandle.restype = wintypes.BOOL


def is_alive(pid: int) -> bool:
    handle = KERNEL.OpenProcess(0x1000, False, pid)
    if not handle:
        return False
    try:
        status = wintypes.DWORD()
        if not KERNEL.GetExitCodeProcess(handle, ctypes.byref(status)):
            raise RuntimeError('GetExitCodeProcess failed')
        return status.value == 259
    finally:
        KERNEL.CloseHandle(handle)


with tempfile.TemporaryDirectory(prefix='wmm-tree-test-') as d:
    root = Path(d)
    marker = root / 'grandchild.pid'
    parent_script = root / 'parent.py'
    parent_script.write_text('''from pathlib import Path
import subprocess
import sys
p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL)
Path(sys.argv[1]).write_text(str(p.pid))
p.wait()
''', encoding='utf-8')
    parent = subprocess.Popen([sys.executable, str(parent_script), str(marker)],
                              stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL,
                              creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    pid = None
    try:
        for _ in range(100):
            if marker.exists():
                pid = int(marker.read_text(encoding='utf-8'))
                break
            if parent.poll() is not None:
                raise AssertionError('synthetic parent exited before spawning child')
            time.sleep(0.05)
        assert pid is not None and is_alive(pid), 'grandchild must be alive before shutdown'
        stop_active_child_tree(parent, windows=True)
        for _ in range(100):
            if not is_alive(pid):
                break
            time.sleep(0.05)
        assert parent.poll() is not None, 'parent still running'
        assert not is_alive(pid), 'grandchild survived taskkill /T!'
        print('WINDOWS_REAL_SYNTHETIC_PROCESS_TREE_TERMINATION_PASS')
    finally:
        if parent.poll() is None:
            subprocess.run(['taskkill','/PID',str(parent.pid),'/T','/F'],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=10, check=False)

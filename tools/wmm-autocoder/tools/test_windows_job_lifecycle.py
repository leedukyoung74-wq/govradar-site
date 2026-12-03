"""Windows Actions-only: OS Job Object kills isolated synthetic descendants.

No WMM user PC, Ollama, Git work orders, services, or network are touched.
Only processes spawned by this test are terminated.
"""
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

if os.name != 'nt':
    raise SystemExit('WINDOWS_ONLY_QA')
from wmm_windows_job import spawn_guarded_windows_child

kernel = ctypes.WinDLL('kernel32', use_last_error=True)
kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel.OpenProcess.restype = wintypes.HANDLE
kernel.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
kernel.GetExitCodeProcess.restype = wintypes.BOOL
kernel.CloseHandle.argtypes = [wintypes.HANDLE]
kernel.CloseHandle.restype = wintypes.BOOL


def live(pid):
    handle = kernel.OpenProcess(0x1000, False, int(pid))
    if not handle:
        return False
    try:
        code = wintypes.DWORD()
        if not kernel.GetExitCodeProcess(handle, ctypes.byref(code)):
            raise RuntimeError('GetExitCodeProcess failed')
        return code.value == 259  # STILL_ACTIVE
    finally:
        kernel.CloseHandle(handle)


def wait_dead(pid, seconds=10):
    for _ in range(int(seconds / .05)):
        if not live(pid):
            return
        time.sleep(.05)
    raise AssertionError('Owned test process survived job close: ' + str(pid))


with tempfile.TemporaryDirectory(prefix='wmm-job-qa-') as td:
    root = Path(td)
    marker = root / 'grandchild.pid'
    parent_py = root / 'parent.py'
    # Parent creates a grandchild and waits; killing the job must kill BOTH.
    parent_py.write_text('''from pathlib import Path
import subprocess
import sys
p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL)
Path(sys.argv[1]).write_text(str(p.pid), encoding='utf-8')
p.wait()
''', encoding='utf-8')
    owned = spawn_guarded_windows_child([sys.executable, str(parent_py), str(marker)], cwd=str(root))
    grandchild = None
    try:
        for _ in range(100):
            if marker.exists():
                grandchild = int(marker.read_text('utf-8'))
                break
            if owned.poll() is not None:
                raise AssertionError('Job parent exited unexpectedly')
            time.sleep(.05)
        assert grandchild and live(grandchild) and live(owned.pid)
        owned.close_job()  # KILL_ON_JOB_CLOSE must terminate entire tree.
        owned.wait(timeout=15)
        wait_dead(owned.pid)
        wait_dead(grandchild)
        print('WINDOWS_JOB_OBJECT_PARENT_AND_GRANDCHILD_TERMINATED_PASS')
    finally:
        owned.close_job()
        # Test-only recovery in case Job assignment or termination broke.
        if owned.poll() is None:
            subprocess.run(['taskkill', '/PID', str(owned.pid), '/T', '/F'],
                           capture_output=True, timeout=10, check=False)
        if grandchild and live(grandchild):
            subprocess.run(['taskkill', '/PID', str(grandchild), '/F'],
                           capture_output=True, timeout=10, check=False)

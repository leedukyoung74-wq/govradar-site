"""Windows CI: forcibly kill synthetic supervisor; its Job should kill descendants.

This ONLY terminates isolated Python processes created by this test, not WMM,
Ollama, other users' tasks, schedules, or the real PC.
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
        exit_code = wintypes.DWORD()
        if not kernel.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
            raise RuntimeError('GetExitCodeProcess failed')
        return exit_code.value == 259  # STILL_ACTIVE
    finally:
        kernel.CloseHandle(handle)


def wait_gone(pid, seconds=12):
    for _ in range(int(seconds/.05)):
        if not live(pid):
            return
        time.sleep(.05)
    raise AssertionError('Process survived abrupt supervisor death: ' + str(pid))


with tempfile.TemporaryDirectory(prefix='wmm-job-crash-qa-') as td:
    root = Path(td)
    worker_marker = root/'worker.pid'
    grandchild_marker = root/'grandchild.pid'
    keeper = root/'keeper.py'
    worker = root/'worker.py'
    worker.write_text('''from pathlib import Path
import subprocess
import sys
p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL)
Path(sys.argv[1]).write_text(str(p.pid), encoding='utf-8')
p.wait()
''', encoding='utf-8')
    source_tools = str(Path(__file__).resolve().parent)
    keeper.write_text('''from pathlib import Path
import sys
import time
sys.path.insert(0, sys.argv[1])
from wmm_windows_job import spawn_guarded_windows_child
child = spawn_guarded_windows_child(
    [sys.executable, sys.argv[2], sys.argv[3]], cwd=sys.argv[4])
Path(sys.argv[5]).write_text(str(child.pid), encoding='utf-8')
while True:
    time.sleep(.25)
''', encoding='utf-8')
    owner = subprocess.Popen([sys.executable, str(keeper), source_tools,
                              str(worker), str(grandchild_marker), str(root),
                              str(worker_marker)], cwd=str(root),
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL,
                             creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    worker_pid = None
    grandchild_pid = None
    try:
        for _ in range(150):
            if worker_marker.exists() and grandchild_marker.exists():
                worker_pid = int(worker_marker.read_text('utf-8'))
                grandchild_pid = int(grandchild_marker.read_text('utf-8'))
                break
            if owner.poll() is not None:
                raise AssertionError('Synthetic owner failed before creating child')
            time.sleep(.05)
        assert worker_pid and grandchild_pid
        assert live(owner.pid) and live(worker_pid) and live(grandchild_pid)
        # Kill ONLY the synthetic supervisor. Deliberately do NOT use /T;
        # kernel Job handle close, not taskkill recursion, must kill children.
        stop = subprocess.run(['taskkill','/PID',str(owner.pid),'/F'],
                              capture_output=True,text=True,timeout=15,check=False)
        assert stop.returncode == 0, stop.stderr
        owner.wait(timeout=15)
        wait_gone(worker_pid)
        wait_gone(grandchild_pid)
        print('WINDOWS_JOB_OBJECT_SUPERVISOR_HARD_KILL_DESCENDANTS_PASS')
    finally:
        for pid in (owner.pid, worker_pid, grandchild_pid):
            if pid and live(pid):
                subprocess.run(['taskkill', '/PID', str(pid), '/T', '/F'],
                               capture_output=True, timeout=10, check=False)

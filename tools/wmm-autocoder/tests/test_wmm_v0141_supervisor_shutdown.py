"""v0.14.1: fail-closed worker crash classification and process-tree shutdown.

No actual Windows worker, model, or production jobs are started by these tests.
"""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
spec = importlib.util.spec_from_file_location('wmm_shutdown_test', ROOT/'tools'/'wmm_supervisor.py')
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)
import wmm_local_autocoder as M


class TreeChild:
    def __init__(self, pid=4242):
        self.pid = pid
        self.alive = True
        self.terminated = False
    def poll(self): return None if self.alive else 137
    def wait(self, timeout=None):
        if timeout is None: raise KeyboardInterrupt()
        return 137 if not self.alive else None
    def terminate(self):
        self.terminated = True
        self.alive = False


class TreeShutdown(unittest.TestCase):
    def test_windows_kills_entire_tree_not_only_powershell(self):
        child = TreeChild()
        commands = []
        def mock_run(args, **kw):
            commands.append(args)
            self.assertTrue(kw['check'] is False)
            child.alive = False
            return SimpleNamespace(returncode=0)
        S.stop_active_child_tree(child, windows=True, run=mock_run)
        self.assertEqual(commands, [['taskkill', '/PID', '4242', '/T', '/F']])
        self.assertFalse(child.terminated)

    def test_taskkill_error_does_not_claim_success(self):
        child = TreeChild()
        with self.assertRaisesRegex(M.Blocked, 'CHILD_PROCESS_TREE_KILL_FAILED'):
            S.stop_active_child_tree(child, windows=True,
                                     run=lambda *a, **k: SimpleNamespace(returncode=1))
        self.assertTrue(child.alive)

    def test_missing_pid_prevents_windows_unsafe_shell_only_termination(self):
        child = TreeChild(pid=0)
        with self.assertRaisesRegex(M.Blocked, 'CHILD_PROCESS_TREE_PID_UNAVAILABLE'):
            S.stop_active_child_tree(child, windows=True,
                                     run=lambda *a, **k: self.fail('must not run'))

    def test_completed_child_does_not_trigger_taskkill(self):
        child = TreeChild()
        child.alive = False
        S.stop_active_child_tree(child, windows=True,
                                 run=lambda *a, **k: self.fail('already dead'))

    def test_powershell_safety_holds_exit_2_and_crash_1(self):
        source = (ROOT/'scripts'/'START_WMM_AUTOCODER.ps1').read_text('utf-8')
        self.assertIn('trap {', source)
        self.assertIn('WMM_START_SAFETY_HOLD:', source)
        self.assertIn('exit 2', source)
        self.assertIn('$WorkerExitCode -eq 1', source)
        self.assertIn('WMM_WORKER_UNEXPECTED_EXIT_1', source)
        self.assertIn('exit 1', source)
        self.assertLess(source.index("trap {"), source.index('if ($PilotOnce)'))

    def test_unexpected_supervisor_exception_keeps_child_tracked_until_cleanup(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            repo=root/'repo'; repo.mkdir()
            subprocess.run(['git','init','-q'],cwd=repo,check=True)
            (repo/'seed.py').write_text('x=1\n')
            subprocess.run(['git','add','.'],cwd=repo,check=True)
            subprocess.run(['git','-c','user.name=QA','-c','user.email=qa@invalid.local',
                            'commit','-qm','init'],cwd=repo,check=True)
            subprocess.run(['git','remote','add','origin',
                            'https://github.com/leedukyoung74-wq/govradar-site.git'],cwd=repo,check=True)
            state=root/'state'
            state.mkdir()
            (state/'pc-config.json').write_text(json.dumps({'repo':str(repo),'mode':'local_inbox_only'}))
            db=M.db_connect(state)
            try: M.ensure_state_repo_binding(db,repo,state)
            finally: db.close()
            child=TreeChild(pid=123)
            def raise_unexpected(timeout=None):
                raise RuntimeError('fake OS process handle broke')
            child.wait=raise_unexpected
            def synthetic_cleanup(_child):
                _child.terminate()
                raise M.Blocked('CHILD_PROCESS_TERMINATION_UNCERTAIN')
            # Never pass the fake child PID to Windows taskkill.
            with patch.object(S, 'stop_active_child_tree', side_effect=synthetic_cleanup):
                result=S.supervise(state,spawn=lambda:child,sleep=lambda t:self.fail('no retry'))
            self.assertEqual(result['status'], 'HOLD_CHILD_SHUTDOWN_UNCERTAIN')
            self.assertIn('CHILD_PROCESS_TERMINATION_UNCERTAIN', result['reason_code'])
            self.assertFalse(child.alive)
            self.assertTrue(child.terminated)
            self.assertEqual(result['restart_count'],0)
            self.assertEqual(json.loads((state/'supervisor_status.json').read_text())['status'],
                             'HOLD_CHILD_SHUTDOWN_UNCERTAIN')


if __name__ == '__main__':
    unittest.main()

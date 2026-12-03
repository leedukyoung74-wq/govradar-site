"""Bounded process crash recovery: purely synthetic child processes, no OS daemon."""
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
spec=importlib.util.spec_from_file_location('wmm_supervisor_test',ROOT/'tools'/'wmm_supervisor.py')
S=importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)
M=__import__('wmm_local_autocoder')


def git(repo,*args):
    return subprocess.run(['git',*args],cwd=repo,check=True,text=True,capture_output=True).stdout.strip()

class FakeChild:
    def __init__(self, code): self.code=code
    def wait(self): return self.code

class V014Supervisor(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.repo=self.root/'repo'
        self.repo.mkdir()
        git(self.repo,'init','-q')
        (self.repo/'tools').mkdir()
        (self.repo/'tools'/'seed.py').write_text('x=1\n')
        git(self.repo,'add','.')
        git(self.repo,'-c','user.name=QA','-c','user.email=qa@invalid.local','commit','-qm','initial')
        git(self.repo,'remote','add','origin','https://github.com/leedukyoung74-wq/govradar-site.git')
        self.state=self.root/'state'
        self.state.mkdir()
        self.config=self.state/'pc-config.json'
        self.config.write_text(json.dumps({'repo':str(self.repo),'mode':'local_inbox_only'}))
        db=M.db_connect(self.state)
        try: M.ensure_state_repo_binding(db,self.repo,self.state)
        finally: db.close()

    def run_fake(self,codes, change=None):
        records=[]
        remaining=iter(codes)
        def spawn():
            code=next(remaining)
            records.append(code)
            if change and len(records)==1: change()
            return FakeChild(code)
        sleeps=[]
        result=S.supervise(self.state,spawn=spawn,sleep=sleeps.append)
        return result,records,sleeps

    def test_clean_shutdown_never_restarts(self):
        result,launched,slept=self.run_fake([0])
        self.assertEqual(result['status'],'STOPPED_CLEAN_NO_RESTART')
        self.assertEqual(launched,[0]);self.assertEqual(slept,[])

    def test_safety_hold_exit_two_never_restarts(self):
        result,launched,slept=self.run_fake([2])
        self.assertEqual(result['status'],'HOLD_WORKER_EXIT_2_NO_RETRY')
        self.assertEqual(launched,[2]);self.assertEqual(slept,[])

    def test_only_unexpected_exit_gets_bounded_restart(self):
        result,launched,slept=self.run_fake([1,1,1])
        self.assertEqual(result['status'],'HOLD_RESTART_BUDGET_EXHAUSTED')
        self.assertEqual(launched,[1,1,1]);self.assertEqual(slept,[5,15])
        self.assertEqual(result['restart_count'],2)
        self.assertFalse(result['production_deployed'])

    def test_recovered_child_runs_then_stops_no_more_restarts(self):
        result,launched,slept=self.run_fake([1,0])
        self.assertEqual(result['status'],'STOPPED_CLEAN_NO_RESTART')
        self.assertEqual(launched,[1,0]);self.assertEqual(slept,[5])

    def test_identity_changed_after_crash_blocks_next_launch(self):
        def change():git(self.repo,'remote','set-url','origin','https://github.com/other/example.git')
        result,launched,slept=self.run_fake([1,0],change=change)
        self.assertEqual(result['status'],'HOLD_SUPERVISOR_SAFETY_GATE')
        self.assertIn('LIVE_REPOSITORY_IDENTITY_CHANGED',result['reason_code'])
        self.assertEqual(launched,[1]);self.assertEqual(slept,[5])

    def test_config_mode_switch_after_crash_blocks_restart(self):
        def change():
            self.config.write_text(json.dumps({'repo':str(self.repo),
                                               'mode':'github_approved_issues'}))
        result, launched, slept = self.run_fake([1,0], change=change)
        self.assertEqual(result['status'], 'HOLD_SUPERVISOR_SAFETY_GATE')
        self.assertIn('SUPERVISOR_PC_CONFIG_CHANGED', result['reason_code'])
        self.assertEqual(launched, [1])

    def test_worker_running_prevents_first_launch(self):
        with M.single_runner_lock(self.state):
            result,launched,slept=self.run_fake([0])
        self.assertEqual(result['status'],'HOLD_SUPERVISOR_SAFETY_GATE')
        self.assertIn('SUPERVISOR_COMPETING_WORKER_ACTIVE',result['reason_code'])
        self.assertEqual(launched,[])

    def test_duplicate_supervisor_lock_rejected(self):
        with S.exclusive_supervisor_lock(self.state):
            with self.assertRaisesRegex(M.Blocked,'ANOTHER_SUPERVISOR_RUNNING'):
                with S.exclusive_supervisor_lock(self.state): pass

    def test_config_is_required_before_child_launch(self):
        self.config.unlink()
        with self.assertRaisesRegex(M.Blocked,'SUPERVISOR_APPROVED_PC_CONFIG_REQUIRED'):
            S.supervise(self.state,spawn=lambda: self.fail('spawn must not be called'))

    def test_config_rejects_unapproved_mode(self):
        self.config.write_text(json.dumps({'repo':str(self.repo),'mode':'insecure_auto_push'}))
        with self.assertRaisesRegex(M.Blocked,'SUPERVISOR_APPROVED_CONFIG_INCOMPLETE'):
            S.supervise(self.state,spawn=lambda: self.fail('spawn must not be called'))

    def test_stored_status_does_not_claim_deployment(self):
        result,_,_=self.run_fake([1,1,1])
        status=json.loads((self.state/'supervisor_status.json').read_text('utf-8'))
        self.assertEqual(result,status)
        self.assertFalse(status['native_turnkey_attached'])
        self.assertFalse(status['production_deployed'])

    def test_ctrl_c_terminates_active_child_without_restart(self):
        class InterruptedChild:
            def __init__(self): self.terminated = False
            def wait(self, timeout=None):
                if timeout is None: raise KeyboardInterrupt()
                return 0
            def poll(self): return None if not self.terminated else 0
            def terminate(self): self.terminated = True
        child=InterruptedChild()
        # A fake process has no owned OS PID; never call Windows taskkill on it.
        with patch.object(S, 'stop_active_child_tree', side_effect=lambda x: x.terminate()):
            result=S.supervise(self.state,spawn=lambda:child,sleep=lambda *_:self.fail('retry'))
        self.assertEqual(result['status'],'STOPPED_BY_OPERATOR')
        self.assertTrue(child.terminated)
        self.assertEqual(result['attempts'],1)

    def test_startup_is_optional_and_never_scheduler(self):
        cmd=(ROOT/'START_SUPERVISED_AUTOCODER.cmd').read_text('utf-8').lower()
        ps=(ROOT/'scripts'/'REGISTER_WMM_AUTOSTART.ps1').read_text('utf-8')
        self.assertIn('verify_package_integrity.py',cmd)
        self.assertIn('wmm_supervisor.py',cmd)
        self.assertIn('[switch]$Supervised',ps)
        self.assertIn('START_SUPERVISED_AUTOCODER.cmd',ps)
        self.assertNotIn('schtasks /create',cmd)

if __name__=='__main__': unittest.main()

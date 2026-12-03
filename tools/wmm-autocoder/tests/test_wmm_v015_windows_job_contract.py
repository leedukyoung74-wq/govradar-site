"""Job containment contract: mock tests never launch OS processes."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import wmm_windows_job as J
import wmm_supervisor as S
import wmm_local_autocoder as M


class FakeJob:
    def __init__(self, fail=False):
        self.assigned=[]
        self.closed=0
        self.fail=fail
    def assign(self,child):
        self.assigned.append(child)
        if self.fail: raise M.Blocked('MOCK_ASSIGN_FAILED')
    def close(self): self.closed+=1


class FakeProcess:
    pid=142424
    _handle=991112
    def __init__(self,code=0):
        self.code=code
        self.alive=True
        self.waits=[]
    def poll(self): return None if self.alive else self.code
    def wait(self,timeout=None):
        self.waits.append(timeout)
        self.alive=False
        return self.code


class WindowsJobContract(unittest.TestCase):
    def test_supervisor_real_spawn_must_use_job_wrapper(self):
        source=(ROOT/'tools'/'wmm_supervisor.py').read_text('utf-8')
        self.assertIn('from wmm_windows_job import spawn_guarded_windows_child',source)
        self.assertIn('return spawn_guarded_windows_child(',source)
        self.assertIn('WORKER_LAUNCH_INTENT',source)

    def test_normal_exit_closes_job_to_kill_descendants(self):
        p=FakeProcess(0); j=FakeJob()
        wrapped=J.JobBoundChild(p,j)
        self.assertTrue(wrapped._wmm_job_owned)
        self.assertEqual(wrapped.wait(),0)
        self.assertEqual(j.closed,1)

    def test_error_exit_still_closes_job(self):
        p=FakeProcess(1);j=FakeJob()
        self.assertEqual(J.JobBoundChild(p,j).wait(),1)
        self.assertEqual(j.closed,1)

    def test_on_interrupt_job_is_closed(self):
        p=FakeProcess(1);j=FakeJob()
        def abort(timeout=None): raise KeyboardInterrupt()
        p.wait=abort
        with self.assertRaises(KeyboardInterrupt):
            J.JobBoundChild(p,j).wait()
        self.assertEqual(j.closed,1)

    def test_shutdown_handles_already_dead_parent_if_job_owned(self):
        p=FakeProcess(0);p.alive=False;j=FakeJob()
        w=J.JobBoundChild(p,j)
        S.stop_active_child_tree(w,windows=False,run=lambda *_a,**_k:self.fail('no taskkill'))
        self.assertGreaterEqual(j.closed,1)

    def test_job_created_before_popen_and_assigned_before_return(self):
        order=[];p=FakeProcess(0)
        class FakeFactory(FakeJob):
            def __init__(self):
                order.append('job');super().__init__()
            def assign(self,proc):
                order.append('assign');super().assign(proc)
        def popen(*args,**kwargs):
            order.append('popen');return p
        with patch.object(J,'_is_windows',return_value=True):
            wrapped=J.spawn_guarded_windows_child(['synthetic'],cwd='X:',
                        popen=popen,job_factory=FakeFactory)
        self.assertEqual(order,['job','popen','assign'])
        self.assertEqual(wrapped.pid,p.pid)
        self.assertEqual(wrapped.wait(),0)

    def test_job_creation_failure_prevents_spawn(self):
        with patch.object(J,'_is_windows',return_value=True):
            with self.assertRaisesRegex(M.Blocked,'JOB_DENIED'):
                J.spawn_guarded_windows_child(['synthetic'],cwd='X:',
                    popen=lambda *_a,**_k:self.fail('must not spawn'),
                    job_factory=lambda:(_ for _ in ()).throw(M.Blocked('JOB_DENIED')))

    def test_assignment_failure_stops_owned_child_before_hold(self):
        child=FakeProcess();job=FakeJob(fail=True)
        with patch.object(J,'_is_windows',return_value=True),patch.object(S,'stop_active_child_tree',side_effect=lambda proc,**_:proc.wait()):
            with self.assertRaisesRegex(M.Blocked,'WINDOWS_JOB_ASSIGN_DENIED_CHILD_STOPPED'):
                J.spawn_guarded_windows_child(['synthetic'],cwd='X:',
                    popen=lambda *_a,**_k:child,job_factory=lambda:job)
        self.assertEqual(job.closed,1)
        self.assertFalse(child.alive)

    def test_assignment_and_termination_failure_is_hold(self):
        child=FakeProcess();job=FakeJob(fail=True)
        with patch.object(J,'_is_windows',return_value=True),patch.object(S,'stop_active_child_tree',side_effect=M.Blocked('FAILED_STOP')):
            with self.assertRaisesRegex(M.Blocked,'WINDOWS_JOB_ASSIGN_AND_TERMINATION_UNCERTAIN'):
                J.spawn_guarded_windows_child(['synthetic'],cwd='X:',
                    popen=lambda *_a,**_k:child,job_factory=lambda:job)
        self.assertEqual(job.closed,1)

    def test_non_windows_use_is_blocked(self):
        with patch.object(J,'_is_windows',return_value=False):
            with self.assertRaisesRegex(M.Blocked,'WINDOWS_JOB_REQUIRES_WINDOWS'):
                J.spawn_guarded_windows_child(['synthetic'],cwd='X:')


if __name__=='__main__':unittest.main()

"""v0.9: the heartbeat alone is not proof of an actual locked worker.

Run on Linux/macOS or Windows with standard library only; no actual model calls.
"""
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / 'tools' / 'wmm_local_autocoder.py'
spec = importlib.util.spec_from_file_location('wmm_v09_lock', SOURCE)
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


class LockLivenessTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.repo = self.base / 'repo'
        self.repo.mkdir()
        subprocess.run(['git','init','-q'],cwd=self.repo,check=True)
        self.state = self.base / 'state'
        self.db = M.db_connect(self.state)
        M.ensure_state_repo_binding(self.db, self.repo, self.state)
        self.addCleanup(self.db.close)
        self.argv = ['health','--repo',str(self.repo),'--state',str(self.state)]

    def test_missing_lock_is_not_running(self):
        M.write_health(self.db,self.state,'RUNNING')
        self.assertFalse(M.worker_lock_held(self.state))
        self.assertEqual(M.main(self.argv),2)

    def test_stale_heartbeat_with_free_lock_is_not_running(self):
        M.write_health(self.db,self.state,'RUNNING')
        with M.single_runner_lock(self.state):
            self.assertTrue(M.worker_lock_held(self.state))
        self.assertFalse(M.worker_lock_held(self.state))
        self.assertEqual(M.main(self.argv),2)

    def test_os_lock_proves_running_when_heartbeat_is_current(self):
        M.write_health(self.db,self.state,'RUNNING')
        with M.single_runner_lock(self.state):
            self.assertTrue(M.worker_lock_held(self.state))
            self.assertEqual(M.main(self.argv),0)

    def test_remotely_unhealthy_even_while_locked(self):
        M.write_health(self.db,self.state,'RUNNING',issue_source='a/b',remote_poll_status='HOLD')
        with M.single_runner_lock(self.state):
            self.assertEqual(M.main(self.argv),2)

    def test_different_engine_heartbeat_cannot_pass(self):
        doc=M.write_health(self.db,self.state,'RUNNING')
        doc['engine']='0.7.0'
        M.json_dump(self.state/'health.json',doc)
        with M.single_runner_lock(self.state):
            self.assertEqual(M.main(self.argv),2)

    def test_worker_lock_symlink_refused(self):
        M.write_health(self.db,self.state,'RUNNING')
        target=self.base/'arbitrary'
        target.write_text('x')
        try:
            (self.state/'worker.lock').symlink_to(target)
        except OSError:
            self.skipTest('Windows user cannot create symlinks')
        self.assertFalse(M.worker_lock_held(self.state))
        self.assertEqual(M.main(self.argv),2)

    def test_corrupt_lock_permission_fails_closed(self):
        M.write_health(self.db,self.state,'RUNNING')
        (self.state/'worker.lock').write_text('0')
        with patch.object(M.Path,'open',side_effect=OSError('denied')):
            with self.assertRaisesRegex(M.Blocked,'WORKER_LOCK_INSPECTION_FAILED'):
                M.worker_lock_held(self.state)

if __name__=='__main__':
    unittest.main()

"""v0.10: transient GitHub outage cannot consume approved pending work."""
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / 'tools' / 'wmm_local_autocoder.py'
spec = importlib.util.spec_from_file_location('wmm_v010_outage', SOURCE)
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


class RemoteOutageQueueTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.repo = base / 'repo'
        self.repo.mkdir()
        subprocess.run(['git', 'init', '-q'], cwd=self.repo, check=True)
        self.state = base / 'state'
        self.db = M.db_connect(self.state)
        M.ensure_state_repo_binding(self.db, self.repo, self.state)
        self.addCleanup(self.db.close)
        self.remote = 'leedukyoung74-wq/govradar-site'
        self.remote_job = {'id': 'GH-000487', 'instruction': 'Add one safe Python unittest smoke module',
                           'allowed_files': ['tests/test_wmm_autocoder_pilot_smoke.py'], 'test_mode': 'static'}
        self.local_job = {'id': 'WMM-LOCAL-0001', 'instruction': 'Improve the local example Python module',
                          'allowed_files': ['tests/test_local_example.py'], 'test_mode': 'static'}

    def job_state(self, task):
        return self.db.execute('SELECT state FROM orders WHERE id=?', (task,)).fetchone()[0]

    def test_remote_job_remains_pending_when_remote_is_offline(self):
        self.assertEqual(M.submit(self.db, self.remote_job), 'QUEUED')
        self.assertIsNone(M.claim(self.db, allow_github=False))
        self.assertEqual(self.job_state('GH-000487'), 'PENDING')
        self.assertEqual(self.db.execute('SELECT attempts FROM orders WHERE id=?',
                                        ('GH-000487',)).fetchone()[0], 0)

    def test_local_inbox_can_still_be_claimed(self):
        M.submit(self.db, self.remote_job)
        M.submit(self.db, self.local_job)
        row = M.claim(self.db, allow_github=False)
        self.assertEqual(row[0], 'WMM-LOCAL-0001')
        self.assertEqual(self.job_state('GH-000487'), 'PENDING')
        self.assertEqual(self.job_state('WMM-LOCAL-0001'), 'RUNNING')

    def test_healthy_source_resumes_pending_remote_task(self):
        M.submit(self.db, self.remote_job)
        self.assertIsNone(M.claim(self.db, allow_github=False))
        row = M.claim(self.db, allow_github=True)
        self.assertEqual(row[0], 'GH-000487')
        self.assertEqual(self.job_state('GH-000487'), 'RUNNING')

    def test_explicit_remote_claim_cannot_bypass_outage_gate(self):
        M.submit(self.db, self.remote_job)
        with self.assertRaisesRegex(M.Blocked, 'GITHUB_INTAKE_UNHEALTHY_CANNOT_CLAIM'):
            M.claim(self.db, task_id='GH-000487', allow_github=False)
        self.assertEqual(self.job_state('GH-000487'), 'PENDING')

    def test_watch_429_keeps_remote_order_pending_and_marks_ingest_hold(self):
        M.submit(self.db, self.remote_job)
        args = ['watch', '--repo', str(self.repo), '--state', str(self.state),
                '--github-repo', self.remote, '--interval', '10']
        with patch.object(M, 'ingest_github_issues', side_effect=M.Blocked('GITHUB_HTTP_STATUS_429')):
            with patch.object(M.time, 'sleep', side_effect=KeyboardInterrupt):
                self.assertEqual(M.main(args), 0)
        self.assertEqual(self.job_state('GH-000487'), 'PENDING')
        self.assertEqual(self.db.execute('SELECT attempts FROM orders WHERE id=?',
                                        ('GH-000487',)).fetchone()[0], 0)
        self.assertFalse((self.state / 'reports' / 'GH-000487.json').exists())
        data = __import__('json').loads((self.state / 'health.json').read_text())
        self.assertEqual(data['worker_state'], 'STOPPED')
        self.assertEqual(data['remote_poll_status'], 'HOLD')

    def test_watch_source_healthy_passes_allow_github_flag(self):
        M.submit(self.db, self.remote_job)
        args = ['watch', '--repo', str(self.repo), '--state', str(self.state),
                '--github-repo', self.remote, '--interval', '10']
        values = []
        def simulate_once(*args, **kwargs):
            values.append(kwargs['allow_github'])
            return {'status': 'NO_PENDING_WORK'}
        with patch.object(M, 'ingest_github_issues', return_value={'queued': 0, 'conflicts': 0}):
            with patch.object(M, 'once', side_effect=simulate_once):
                with patch.object(M.time, 'sleep', side_effect=KeyboardInterrupt):
                    self.assertEqual(M.main(args), 0)
        self.assertEqual(values, [True])

    def test_watch_without_github_source_never_claims_gh_task(self):
        M.submit(self.db, self.remote_job)
        args = ['watch', '--repo', str(self.repo), '--state', str(self.state), '--interval', '10']
        with patch.object(M.time, 'sleep', side_effect=KeyboardInterrupt):
            self.assertEqual(M.main(args), 0)
        self.assertEqual(self.job_state('GH-000487'), 'PENDING')


if __name__ == '__main__':
    unittest.main()

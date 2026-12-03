"""Cross-boot crash circuit-breaker tests; all Git repos / children synthetic.

Never runs Ollama, a Windows Task, a real user process, or a production API.
"""
from pathlib import Path
import json
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import wmm_supervisor as S
import wmm_local_autocoder as M


class CompletedChild:
    def __init__(self, code):
        self.code = code
    def wait(self):
        return self.code


class CrossBootRecoveryGate(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(prefix='wmm-supervisor-circuit-')
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.repo = self.root / 'repo'
        self.repo.mkdir()
        subprocess.run(['git', 'init', '-q'], cwd=self.repo, check=True)
        (self.repo / 'src').mkdir()
        (self.repo / 'src' / 'seed.py').write_text('x = 1\n', encoding='utf-8')
        subprocess.run(['git', 'add', '.'], cwd=self.repo, check=True)
        subprocess.run(['git', '-c', 'user.name=QA', '-c', 'user.email=qa@invalid.local',
                        'commit', '-qm', 'initial'], cwd=self.repo, check=True)
        subprocess.run(['git', 'remote', 'add', 'origin',
                        'https://github.com/leedukyoung74-wq/govradar-site.git'],
                       cwd=self.repo, check=True)
        self.state = self.root / 'state'
        self.state.mkdir()
        (self.state / 'pc-config.json').write_text(json.dumps({
            'repo': str(self.repo), 'mode': 'local_inbox_only',
        }), encoding='utf-8')
        db = M.db_connect(self.state)
        try:
            M.ensure_state_repo_binding(db, self.repo, self.state)
        finally:
            db.close()

    def prior(self, status):
        (self.state / 'supervisor_status.json').write_text(json.dumps({
            'schema': 'WMM_LOCAL_SUPERVISOR_V1', 'status': status,
            'attempts': 1, 'restart_count': 0,
        }), encoding='utf-8')

    def run_with(self, codes):
        seen = []
        iter_codes = iter(codes)
        def spawn():
            code = next(iter_codes)
            seen.append(code)
            return CompletedChild(code)
        result = S.supervise(self.state, spawn=spawn, sleep=lambda s: None)
        return result, seen

    def test_unrecognized_exit_3_is_held_without_relaunch(self):
        result, launched = self.run_with([3, 0])
        self.assertEqual(launched, [3])
        self.assertEqual(result['status'], 'HOLD_UNKNOWN_CHILD_EXIT_NO_RETRY')
        self.assertEqual(result['last_worker_exit_code'], 3)

    def test_arbitrary_windows_style_failure_is_held_without_relaunch(self):
        result, launched = self.run_with([3221225477, 0])
        self.assertEqual(launched, [3221225477])
        self.assertEqual(result['status'], 'HOLD_UNKNOWN_CHILD_EXIT_NO_RETRY')

    def test_abrupt_previous_active_worker_never_restarts_on_boot(self):
        self.prior('WORKER_CHILD_ACTIVE')
        result, seen = self.run_with([0])
        self.assertEqual(seen, [])
        self.assertEqual(result['status'], 'HOLD_PREVIOUS_SESSION_UNACKNOWLEDGED')
        self.assertIn('WORKER_CHILD_ACTIVE', result['reason_code'])
        again, seen2 = self.run_with([0])
        self.assertEqual(seen2, [])
        self.assertEqual(again['status'], 'HOLD_PREVIOUS_SESSION_UNACKNOWLEDGED')

    def test_pending_restart_from_previous_boot_is_blocked(self):
        self.prior('UNEXPECTED_EXIT_RESTART_PENDING')
        result, seen = self.run_with([0])
        self.assertEqual(seen, [])
        self.assertEqual(result['status'], 'HOLD_PREVIOUS_SESSION_UNACKNOWLEDGED')

    def test_exhausted_retry_budget_persists_across_new_supervisor(self):
        first, launched = self.run_with([1, 1, 1])
        self.assertEqual(first['status'], 'HOLD_RESTART_BUDGET_EXHAUSTED')
        self.assertEqual(len(launched), 3)
        second, again = self.run_with([0])
        self.assertEqual(again, [])
        self.assertEqual(second['status'], 'HOLD_PREVIOUS_SESSION_UNACKNOWLEDGED')

    def test_corrupt_or_symlink_prior_status_fails_closed(self):
        path = self.state / 'supervisor_status.json'
        path.write_text('{not valid json', encoding='utf-8')
        result, seen = self.run_with([0])
        self.assertEqual(seen, [])
        self.assertEqual(result['status'], 'HOLD_PREVIOUS_SESSION_UNACKNOWLEDGED')
        self.assertIn('SUPERVISOR_PRIOR_STATUS_CORRUPT', result['reason_code'])

    def test_normal_shutdown_allows_new_manual_launch(self):
        self.prior('STOPPED_CLEAN_NO_RESTART')
        result, seen = self.run_with([0])
        self.assertEqual(seen, [0])
        self.assertEqual(result['status'], 'STOPPED_CLEAN_NO_RESTART')

    def test_ack_is_explicit_and_does_not_start_any_worker(self):
        self.prior('WORKER_CHILD_ACTIVE')
        db = M.db_connect(self.state)
        try:
            M.submit(db, {'id':'WMM_CRASH_0001', 'instruction':'Make a tiny test-only code change',
                          'allowed_files':['src/seed.py'], 'test_mode':'static'})
            db.execute("UPDATE orders SET state='RUNNING' WHERE id='WMM_CRASH_0001'")
        finally:
            db.close()
        res = S.acknowledge_prior_session(self.state)
        self.assertEqual(res['quarantined_running_orders'], 1)
        self.assertEqual(res['replayed_orders'], 0)
        self.assertFalse(res['worker_started'])
        db = M.db_connect(self.state)
        try:
            state = db.execute("SELECT state FROM orders WHERE id='WMM_CRASH_0001'").fetchone()[0]
        finally:
            db.close()
        self.assertEqual(state, 'HOLD_INTERRUPTED')
        self.assertEqual(json.loads((self.state / 'supervisor_status.json').read_text())['status'],
                         'ACKNOWLEDGED_PRIOR_SESSION_HOLD')
        result, seen = self.run_with([0])
        self.assertEqual(seen, [0])
        self.assertEqual(result['status'], 'STOPPED_CLEAN_NO_RESTART')

    def test_ack_does_not_override_a_live_worker_lock(self):
        self.prior('WORKER_CHILD_ACTIVE')
        with M.single_runner_lock(self.state):
            with self.assertRaisesRegex(M.Blocked, 'SUPERVISOR_COMPETING_WORKER_ACTIVE'):
                S.acknowledge_prior_session(self.state)
        self.assertEqual(S.prior_supervisor_status(self.state)['status'],
                         'WORKER_CHILD_ACTIVE')

    def test_ack_rejects_unknown_configured_repo(self):
        self.prior('WORKER_CHILD_ACTIVE')
        subprocess.run(['git', 'remote', 'set-url', 'origin',
                        'https://github.com/unknown/new.git'], cwd=self.repo, check=True)
        with self.assertRaisesRegex(M.Blocked, 'LIVE_REPOSITORY_IDENTITY_CHANGED'):
            S.acknowledge_prior_session(self.state)
        self.assertEqual(S.prior_supervisor_status(self.state)['status'],
                         'WORKER_CHILD_ACTIVE')

    def test_ack_cli_without_explicit_word_cannot_change_state(self):
        self.prior('WORKER_CHILD_ACTIVE')
        ret = S.main(['--state', str(self.state), '--acknowledge-prior-session'])
        self.assertEqual(ret, 2)
        self.assertFalse((self.state / 'supervisor_ack.json').exists())
        self.assertEqual(S.prior_supervisor_status(self.state)['status'],
                         'WORKER_CHILD_ACTIVE')

    def test_ack_requires_a_prior_hold(self):
        self.prior('STOPPED_CLEAN_NO_RESTART')
        with self.assertRaisesRegex(M.Blocked, 'SUPERVISOR_NO_PRIOR_HOLD'):
            S.acknowledge_prior_session(self.state)

    def test_ack_is_idempotently_rejected_without_new_hold(self):
        self.prior('HOLD_UNKNOWN_CHILD_EXIT_NO_RETRY')
        S.acknowledge_prior_session(self.state)
        with self.assertRaisesRegex(M.Blocked, 'SUPERVISOR_NO_PRIOR_HOLD'):
            S.acknowledge_prior_session(self.state)


if __name__ == '__main__':
    unittest.main()

"""v0.5 cancellation, repeated requests, in-flight commit gate, crash recovery.

All tests are offline. Any Ollama callback is synthetic; no external I/O.
"""
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

SRC = Path(__file__).resolve().parents[1] / 'tools' / 'wmm_local_autocoder.py'
spec = importlib.util.spec_from_file_location('wmm_v05', SRC)
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


def git(repo, *cmd):
    return subprocess.run(['git', *cmd], cwd=repo, check=True,
                          capture_output=True, text=True).stdout.strip()


class CancellationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.repo = root / 'repo'
        self.repo.mkdir()
        git(self.repo, 'init', '-q')
        (self.repo / 'tools').mkdir()
        (self.repo / 'tools' / 'demo.py').write_text('VALUE=1\n', encoding='utf-8')
        git(self.repo, 'add', '.')
        git(self.repo, '-c', 'user.name=QA', '-c', 'user.email=qa@example.invalid',
            'commit', '-qm', 'initial')
        self.state = root / 'state'
        self.order = {'id': 'WMM-CANCEL-001',
                      'instruction': 'Set tools/demo.py VALUE to the integer forty two.',
                      'allowed_files': ['tools/demo.py'], 'test_mode': 'static'}
        self.db = M.db_connect(self.state)
        M.ensure_state_repo_binding(self.db, self.repo, self.state)

    def tearDown(self):
        self.db.close()
        git(self.repo, 'worktree', 'prune')
        self.tmp.cleanup()

    def fake_models(self, model, prompt, schema):
        if model == M.CODER:
            return {'summary': 'only value',
                    'edits': [{'path': 'tools/demo.py', 'content': 'VALUE=42\n'}]}
        return {'approved': True, 'reason': 'Small isolated change reviewed'}

    def test_pending_cancellation_prevents_claim_and_creates_marker(self):
        self.assertEqual(M.submit(self.db, self.order), 'QUEUED')
        result = M.request_cancel(self.db, self.state, self.order['id'])
        self.assertEqual(result['result'], 'CANCELLED_BEFORE_RUN')
        self.assertIsNone(M.claim(self.db))
        self.assertEqual(self.db.execute('SELECT state FROM orders').fetchone()[0],
                         'HOLD_CANCELLED')
        self.assertTrue(M.cancellation_requested(self.state, self.order['id']))

    def test_repeated_cancel_does_not_change_terminal_state(self):
        M.submit(self.db, self.order)
        M.request_cancel(self.db, self.state, self.order['id'])
        out = M.request_cancel(self.db, self.state, self.order['id'])
        self.assertEqual(out['result'], 'ALREADY_HELD')
        self.assertTrue(M.cancellation_requested(self.state, self.order['id']))

    def test_unknown_task_has_no_marker(self):
        with self.assertRaisesRegex(M.Blocked, 'CANCEL_UNKNOWN_WORK_ID'):
            M.request_cancel(self.db, self.state, 'GH-999999')
        self.assertFalse(M.cancellation_path(self.state, 'GH-999999').exists())

    def test_invalid_task_ids_are_rejected(self):
        for task_id in ('../escape', '.git', 'bad/dir', 'x', 'con.py'):
            with self.subTest(task_id=task_id), self.assertRaises(M.Blocked):
                M.cancellation_path(self.state, task_id)

    def test_corrupt_marker_fails_closed_before_model_call(self):
        marker = M.cancellation_path(self.state, self.order['id'])
        marker.parent.mkdir(parents=True)
        marker.write_text('{incorrect}', encoding='utf-8')
        with self.assertRaisesRegex(M.Blocked, 'CANCEL_MARKER_INVALID'):
            M.check_not_cancelled(self.state, self.order['id'])
        with self.assertRaisesRegex(M.Blocked, 'CANCEL_MARKER_INVALID'):
            M.execute(self.order, self.repo, self.state,
                      model_call=self.fake_models, require_models=False)

    def test_running_request_blocks_before_commit_no_success(self):
        M.submit(self.db, self.order)
        self.assertEqual(M.claim(self.db)[0], self.order['id'])
        calls = []
        def models(model, prompt, schema):
            calls.append(model)
            if model == M.REVIEWER:
                status = M.request_cancel(self.db, self.state, self.order['id'])
                self.assertEqual(status['result'], 'CANCEL_REQUESTED_RUNNING')
            return self.fake_models(model, prompt, schema)
        result = M.execute(self.order, self.repo, self.state, model_call=models,
                           require_models=False)
        self.assertEqual(result['status'], 'HOLD', result)
        self.assertEqual(result['block_reason'], 'USER_CANCELLED_JOB')
        self.assertNotIn('commit', result)
        self.assertEqual(calls, [M.CODER, M.REVIEWER])
        self.assertEqual((self.repo / 'tools' / 'demo.py').read_text(), 'VALUE=1\n')

    def test_once_detects_cancel_after_local_commit_before_db_finish(self):
        M.submit(self.db, self.order)
        original_execute = M.execute
        def completed(order, repo, state, precommit_gate=None):
            report = original_execute(order, repo, state,
                               model_call=self.fake_models, require_models=False,
                               precommit_gate=precommit_gate)
            self.assertEqual(report['status'], 'LOCAL_REVIEWED_STATIC_ONLY')
            self.assertEqual(M.request_cancel(self.db, self.state, order['id'])['result'],
                             'CANCEL_REQUESTED_RUNNING')
            return report
        with patch.object(M, 'execute', side_effect=completed):
            result = M.once(self.db, self.repo, self.state)
        self.assertEqual(result['status'], 'HOLD_CANCELLED')
        self.assertEqual(self.db.execute('SELECT state FROM orders').fetchone()[0],
                         'HOLD_CANCELLED')
        self.assertEqual(len(result.get('commit', '')), 40, 'Keep forensic commit evidence')
        report = json.loads((self.state / 'reports' / (self.order['id'] + '.json')).read_text())
        self.assertEqual(report['status'], 'HOLD_CANCELLED')
        self.assertEqual(report['commit'], result['commit'])

    def test_crashed_then_cancelled_cannot_recover_success(self):
        M.submit(self.db, self.order)
        M.claim(self.db)
        result = M.execute(self.order, self.repo, self.state,
                           model_call=self.fake_models, require_models=False)
        self.assertEqual(result['status'], 'LOCAL_REVIEWED_STATIC_ONLY')
        self.db.execute('UPDATE orders SET state="HOLD_INTERRUPTED"')
        self.assertEqual(M.request_cancel(self.db, self.state, self.order['id'])['result'],
                         'CANCELLED_BEFORE_RUN')
        recovered = M.recover_verified_completions(self.db, self.repo, self.state)
        self.assertEqual(recovered, {'recovered': 0, 'held': 0})
        self.assertEqual(self.db.execute('SELECT state FROM orders').fetchone()[0],
                         'HOLD_CANCELLED')

    def test_crash_cancel_marker_then_recovery_set_held(self):
        M.submit(self.db, self.order)
        M.claim(self.db)
        M.request_cancel(self.db, self.state, self.order['id'])
        M.mark_interrupted_holds(self.db)
        recovery = M.recover_verified_completions(self.db, self.repo, self.state)
        self.assertEqual(recovery, {'recovered': 0, 'held': 1})
        self.assertEqual(self.db.execute('SELECT state FROM orders').fetchone()[0],
                         'HOLD_CANCELLED')

    def test_completed_task_cannot_be_undone_by_cancel(self):
        M.submit(self.db, self.order)
        # Simulate completed database state. No real model/network call needed.
        self.db.execute('UPDATE orders SET state="LOCAL_REVIEWED_TESTED"')
        decision = M.request_cancel(self.db, self.state, self.order['id'])
        self.assertEqual(decision['result'], 'ALREADY_COMMITTED_MANUAL_REVIEW_REQUIRED')
        self.assertFalse(M.cancellation_path(self.state, self.order['id']).exists())

    def test_targeted_claim_never_takes_a_different_pending_job(self):
        older = {**self.order, 'id': 'WMM-OTHER-000'}
        M.submit(self.db, older)
        M.submit(self.db, self.order)
        selected = M.claim(self.db, task_id=self.order['id'])
        self.assertEqual(selected[0], self.order['id'])
        self.assertEqual(self.db.execute('SELECT state FROM orders WHERE id=?',
                                         (older['id'],)).fetchone()[0], 'PENDING')

    def test_targeted_claim_absent_id_does_not_fallback_to_first_job(self):
        M.submit(self.db, self.order)
        self.assertIsNone(M.claim(self.db, task_id='GH-999999'))
        self.assertEqual(self.db.execute('SELECT state FROM orders').fetchone()[0],
                         'PENDING')

    def test_targeted_claim_rejects_path_traversal_id(self):
        with self.assertRaisesRegex(M.Blocked, 'INVALID_TARGET_TASK_ID'):
            M.claim(self.db, task_id='../../x')

    def test_cli_cancel_waiting_order_and_readback(self):
        M.submit(self.db, self.order)
        proc = subprocess.run([
            'python', str(SRC), 'cancel', '--repo', str(self.repo),
            '--state', str(self.state), '--task-id', self.order['id']
        ], text=True, capture_output=True, timeout=15)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)['result'], 'CANCELLED_BEFORE_RUN')
        self.assertEqual(self.db.execute('SELECT state FROM orders').fetchone()[0],
                         'HOLD_CANCELLED')


if __name__ == '__main__':
    unittest.main()

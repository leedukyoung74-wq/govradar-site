"""v0.14: ensure long-lived workers cannot silently switch repository origins.

Temporary real Git repos; synthetic models only. Never uses remote network or deploys.
"""
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('wmm_v014_live_binding', ROOT/'tools'/'wmm_local_autocoder.py')
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


def git(repo, *args):
    return subprocess.run(['git', *args], cwd=repo, check=True, capture_output=True,
                          text=True).stdout.strip()


class LiveRepoBinding(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.repo = self.root/'repo'
        self.repo.mkdir()
        git(self.repo, 'init', '-q')
        (self.repo/'tools').mkdir()
        (self.repo/'tools'/'demo.py').write_text('NUMBER = 1\n', encoding='utf-8')
        git(self.repo, 'add', '.')
        git(self.repo, '-c', 'user.name=QA', '-c', 'user.email=qa@local.invalid',
            'commit', '-qm', 'original')
        git(self.repo, 'remote', 'add', 'origin',
            'https://github.com/leedukyoung74-wq/govradar-site.git')
        self.initial_sha = git(self.repo, 'rev-parse', 'HEAD')
        self.state = self.root/'state'
        self.db = M.db_connect(self.state)
        self.addCleanup(self.db.close)
        self.assertEqual(M.ensure_state_repo_binding(self.db, self.repo, self.state),
                         'REPOSITORY_BOUND_NEW')
        self.order = {'id':'WMM-LIVE-BIND-001',
                      'instruction':'Update exactly the NUMBER variable.',
                      'allowed_files':['tools/demo.py'],'test_mode':'static'}

    def switch_origin(self):
        git(self.repo,'remote','set-url','origin','https://github.com/attacker/other.git')

    def test_current_identity_passes_without_changing_db(self):
        before = self.db.execute('SELECT * FROM repo_binding').fetchone()
        self.assertIsNone(M.assert_current_repo_binding(self.db, self.repo))
        self.assertEqual(before, self.db.execute('SELECT * FROM repo_binding').fetchone())

    def test_origin_swap_is_rejected(self):
        self.switch_origin()
        with self.assertRaisesRegex(M.Blocked, 'LIVE_REPOSITORY_IDENTITY_CHANGED'):
            M.assert_current_repo_binding(self.db, self.repo)

    def test_missing_binding_never_accepted(self):
        self.db.execute('DELETE FROM repo_binding')
        with self.assertRaisesRegex(M.Blocked, 'LIVE_REPOSITORY_BINDING_MISSING'):
            M.assert_current_repo_binding(self.db, self.repo)

    def test_runtime_switch_before_claim_keeps_order_pending(self):
        M.submit(self.db, self.order)
        self.switch_origin()
        with self.assertRaisesRegex(M.Blocked, 'LIVE_REPOSITORY_IDENTITY_CHANGED'):
            M.once(self.db, self.repo, self.state,
                   repo_gate=lambda: M.assert_current_repo_binding(self.db, self.repo))
        self.assertEqual(self.db.execute('SELECT state,attempts FROM orders').fetchone(),
                         ('PENDING', 0))
        self.assertFalse((self.state/'workspaces').exists())

    def test_origin_switch_mid_ai_review_blocks_commit_without_replay(self):
        M.submit(self.db, self.order)
        invocations=[]
        def model(model_name, prompt, schema):
            invocations.append(model_name)
            if model_name == M.CODER:
                return {'summary':'Update variable', 'edits':[
                    {'path':'tools/demo.py', 'content':'NUMBER = 42\n'}]}
            self.switch_origin()
            return {'approved':True, 'reason':'Synthetic reviewer approval'}
        real_execute = M.execute
        def synthetic_execute(order, repo, state, precommit_gate=None):
            return real_execute(order, repo, state, model_call=model,
                                require_models=False, precommit_gate=precommit_gate)
        with patch.object(M, 'execute', side_effect=synthetic_execute):
            receipt = M.once(self.db, self.repo, self.state,
                             repo_gate=lambda: M.assert_current_repo_binding(self.db, self.repo))
        self.assertEqual(receipt['status'], 'HOLD')
        self.assertIn('LIVE_REPOSITORY_IDENTITY_CHANGED', receipt['block_reason'])
        self.assertNotIn('commit', receipt)
        self.assertEqual(git(self.repo,'rev-parse','HEAD'),self.initial_sha)
        self.assertEqual(invocations, [M.CODER, M.REVIEWER])
        self.assertEqual(self.db.execute('SELECT state,attempts FROM orders').fetchone(),
                         ('HOLD', 1))

    def test_watch_runtime_drift_quarantines_before_claim(self):
        M.submit(self.db, self.order)
        args=['watch', '--repo',str(self.repo),'--state',str(self.state),
              '--interval','10']
        def switchover(db, state):
            self.switch_origin()
            return {'queued': 0, 'held': 0}
        with patch.object(M, 'ingest_local_inbox', side_effect=switchover):
            with self.assertRaisesRegex(M.Blocked, 'LIVE_REPOSITORY_IDENTITY_CHANGED'):
                M.main(args)
        self.assertEqual(self.db.execute('SELECT state,attempts FROM orders').fetchone(),
                         ('PENDING', 0))
        health=json.loads((self.state/'health.json').read_text('utf-8'))
        self.assertEqual(health['worker_state'],'FAILED')
        self.assertFalse((self.state/'reports'/'WMM-LIVE-BIND-001.json').exists())


if __name__ == '__main__':
    unittest.main()

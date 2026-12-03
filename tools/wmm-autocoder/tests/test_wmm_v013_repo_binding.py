"""v0.13 repo/queue binding: real temporary Git repositories, no Ollama/network.

A central WMM state database must never run instructions in a different repo
just because its path is passed to --repo on Windows.
"""
import importlib.util
from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import unittest
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / 'tools' / 'wmm_local_autocoder.py'
spec = importlib.util.spec_from_file_location('wmm_v013_binding', SOURCE)
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


def git(repo, *args):
    return subprocess.run(['git', *args], cwd=repo, capture_output=True,
                          text=True, check=True).stdout.strip()


class RepositoryBindingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.repo_a = root / 'repo_a'
        self.repo_b = root / 'repo_b'
        for repo in (self.repo_a, self.repo_b):
            repo.mkdir()
            git(repo, 'init', '-q')
            (repo / 'tools').mkdir()
            (repo / 'tools' / 'source.py').write_text('ONE=1\n', encoding='utf-8')
            git(repo, 'add', '.')
            git(repo, '-c', 'user.name=QA', '-c', 'user.email=qa@local.invalid',
                'commit', '-qm', 'init')
        git(self.repo_a, 'remote', 'add', 'origin', 'https://github.com/first/example.git')
        git(self.repo_b, 'remote', 'add', 'origin', 'https://github.com/second/example.git')
        self.state = root / 'state'
        self.order = {'id': 'WMM-REPO-BIND-001',
                      'instruction': 'Only modify tools/source.py in the approved local repository.',
                      'allowed_files': ['tools/source.py'], 'test_mode': 'static'}

    @contextmanager
    def new_db(self):
        # sqlite3.Connection.__exit__ commits/rolls back but does NOT close.
        # Keep Windows database files unlocked before TemporaryDirectory cleanup.
        db = M.db_connect(self.state)
        try:
            yield db
        finally:
            db.close()

    def test_fresh_binding_persists_and_reopens_for_same_repo(self):
        with self.new_db() as db:
            self.assertEqual(M.ensure_state_repo_binding(db, self.repo_a, self.state),
                             'REPOSITORY_BOUND_NEW')
        with self.new_db() as db:
            self.assertEqual(M.ensure_state_repo_binding(db, self.repo_a, self.state),
                             'REPOSITORY_BINDING_MATCH')
            row = db.execute('SELECT repo_root,git_common,origin_sha256 FROM repo_binding').fetchone()
        self.assertEqual(row, M.repository_identity(self.repo_a))

    def test_different_repo_blocked_before_queue_claim(self):
        with self.new_db() as db:
            M.ensure_state_repo_binding(db, self.repo_a, self.state)
            M.submit(db, self.order)
        with self.assertRaisesRegex(M.Blocked, 'STATE_BOUND_TO_DIFFERENT_REPOSITORY'):
            M.main(['once', '--repo', str(self.repo_b), '--state', str(self.state)])
        with self.new_db() as db:
            row = db.execute('SELECT state,attempts FROM orders WHERE id=?',
                             (self.order['id'],)).fetchone()
            self.assertEqual(row, ('PENDING', 0))
        self.assertFalse((self.state / 'workspaces').exists())

    def test_remote_changed_on_same_path_is_blocked(self):
        with self.new_db() as db:
            M.ensure_state_repo_binding(db, self.repo_a, self.state)
            git(self.repo_a, 'remote', 'set-url', 'origin',
                'https://github.com/third/example.git')
            with self.assertRaisesRegex(M.Blocked, 'STATE_BOUND_TO_DIFFERENT_REPOSITORY'):
                M.ensure_state_repo_binding(db, self.repo_a, self.state)

    def test_unbound_legacy_jobs_fail_closed_without_mutation(self):
        with self.new_db() as db:
            M.submit(db, self.order)
            with self.assertRaisesRegex(M.Blocked, 'LEGACY_STATE_REQUIRES_EXPLICIT_ADOPTION'):
                M.ensure_state_repo_binding(db, self.repo_a, self.state)
            self.assertEqual(db.execute('SELECT state FROM orders').fetchone()[0], 'PENDING')
            self.assertEqual(db.execute('SELECT count(*) FROM repo_binding').fetchone()[0], 0)

    def test_legacy_adoption_quarantines_pending_running_and_interrupted(self):
        with self.new_db() as db:
            for i, status in enumerate(('PENDING', 'RUNNING', 'HOLD_INTERRUPTED', 'LOCAL_REVIEWED_STATIC_ONLY')):
                M.submit(db, {**self.order, 'id': f'WMM-LEGACY-00{i}'})
                db.execute('UPDATE orders SET state=? WHERE id=?', (status, f'WMM-LEGACY-00{i}'))
            self.state.joinpath('pc-config.json').write_text(
                json.dumps({'repo': str(self.repo_a)}), encoding='utf-8-sig')
            out = M.ensure_state_repo_binding(db, self.repo_a, self.state, adopt_legacy=True)
            self.assertEqual(out, 'LEGACY_BOUND_JOBS_QUARANTINED')
            rows = db.execute('SELECT state FROM orders ORDER BY id').fetchall()
            self.assertEqual([x[0] for x in rows],
                             ['HOLD_LEGACY_REVIEW'] * 3 + ['LOCAL_REVIEWED_STATIC_ONLY'])

    def test_legacy_adoption_requires_original_config_matching_repo(self):
        with self.new_db() as db:
            M.submit(db, self.order)
            self.state.joinpath('pc-config.json').write_text(
                json.dumps({'repo': str(self.repo_b)}), encoding='utf-8')
            with self.assertRaisesRegex(M.Blocked, 'LEGACY_ADOPTION_CONFIG_REPO_MISMATCH'):
                M.ensure_state_repo_binding(db, self.repo_a, self.state, adopt_legacy=True)
            self.assertEqual(db.execute('SELECT state FROM orders').fetchone()[0], 'PENDING')

    def test_explicit_adoption_command_requires_confirmation(self):
        with self.assertRaisesRegex(M.Blocked, 'LEGACY_ADOPTION_REQUIRES_OPERATOR_CONFIRMATION'):
            M.main(['adopt-legacy-state', '--repo', str(self.repo_a), '--state', str(self.state)])
        with self.new_db() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM repo_binding').fetchone()[0], 0)

    def test_worker_lock_blocks_initial_binding(self):
        with self.new_db() as db, M.single_runner_lock(self.state):
            with self.assertRaisesRegex(M.Blocked, 'STATE_BINDING_WORKER_ACTIVE'):
                M.ensure_state_repo_binding(db, self.repo_a, self.state)

    def test_binding_cli_second_repo_blocked_before_status(self):
        self.assertEqual(M.main(['verify-state-repo', '--repo', str(self.repo_a),
                                 '--state', str(self.state)]), 0)
        with self.assertRaisesRegex(M.Blocked, 'STATE_BOUND_TO_DIFFERENT_REPOSITORY'):
            M.main(['status', '--repo', str(self.repo_b), '--state', str(self.state)])

    def test_windows_startup_contract_checks_binding_before_overwriting_config(self):
        ps = (SOURCE.parents[1] / 'scripts' / 'START_WMM_AUTOCODER.ps1').read_text()
        self.assertLess(ps.index('verify-state-repo'), ps.index('Set-Content -Path $Config'))
        self.assertLess(ps.index('verify-state-repo'), ps.index('if ($InstallFreeModels)'))
        self.assertIn('STATE_REPOSITORY_BINDING_HOLD', ps)

    def test_existing_binding_on_running_worker_is_readable_without_mutation(self):
        with self.new_db() as db:
            M.ensure_state_repo_binding(db, self.repo_a, self.state)
            with M.single_runner_lock(self.state):
                self.assertEqual(M.ensure_state_repo_binding(db, self.repo_a, self.state),
                                 'REPOSITORY_BINDING_MATCH')


if __name__ == '__main__':
    unittest.main()

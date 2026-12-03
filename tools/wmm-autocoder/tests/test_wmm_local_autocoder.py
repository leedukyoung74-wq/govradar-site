"""Offline end-to-end tests: local Git worktree, coder/reviewer, status, safety."""
import importlib.util
import json
import io
from unittest.mock import patch
import pathlib
import shutil
import subprocess
import tempfile
import unittest

FILE = pathlib.Path(__file__).resolve().parents[1] / 'tools' / 'wmm_local_autocoder.py'
spec = importlib.util.spec_from_file_location('wmm_local_autocoder', FILE)
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


def git(repo, *parts):
    return subprocess.run(['git', *parts], cwd=repo, check=True,
                          capture_output=True, text=True).stdout.strip()


class WorkOrderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = pathlib.Path(self.tmp.name)
        self.repo = root / 'repo'
        self.repo.mkdir()
        git(self.repo, 'init', '-q')
        (self.repo / 'tools').mkdir()
        (self.repo / 'tests').mkdir()
        (self.repo / 'tools' / 'demo.py').write_text('ANSWER = 1\n', encoding='utf-8')
        (self.repo / 'tests' / 'test_demo.py').write_text('import unittest\n\nclass T(unittest.TestCase):\n    def test_yes(self):\n        self.assertTrue(True)\n', encoding='utf-8')
        git(self.repo, 'add', '.')
        git(self.repo, '-c', 'user.name=Unit Test', '-c', 'user.email=unit@test.local', 'commit', '-qm', 'seed')
        self.state = root / 'state'
        self.order = {'id': 'WMM-DEMO-001', 'instruction': 'Change ANSWER from 1 to 42.',
                      'allowed_files': ['tools/demo.py'], 'test_mode': 'static'}

    def tearDown(self):
        # Git worktree references must be removed before temp tree cleanup on Windows.
        git(self.repo, 'worktree', 'prune')
        self.tmp.cleanup()

    def fake_approved(self, model, prompt, schema):
        if model == M.CODER:
            self.assertIn('tools/demo.py', prompt)
            return {'summary': 'Change answer', 'edits': [{'path': 'tools/demo.py', 'content': 'ANSWER = 42\n'}]}
        if model == M.REVIEWER:
            self.assertIn('ANSWER = 42', prompt)
            return {'approved': True, 'reason': 'Single variable change, scoped and reversible.'}
        raise AssertionError(model)

    def test_git_real_edit_independent_review_local_commit(self):
        r = M.execute(self.order, self.repo, self.state, model_call=self.fake_approved, require_models=False)
        self.assertEqual(r['status'], 'LOCAL_REVIEWED_STATIC_ONLY')
        self.assertEqual(r['changed_files'], ['tools/demo.py'])
        self.assertEqual(len(r['commit']), 40)
        self.assertTrue(r['production_published'] is False and r['remote_pushed'] is False)
        self.assertEqual((self.repo / 'tools' / 'demo.py').read_text(), 'ANSWER = 1\n')
        self.assertEqual((pathlib.Path(r['worktree']) / 'tools' / 'demo.py').read_text(), 'ANSWER = 42\n')
        self.assertEqual(json.loads((self.state / 'reports' / 'WMM-DEMO-001.json').read_text())['commit'], r['commit'])

    def test_full_unittest_mode_actual_tests(self):
        order = dict(self.order, id='WMM-DEMO-002', test_mode='unittest')
        r = M.execute(order, self.repo, self.state, model_call=self.fake_approved, require_models=False)
        self.assertEqual(r['status'], 'LOCAL_REVIEWED_TESTED', r)
        self.assertIn('Ran 1 test', r['tests_tail'])

    def test_review_rejection_holds_without_commit(self):
        def denied(model, prompt, schema):
            if model == M.CODER:
                return self.fake_approved(model, prompt, schema)
            return {'approved': False, 'reason': 'Needs more validation'}
        order = dict(self.order, id='WMM-DEMO-003')
        r = M.execute(order, self.repo, self.state, model_call=denied, require_models=False)
        self.assertEqual(r['status'], 'HOLD')
        self.assertEqual(r['block_reason'], 'INDEPENDENT_REVIEW_REJECTED')
        self.assertNotIn('commit', r)

    def test_model_path_escape_is_rejected(self):
        def malicious(model, prompt, schema):
            return {'summary': 'escape', 'edits': [{'path': '../.env', 'content': 'LEAK=1'}]}
        order = dict(self.order, id='WMM-DEMO-004')
        r = M.execute(order, self.repo, self.state, model_call=malicious, require_models=False)
        self.assertEqual(r['status'], 'HOLD')
        self.assertEqual(r['block_reason'], 'UNAPPROVED_EDIT_PATH')

    def test_python_syntax_error_holds(self):
        def broken(model, prompt, schema):
            return {'summary': 'bad', 'edits': [{'path': 'tools/demo.py', 'content': 'def broken(:\n'}]}
        order = dict(self.order, id='WMM-DEMO-005')
        r = M.execute(order, self.repo, self.state, model_call=broken, require_models=False)
        self.assertEqual(r['status'], 'HOLD')
        self.assertIn('PYTHON_SYNTAX_ERROR', r['block_reason'])

    def test_submit_rejects_duplicate_revision(self):
        db = M.db_connect(self.state)
        try:
            self.assertEqual(M.submit(db, self.order), 'QUEUED')
            self.assertEqual(M.submit(db, self.order), 'DUPLICATE')
            newer = dict(self.order, instruction='Change ANSWER to 21; new verified task.')
            self.assertEqual(M.submit(db, newer), 'HOLD_CONFLICTING_REVISION')
            self.assertEqual(db.execute("SELECT state FROM orders WHERE id=?", ('WMM-DEMO-001',)).fetchone()[0],
                             'HOLD_CONFLICTING_REVISION')
            self.assertIsNone(M.claim(db))
        finally:
            db.close()

    def test_block_untrusted_path_and_command(self):
        for name in ('../a.py', '/tmp/x.py', 'src/../../secrets.py', '.github/workflows/deploy.yml', 'tools/evil.exe'):
            with self.subTest(name=name), self.assertRaises(M.Blocked):
                M.relative_path(name)
        with self.assertRaises(M.Blocked):
            M.validate_order({**self.order, 'commands': ['powershell', 'whoami']})

    def test_ollama_json_http_contract_is_local_and_structured(self):
        response = {'model':M.REVIEWER,'done': True, 'response': json.dumps({'approved': True, 'reason': 'reviewed'})}
        stream = io.BytesIO(json.dumps(response).encode('utf-8'))
        def open_request(req, timeout, limit):
            self.assertEqual(req.full_url, 'http://127.0.0.1:11434/api/generate')
            body = json.loads(req.data.decode('utf-8'))
            self.assertEqual(body['model'], M.REVIEWER)
            self.assertEqual(body['format'], M.REVIEW_SCHEMA)
            self.assertIs(body['stream'], False)
            self.assertNotIn('api_key', body)
            return stream.read()
        identity={M.CODER:'a'*64,M.REVIEWER:'b'*64}
        with patch.object(M, 'screen_model_metadata',return_value=identity),patch.object(M,'evaluation_model_digests',return_value=identity),patch.object(M, '_read_local_ollama', side_effect=open_request):
            output = M.ollama_json(M.REVIEWER, 'Review this diff', M.REVIEW_SCHEMA)
        self.assertEqual(output['approved'], True)

    def test_local_folder_inbox_ingestion_and_atomic_accept(self):
        inbox = self.state / 'inbox'
        inbox.mkdir(parents=True)
        (inbox / 'valid.json').write_text(json.dumps(self.order), encoding='utf-8')
        (inbox / 'bad.json').write_text(json.dumps({'id': '../invalid'}), encoding='utf-8')
        db = M.db_connect(self.state)
        try:
            counts = M.ingest_local_inbox(db, self.state)
            self.assertEqual(counts, {'queued': 1, 'held': 1})
            self.assertEqual(M.claim(db)[0], 'WMM-DEMO-001')
            self.assertTrue((self.state / 'accepted' / 'valid.json').is_file())
            self.assertTrue((self.state / 'rejected' / 'bad.error.txt').is_file())
        finally:
            db.close()

    def test_github_author_verified_issue_intake_readonly(self):
        git(self.repo, 'remote', 'add', 'origin', 'https://github.com/leedukyoung74-wq/govradar-site.git')
        data = {'schema': 'WMM_LOCAL_WORKORDER_V1', 'approved': True, 'order': self.order}
        good = {'number': 533, 'state': 'open', 'html_url': 'https://github.com/leedukyoung74-wq/govradar-site/issues/533', 'title': '[WMM-AUTOCODE] Fix Python utility',
                'user': {'login': 'leedukyoung74-wq'}, 'body': json.dumps(data)}
        outsider = {'number': 534, 'state': 'open', 'html_url': 'https://github.com/leedukyoung74-wq/govradar-site/issues/534', 'title': '[WMM-AUTOCODE] Malicious',
                   'user': {'login': 'random-user'}, 'body': json.dumps(data)}
        fake = io.BytesIO(json.dumps([good, outsider]).encode('utf-8'))
        db = M.db_connect(self.state)
        try:
            with patch.object(M, 'fetch_github_json', return_value=json.loads(fake.getvalue())):
                summary = M.ingest_github_issues(db, self.repo, 'leedukyoung74-wq/govradar-site')
            self.assertEqual(summary, {'queued': 1, 'conflicts': 0})
            claimed = M.claim(db)
            self.assertEqual(claimed[0], 'GH-000533')
            self.assertIsNone(M.claim(db))
        finally:
            db.close()

    def test_only_one_worker_may_hold_lock(self):
        with M.single_runner_lock(self.state):
            with self.assertRaisesRegex(M.Blocked, 'ANOTHER_WORKER_RUNNING'):
                with M.single_runner_lock(self.state):
                    pass

    def test_interrupted_work_does_not_fake_success_or_retry(self):
        db = M.db_connect(self.state)
        try:
            self.assertEqual(M.submit(db, self.order), 'QUEUED')
            self.assertIsNotNone(M.claim(db))
            self.assertEqual(M.mark_interrupted_holds(db), 1)
            self.assertIsNone(M.claim(db))
            self.assertEqual(db.execute('SELECT state FROM orders').fetchone()[0], 'HOLD_INTERRUPTED')
        finally:
            db.close()

    def test_empty_edits_must_hold(self):
        order = dict(self.order, id='WMM-DEMO-006')
        r = M.execute(order, self.repo, self.state, model_call=lambda *a: {'edits': [], 'summary': ''}, require_models=False)
        self.assertEqual(r['status'], 'HOLD')
        self.assertEqual(r['block_reason'], 'NO_VALID_CODE_EDITS')


if __name__ == '__main__':
    unittest.main()

"""One-ID-only GitHub first pilot: never touch unrelated queue items.

Purely offline tests with synthetic GitHub and model responses. Real local git.
"""
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / 'tools' / 'wmm_local_autocoder.py'
spec = importlib.util.spec_from_file_location('wmm_v06_targeted', SOURCE)
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)
REMOTE = 'leedukyoung74-wq/govradar-site'


def git(repo, *args):
    return subprocess.run(['git', *args], cwd=repo, check=True, capture_output=True, text=True).stdout.strip()


class TargetedGitHubTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.repo = root / 'repo'
        self.repo.mkdir()
        git(self.repo, 'init', '-q')
        (self.repo / 'tools').mkdir()
        (self.repo / 'tools' / 'smoke.py').write_text('ANSWER = 1\n', encoding='utf-8')
        git(self.repo, 'add', '.')
        git(self.repo, '-c', 'user.name=QA', '-c', 'user.email=qa@example.invalid',
            'commit', '-qm', 'seed')
        git(self.repo, 'remote', 'add', 'origin', f'https://github.com/{REMOTE}.git')
        self.state = root / 'state'
        self.db = M.db_connect(self.state)
        M.ensure_state_repo_binding(self.db, self.repo, self.state)
        self.work = {'id': 'WMM-PILOT-20261203-001',
                     'instruction': 'Change ANSWER to the numeric value 42 in a single safe file.',
                     'allowed_files': ['tools/smoke.py'], 'test_mode': 'static'}
        self.doc = {'number': 487, 'state': 'open',
                    'html_url': f'https://github.com/{REMOTE}/issues/487',
                    'title': '[WMM-AUTOCODE] test',
                    'user': {'login': 'leedukyoung74-wq'},
                    'body': json.dumps({'schema':'WMM_LOCAL_WORKORDER_V1',
                                        'approved': True, 'order': self.work})}

    def tearDown(self):
        self.db.close()
        git(self.repo, 'worktree', 'prune')
        self.tmp.cleanup()

    def test_exact_issue_get_only_and_no_other_orders(self):
        other = {'id':'WMM-OTHER-001', 'instruction':'Leave unrelated task completely unchanged.',
                 'allowed_files':['tools/other.py'], 'test_mode':'static'}
        self.assertEqual(M.submit(self.db, other), 'QUEUED')
        with patch.object(M, 'fetch_github_json', return_value=self.doc) as fetch:
            result = M.ingest_targeted_github_issue(self.db, self.repo, REMOTE, 'GH-000487')
        self.assertEqual(result, 'QUEUED')
        fetch.assert_called_once_with(f'https://api.github.com/repos/{REMOTE}/issues/487')
        self.assertEqual(self.db.execute('SELECT count(*) FROM orders').fetchone()[0], 2)
        self.assertEqual(self.db.execute('SELECT state FROM orders WHERE id=?',('WMM-OTHER-001',)).fetchone()[0], 'PENDING')
        self.assertEqual(self.db.execute('SELECT count(*) FROM sync_state').fetchone()[0], 0)

    def test_targeted_pilot_with_synthetic_code_commit(self):
        # Same code path as PC once --task-id, but model calls are test doubles.
        with patch.object(M, 'fetch_github_json', return_value=self.doc) as fetch:
            self.assertEqual(M.ingest_targeted_github_issue(self.db, self.repo, REMOTE, 'GH-000487'), 'QUEUED')
            def models(model, prompt, schema):
                if model == M.CODER:
                    return {'summary': 'safe edit', 'edits': [{'path':'tools/smoke.py','content':'ANSWER = 42\n'}]}
                return {'approved':True,'reason':'Only approved code file changed'}
            actual_execute = M.execute
            def synthetic_execute(order, repo, state, precommit_gate=None):
                return actual_execute(order, repo, state, model_call=models, require_models=False,
                                      precommit_gate=precommit_gate)
            with patch.object(M, 'execute', side_effect=synthetic_execute):
                report = M.once(self.db, self.repo, self.state,
                                github_repo=REMOTE, task_id='GH-000487')
        self.assertEqual(report['status'], 'LOCAL_REVIEWED_STATIC_ONLY', report)
        self.assertEqual(len(report['commit']), 40)
        self.assertEqual(M.audit_local_commit(self.repo, self.state, 'GH-000487')['result'], 'LOCAL_COMMIT_VERIFIED')
        self.assertEqual((self.repo / 'tools' / 'smoke.py').read_text(), 'ANSWER = 1\n')
        self.assertEqual(fetch.call_count, 3)  # intake, before coding, pre-commit

    def test_closed_issue_rejected_without_creating_order(self):
        doc = {**self.doc, 'state': 'closed'}
        with patch.object(M, 'fetch_github_json', return_value=doc):
            with self.assertRaisesRegex(M.Blocked, 'NO_LONGER_AUTHORIZED'):
                M.ingest_targeted_github_issue(self.db, self.repo, REMOTE, 'GH-000487')
        self.assertEqual(self.db.execute('SELECT count(*) FROM orders').fetchone()[0], 0)

    def test_unapproved_issue_rejected(self):
        body = json.loads(self.doc['body']);body['approved'] = False
        doc = {**self.doc, 'body': json.dumps(body)}
        with patch.object(M, 'fetch_github_json', return_value=doc):
            with self.assertRaisesRegex(M.Blocked, 'APPROVAL_REVOKED'):
                M.ingest_targeted_github_issue(self.db, self.repo, REMOTE, 'GH-000487')
        self.assertEqual(self.db.execute('SELECT count(*) FROM orders').fetchone()[0], 0)

    def test_wrong_number_and_pr_both_rejected(self):
        for invalid in ({**self.doc,'number':488}, {**self.doc,'pull_request':{'url':'other'}}):
            with self.subTest(invalid=invalid), patch.object(M,'fetch_github_json',return_value=invalid):
                with self.assertRaisesRegex(M.Blocked,'NO_LONGER_AUTHORIZED'):
                    M.ingest_targeted_github_issue(self.db,self.repo,REMOTE,'GH-000487')

    def test_noncanonical_work_id_rejected_without_network(self):
        with patch.object(M,'fetch_github_json') as fetch:
            with self.assertRaisesRegex(M.Blocked,'NONCANONICAL'):
                M.ingest_targeted_github_issue(self.db,self.repo,REMOTE,'GH-0000487')
            fetch.assert_not_called()

    def test_changed_body_quarantines_pending_prior_revision(self):
        with patch.object(M,'fetch_github_json',return_value=self.doc):
            self.assertEqual(M.ingest_targeted_github_issue(self.db,self.repo,REMOTE,'GH-000487'),'QUEUED')
        body = json.loads(self.doc['body']);body['order']['allowed_files'] = ['tools/other.py']
        updated = {**self.doc,'body':json.dumps(body)}
        with patch.object(M,'fetch_github_json',return_value=updated):
            self.assertEqual(M.ingest_targeted_github_issue(self.db,self.repo,REMOTE,'GH-000487'),
                             'HOLD_CONFLICTING_REVISION')
        self.assertEqual(self.db.execute('SELECT state FROM orders WHERE id=?',('GH-000487',)).fetchone()[0],
                         'HOLD_CONFLICTING_REVISION')

    def test_main_one_id_skips_local_inbox_and_unrelated_recovery(self):
        other = {'id':'WMM-OTHER-001','instruction':'Unrelated pending order shall remain unchanged.',
                 'allowed_files':['tools/other.py'],'test_mode':'static'}
        M.submit(self.db, other)
        # Put a file in the local inbox that must NOT be ingested.
        inbox = self.state / 'inbox'
        inbox.mkdir(parents=True)
        (inbox / 'unrelated.json').write_text(json.dumps(other),encoding='utf-8')
        with (patch.object(M,'fetch_github_json',return_value=self.doc),
              patch.object(M,'ingest_github_issues') as scan,
              patch.object(M,'ingest_local_inbox') as local,
              patch.object(M,'mark_interrupted_holds') as interrupted,
              patch.object(M,'recover_verified_completions') as recovery,
              patch.object(M,'once',return_value={'task':'GH-000487','status':'LOCAL_REVIEWED_STATIC_ONLY'}) as one):
            result = M.main(['once','--repo',str(self.repo),'--state',str(self.state),
                             '--github-repo',REMOTE,'--task-id','GH-000487'])
        self.assertEqual(result,0)
        scan.assert_not_called();local.assert_not_called()
        interrupted.assert_not_called();recovery.assert_not_called()
        one.assert_called_once()
        self.assertTrue((inbox/'unrelated.json').is_file())
        self.assertEqual(self.db.execute('SELECT state FROM orders WHERE id=?',('WMM-OTHER-001',)).fetchone()[0], 'PENDING')

    def test_missing_selected_task_is_not_false_success(self):
        with patch.object(M,'fetch_github_json',return_value=self.doc),\
             patch.object(M,'once',return_value={'status':'NO_PENDING_WORK'}):
            result=M.main(['once','--repo',str(self.repo),'--state',str(self.state),
                           '--github-repo',REMOTE,'--task-id','GH-000487'])
        self.assertEqual(result,2)

if __name__ == '__main__':
    unittest.main()

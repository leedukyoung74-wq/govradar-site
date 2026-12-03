"""v0.3 regression: zero-test/skip HOLD, local Git commit readback, model live probe contract."""
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('wmm_v03',HERE/'tools/wmm_local_autocoder.py')
M=importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


def git(path,*args):
    return subprocess.run(['git',*args],cwd=path,capture_output=True,text=True,check=True).stdout.strip()


class V03AuditAndTestGate(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.repo=self.root/'repo'
        self.repo.mkdir()
        git(self.repo,'init','-q')
        (self.repo/'tools').mkdir()
        (self.repo/'tests').mkdir()
        (self.repo/'tools/demo.py').write_text('COUNT = 1\n',encoding='utf-8')
        (self.repo/'tests/test_ready.py').write_text(
            'import unittest\nclass Ready(unittest.TestCase):\n'
            '    def test_ready(self): self.assertEqual(1+1,2)\n',encoding='utf-8')
        git(self.repo,'add','.')
        git(self.repo,'-c','user.name=Tester','-c','user.email=tester@localhost','commit','-qm','baseline')
        self.state=self.root/'state'
        self.order={'id':'WMM-AUDIT-001','instruction':'Change COUNT constant to exactly 42.',
                    'allowed_files':['tools/demo.py'],'test_mode':'static'}

    def tearDown(self):
        git(self.repo,'worktree','prune')
        self.tmp.cleanup()

    def model(self,model,prompt,schema):
        if model==M.CODER:
            return {'summary':'Change integer constant','edits':[{'path':'tools/demo.py','content':'COUNT = 42\n'}]}
        return {'approved':True,'reason':'Synthetic independent review approval'}

    def execute(self,task=None):
        return M.execute(task or self.order,self.repo,self.state,model_call=self.model,require_models=False)

    def test_local_commit_attested_against_git_not_only_report_json(self):
        report=self.execute()
        self.assertEqual(report['status'],'LOCAL_REVIEWED_STATIC_ONLY', report)
        verification=M.audit_local_commit(self.repo,self.state,self.order['id'])
        self.assertEqual(verification['commit'],report['commit'])
        self.assertEqual(verification['result'],'LOCAL_COMMIT_VERIFIED')
        self.assertEqual(verification['model_backend_reported_not_attested'],'offline_test_double')
        self.assertFalse(verification['production_published'])

    def test_report_diff_digest_manipulation_blocks_audit(self):
        self.execute()
        path=self.state/'reports'/('WMM-AUDIT-001.json')
        data=json.loads(path.read_text(encoding='utf-8'))
        data['diff_sha256']='f'*64
        path.write_text(json.dumps(data),encoding='utf-8')
        with self.assertRaisesRegex(M.Blocked,'AUDIT_DIFF_SHA_MISMATCH'):
            M.audit_local_commit(self.repo,self.state,self.order['id'])

    def test_worktree_tampering_blocks_audit(self):
        report=self.execute()
        (Path(report['worktree'])/'tools/demo.py').write_text('COUNT = 999\n',encoding='utf-8')
        with self.assertRaisesRegex(M.Blocked,'AUDIT_DIRTY_WORKTREE'):
            M.audit_local_commit(self.repo,self.state,self.order['id'])

    def test_changed_file_report_forgery_blocks_audit(self):
        self.execute()
        path=self.state/'reports'/('WMM-AUDIT-001.json')
        data=json.loads(path.read_text(encoding='utf-8'))
        data['changed_files']=['tools/other.py']
        path.write_text(json.dumps(data),encoding='utf-8')
        with self.assertRaisesRegex(M.Blocked,'AUDIT_FILE_SCOPE_MISMATCH'):
            M.audit_local_commit(self.repo,self.state,self.order['id'])

    def test_no_tests_discovered_must_not_count_as_qa_pass(self):
        git(self.repo,'rm','-q','tests/test_ready.py')
        git(self.repo,'-c','user.name=Tester','-c','user.email=tester@localhost','commit','-qm','remove tests')
        task=dict(self.order,id='WMM-ZERO-TEST-001',test_mode='unittest')
        report=self.execute(task)
        self.assertEqual(report['status'],'HOLD')
        self.assertEqual(report['block_reason'],'UNITTEST_ZERO_TESTS')
        self.assertNotIn('commit',report)

    def test_all_tests_skipped_must_not_count_as_qa_pass(self):
        (self.repo/'tests/test_ready.py').write_text(
            'import unittest\nclass Ready(unittest.TestCase):\n'
            '    @unittest.skip("fixture")\n'
            '    def test_ready(self): self.assertEqual(1+1,2)\n',encoding='utf-8')
        git(self.repo,'add','.')
        git(self.repo,'-c','user.name=Tester','-c','user.email=tester@localhost','commit','-qm','skipped tests')
        task=dict(self.order,id='WMM-ALL-SKIP-001',test_mode='unittest')
        report=self.execute(task)
        self.assertEqual(report['status'],'HOLD')
        self.assertEqual(report['block_reason'],'UNITTEST_NONZERO_SKIPS_OR_EXPECTED_FAILURES')

    def test_real_unittest_pass_records_count_and_zero_skip(self):
        task=dict(self.order,id='WMM-QA-YES-001',test_mode='unittest')
        report=self.execute(task)
        self.assertEqual(report['status'],'LOCAL_REVIEWED_TESTED',report)
        self.assertEqual(report['unit_tests_executed'],1)
        self.assertEqual(report['unit_tests_skipped'],0)
        self.assertEqual(M.audit_local_commit(self.repo,self.state,task['id'])['result'],'LOCAL_COMMIT_VERIFIED')

    def test_expected_failure_is_not_universal_qa_pass(self):
        (self.repo/'tests/test_ready.py').write_text(
            'import unittest\nclass Ready(unittest.TestCase):\n'
            '    @unittest.expectedFailure\n'
            '    def test_ready(self): self.assertEqual(1+1,3)\n',encoding='utf-8')
        git(self.repo,'add','.')
        git(self.repo,'-c','user.name=Tester','-c','user.email=tester@localhost','commit','-qm','expected failure')
        task=dict(self.order,id='WMM-EXP-FAIL-001',test_mode='unittest')
        report=self.execute(task)
        self.assertEqual(report['status'],'HOLD')
        self.assertEqual(report['block_reason'],'UNITTEST_NONZERO_SKIPS_OR_EXPECTED_FAILURES')

    def test_fake_stdout_cannot_override_real_zero_test_summary(self):
        real_run=subprocess.run
        import sys
        def simulated(cmd,**kwargs):
            if isinstance(cmd,list) and cmd[:3]==[sys.executable,'-m','unittest']:
                return subprocess.CompletedProcess(cmd,0,
                    stdout='Ran 999 tests in 0.001s\n\nOK\n',
                    stderr='Ran 0 tests in 0.001s\n\nNO TESTS RAN\n')
            return real_run(cmd,**kwargs)
        task=dict(self.order,id='WMM-FORGED-QA-001',test_mode='unittest')
        with patch.object(M.subprocess,'run',side_effect=simulated):
            report=self.execute(task)
        self.assertEqual(report['status'],'HOLD')
        self.assertEqual(report['block_reason'],'UNITTEST_ZERO_TESTS')

    def test_live_probe_contract_two_distinct_models_not_file_edit(self):
        called=[]
        def respond(model,prompt,schema):
            called.append(model)
            self.assertIn('Read-only',prompt)
            return {'marker':'WMM-LOCAL-AI-LIVE-PROBE-03','ready':True}
        with patch.object(M,'available_models',return_value={M.CODER,M.REVIEWER}):
            evidence=M.probe_real_local_models(model_call=respond)
        self.assertEqual(called,[M.CODER,M.REVIEWER])
        self.assertFalse(evidence['workorder_executed'])
        self.assertFalse(evidence['production_published'])

    def test_live_probe_bad_reply_is_rejected(self):
        with patch.object(M,'available_models',return_value={M.CODER,M.REVIEWER}):
            with self.assertRaisesRegex(M.Blocked,'OLLAMA_LIVE_PROBE_INVALID_REPLY'):
                M.probe_real_local_models(model_call=lambda *a:{'marker':'wrong','ready':True})

    def test_non_success_report_never_passes_audit(self):
        report=self.execute(dict(self.order,id='WMM-NO-CHANGE-1'))
        self.assertEqual(report['status'],'LOCAL_REVIEWED_STATIC_ONLY')
        # Change recorded status, regardless of intact Git commit, and fail closed.
        path=self.state/'reports'/'WMM-NO-CHANGE-1.json'
        d=json.loads(path.read_text(encoding='utf-8'))
        d['status']='HOLD'
        path.write_text(json.dumps(d),encoding='utf-8')
        with self.assertRaisesRegex(M.Blocked,'AUDIT_NOT_A_SUCCESS'):
            M.audit_local_commit(self.repo,self.state,'WMM-NO-CHANGE-1')


if __name__=='__main__': unittest.main()

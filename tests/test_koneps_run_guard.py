import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import koneps_run_guard as G


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.remote, self.repo = self.root/'remote.git', self.root/'local'
        subprocess.run(['git','init','--bare','-q',str(self.remote)],check=True)
        subprocess.run(['git','init','-q','-b','data',str(self.repo)],check=True)
        G.git(self.repo,'config','user.name','QA'); G.git(self.repo,'config','user.email','qa@example.invalid')
        G.git(self.repo,'remote','add','origin',str(self.remote))
        (self.repo/'control').mkdir(); (self.repo/'feeds').mkdir()
        self.put(G.MARKER, {'schema':G.SCHEMA,'state':'READY'})
        self.put(G.STATUS,{})
        (self.repo/'feeds/other.json').write_text('original')
        G.git(self.repo,'add','.'); G.git(self.repo,'commit','-m','initial'); G.git(self.repo,'push','origin','data')
    def put(self,path,obj):
        (self.repo/path).write_text(json.dumps(obj),encoding='utf8')
    def remote_json(self,path):
        G.git(self.repo,'fetch','origin','data')
        return json.loads(G.git(self.repo,'show','origin/data:'+path))
    def publish(self,status):
        G.git(self.repo,'fetch','origin','data'); G.git(self.repo,'merge','--ff-only','origin/data')
        self.put(G.STATUS,{G.SOURCE:status}); G.git(self.repo,'add',G.STATUS)
        G.git(self.repo,'commit','-m','publish status'); G.git(self.repo,'push','origin','data')
    def good(self,token='1:1'):
        return dict(guard_run=token,state='SUCCESS',scan_attempts=4,requests=4,failed=0,coverage_partial=False)
    def test_reserve_and_release(self):
        self.assertTrue(G.transact(self.repo,'reserve','1:1')); self.publish(self.good())
        self.assertTrue(G.transact(self.repo,'release','1:1')); self.assertTrue(G.ready(self.remote_json(G.MARKER)))
    def test_no_publication_no_release(self):
        self.assertTrue(G.transact(self.repo,'reserve','1:1')); self.assertFalse(G.transact(self.repo,'release','1:1'))
        self.assertFalse(G.transact(self.repo,'reserve','2:1'))
    def test_duplicate_run_rejected(self):
        self.assertTrue(G.transact(self.repo,'reserve','1:1')); self.assertFalse(G.transact(self.repo,'reserve','1:1'))
    def test_retry_attempt_rejected(self):
        G.transact(self.repo,'reserve','1:1'); self.assertFalse(G.transact(self.repo,'reserve','1:2'))
    def test_other_run_cannot_release(self):
        G.transact(self.repo,'reserve','1:1'); self.publish(self.good('2:1'))
        self.assertFalse(G.transact(self.repo,'release','2:1'))
    def test_provider_hold_remains(self):
        G.transact(self.repo,'reserve','1:1'); self.publish(dict(self.good(),provider_hold='http_429'))
        self.assertFalse(G.transact(self.repo,'release','1:1'))
    def test_partial_remains(self):
        G.transact(self.repo,'reserve','1:1'); self.publish(dict(self.good(),coverage_partial=True,state='PARTIAL'))
        self.assertFalse(G.transact(self.repo,'release','1:1'))
    def test_prior_provider_hold_blocks_reservation(self):
        self.publish(dict(self.good(),provider_hold='http_429'))
        self.assertFalse(G.transact(self.repo,'reserve','1:1'))
    def test_malformed_prior_status_blocks_reservation(self):
        self.publish(None)
        self.assertFalse(G.transact(self.repo,'reserve','1:1'))
    def test_missing_marker(self):
        G.git(self.repo,'rm',G.MARKER); G.git(self.repo,'commit','-m','remove marker');G.git(self.repo,'push','origin','data')
        self.assertFalse(G.transact(self.repo,'reserve','1:1'))
    def test_invalid_marker(self):
        self.put(G.MARKER,{'state':'READY'});G.git(self.repo,'add',G.MARKER);G.git(self.repo,'commit','-m','bad');G.git(self.repo,'push','origin','data')
        self.assertFalse(G.transact(self.repo,'reserve','1:1'))
    def test_dirty_checkout_preserved(self):
        (self.repo/'feeds/other.json').write_text('local unsaved'); self.assertTrue(G.transact(self.repo,'reserve','1:1'))
        self.assertEqual((self.repo/'feeds/other.json').read_text(),'local unsaved')
        self.assertEqual(G.git(self.repo,'show','origin/data:feeds/other.json'),'original')
    def test_concurrent_push_rejected(self):
        original=G.git
        def race(repo,*args):
            if args[0]=='push' and str(repo)!=str(self.repo):
                (self.repo/'feeds/other.json').write_text('concurrent'); original(self.repo,'add','feeds/other.json'); original(self.repo,'commit','-m','concurrent');original(self.repo,'push','origin','data')
            return original(repo,*args)
        with patch.object(G,'git',side_effect=race):
            with self.assertRaises(subprocess.CalledProcessError): G.transact(self.repo,'reserve','1:1')
        self.assertTrue(G.ready(self.remote_json(G.MARKER)))
        self.assertEqual(G.git(self.repo,'show','origin/data:feeds/other.json'),'concurrent')
    def test_failed_release_push_retains_reservation(self):
        G.transact(self.repo,'reserve','1:1');self.publish(self.good())
        original=G.git
        def fail(repo,*args):
            if args[0]=='push':raise subprocess.CalledProcessError(1,['git','push'])
            return original(repo,*args)
        with patch.object(G,'git',side_effect=fail):
            with self.assertRaises(subprocess.CalledProcessError):G.transact(self.repo,'release','1:1')
        self.assertEqual(self.remote_json(G.MARKER),G.reserved('1:1'))
    def test_invalid_identity(self):
        for a,b in [('','1'),('0','1'),('1\n','1'),('1','x')]:
            with self.assertRaises(ValueError):G.identity(a,b)
    def test_authorized_token_exact_run_and_attempt(self):
        env={'GITHUB_RUN_ID':'1','GITHUB_RUN_ATTEMPT':'2','WMM_KONEPS_RESERVED':'1:2'}
        self.assertEqual(G.authorized_token(env),'1:2')
        for x in ('1:1','2:2','HOLD',None):
            self.assertEqual(G.authorized_token(dict(env,WMM_KONEPS_RESERVED=x)),'')
        self.assertEqual(G.authorized_token({}),'')
    def test_bad_status_counts(self):
        for fields in [dict(scan_attempts=0),dict(scan_attempts=True),dict(requests=3),dict(failed=1),dict(failed=False),dict(state='SKIPPED'),dict(guard_run='2:1')]:
            self.assertFalse(G.releasable(G.reserved('1:1'),{G.SOURCE:dict(self.good(),**fields)},'1:1'),fields)
    def test_empty_success_releases(self):
        self.assertTrue(G.releasable(G.reserved('1:1'),{G.SOURCE:dict(self.good(),state='EMPTY_SUCCESS')},'1:1'))

if __name__=='__main__':unittest.main()

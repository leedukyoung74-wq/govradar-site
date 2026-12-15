import json, os, unittest, urllib.parse
from unittest.mock import patch
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import feed_more as FM
from test_koneps_collector import row, page

S='KONEPS (Korea)'
class PagingTests(unittest.TestCase):
    def setUp(self):
        FM.STATS.clear()
        self.stack=patch.dict(os.environ,{'KONEPS_KEY':'test-key-not-real'}); self.stack.start(); self.addCleanup(self.stack.stop)
        for k,v in [('KONEPS_CHUNK_DAYS',14),('KONEPS_ROWS',2),('KONEPS_PAGE_CAP',3)]:
            p=patch.object(FM,k,v);p.start();self.addCleanup(p.stop)
        self.calls=[]
    def run_pages(self, responses):
        def fake(url):
            q=urllib.parse.parse_qs(urllib.parse.urlsplit(url).query); op=url.split('?')[0].rsplit('/',1)[-1]; p=int(q['pageNo'][0]); self.calls.append((op,p,int(q['numOfRows'][0])))
            r=responses.get((op,p),page([]))
            if isinstance(r,Exception): raise r
            return r
        return FM.koneps(fetch=fake)
    def goods(self,p):return (FM.KONEPS_OPS['goods'],p)
    def test_complete_pages(self):
        got=self.run_pages({self.goods(1):page([row('A'),row('B')],3),self.goods(2):page([row('C')],3)})
        self.assertEqual(len(got),3);self.assertFalse(FM.stat(S).get('coverage_partial'));self.assertEqual(FM.stat(S)['requests'],5)
    def test_missing_body(self):
        self.run_pages({self.goods(1):'{"response":{"header":{"resultCode":"00"}}}'})
        self.assertTrue(FM.stat(S)['coverage_partial']);self.assertGreater(FM.stat(S)['failed'],0)
    def test_bad_total(self):
        self.run_pages({self.goods(1):page([],total='bad')});self.assertTrue(FM.stat(S)['coverage_partial'])
    def test_bool_total(self):
        self.run_pages({self.goods(1):page([],total=True)});self.assertTrue(FM.stat(S)['coverage_partial'])
    def test_empty_nonzero(self):
        self.run_pages({self.goods(1):page([],3)});self.assertTrue(FM.stat(S)['coverage_partial'])
    def test_total_drift(self):
        self.run_pages({self.goods(1):page([row('A'),row('B')],3),self.goods(2):page([row('C')],4)});self.assertTrue(FM.stat(S)['coverage_partial'])
    def test_repeated_page(self):
        self.run_pages({self.goods(1):page([row('A'),row('B')],4),self.goods(2):page([row('A'),row('B')],4)});self.assertTrue(FM.stat(S)['coverage_partial'])
    def test_malformed_rows(self):
        self.run_pages({self.goods(1):page(['invalid'])});self.assertTrue(FM.stat(S)['coverage_partial'])
    def test_cap(self):
        self.run_pages({self.goods(p):page([row(f'A{p}'),row(f'B{p}')],8) for p in range(1,4)})
        self.assertTrue(FM.stat(S)['coverage_partial']);self.assertNotIn((FM.KONEPS_OPS['goods'],4,2),self.calls)
    def test_provider_code_stops_shared_scan(self):
        self.run_pages({self.goods(1):page([],code='30')});self.assertEqual(len(self.calls),1);self.assertEqual(FM.stat(S)['failed'],1)
    def test_http_errors_stop_shared_scan(self):
        import urllib.error
        for code in (401,403,429):
            FM.STATS.clear();self.calls.clear();self.run_pages({self.goods(1):urllib.error.HTTPError('https://example.invalid',code,'test',{},None)})
            self.assertEqual(len(self.calls),1);self.assertTrue(FM.stat(S)['coverage_partial'])
    def test_no_page_size_fallback_after_rejection(self):
        self.run_pages({self.goods(1):page([row('A'),row('B')],3),self.goods(2):page([],code='07')})
        self.assertEqual(self.calls,[(FM.KONEPS_OPS['goods'],1,2),(FM.KONEPS_OPS['goods'],2,2)])
    def test_budget_zero(self):
        with patch.object(FM,'KONEPS_TIME_BUDGET',0):self.run_pages({})
        self.assertFalse(self.calls);self.assertTrue(FM.stat(S)['coverage_partial'])
    def test_ceiling_and_attempts(self):
        self.run_pages({});self.assertEqual(FM.stat(S)['scan_ceiling'],12);self.assertEqual(FM.stat(S)['scan_attempts'],4)
    def test_single_wrapped_item(self):
        got=self.run_pages({self.goods(1):page({'item':row('A')},1)});self.assertEqual(len(got),1);self.assertFalse(FM.stat(S).get('coverage_partial'))
    def test_empty_total(self):
        self.assertEqual(self.run_pages({}),[]);self.assertFalse(FM.stat(S).get('coverage_partial'))
if __name__=='__main__':unittest.main()

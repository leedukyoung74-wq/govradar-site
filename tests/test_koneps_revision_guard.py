import unittest
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
from koneps_revision_guard import *


def row(no='A', order='009', **kw):
    return dict(bidNtceNo=no, bidNtceOrd=order, bidClseDt='2027-01-01 10:00', presmptPrce='900000000', **kw)


class GuardTests(unittest.TestCase):
    def test_numeric_order(self):
        i=RevisionIndex(); i.add('goods',row(order='9')); i.add('goods',row(order='10'))
        self.assertEqual(i.selected()[0][1]['bidNtceOrd'],'10')
    def test_order_reverse(self):
        i=RevisionIndex(); i.add('goods',row(order='10')); i.add('goods',row(order='9'))
        self.assertEqual(i.selected()[0][1]['bidNtceOrd'],'10')
    def test_latest_closed_selected_before_filter(self):
        i=RevisionIndex(); i.add('goods',row(order='9')); latest=row(order='10');latest['bidClseDt']='2000-01-01 10:00';i.add('goods',latest)
        self.assertEqual(i.selected(),[('goods',latest)]);self.assertFalse(allow_prior({'sid':'A-9'},i.observed))
    def test_latest_under_threshold_selected(self):
        i=RevisionIndex();i.add('goods',row(order='9'));latest=row(order='10');latest['presmptPrce']='10';i.add('goods',latest)
        self.assertEqual(amount(i.selected()[0][1]),10)
    def test_same_order_conflict(self):
        i=RevisionIndex();i.add('goods',row());i.add('goods',row(title='different'));self.assertEqual(i.selected(),[])
    def test_higher_order_resolves_older_conflict(self):
        i=RevisionIndex();i.add('goods',row());i.add('goods',row(title='different'));i.add('goods',row(order='10'));self.assertEqual(len(i.selected()),1)
    def test_invalid_order_blocks_id(self):
        i=RevisionIndex();i.add('goods',row());i.add('goods',row(order='?'));self.assertEqual(i.selected(),[]);self.assertEqual(i.observed,{'A'})
    def test_missing_order_blocks(self):
        i=RevisionIndex();i.add('goods',row(order=None));self.assertEqual(i.selected(),[])
    def test_duplicate_same_order(self):
        i=RevisionIndex();i.add('goods',row());self.assertEqual(i.add('goods',row()),'duplicate-order');self.assertEqual(len(i.selected()),1)
    def test_missing_id(self):
        i=RevisionIndex();self.assertEqual(i.add('goods',{}),'missing-id');self.assertFalse(i.selected())
    def test_cache_regression(self):
        self.assertEqual(reject_cached_regression([{'sid':'A-9'}],[{'source':SOURCE,'sid':'A-10'}]),[])
    def test_equal_cache_revision(self):
        self.assertEqual(len(reject_cached_regression([{'sid':'A-010'}],[{'source':SOURCE,'sid':'A-10'}])),1)
    def test_other_source_cache_not_compared(self):
        self.assertEqual(len(reject_cached_regression([{'sid':'A-9'}],[{'source':'Other','sid':'A-10'}])),1)
    def test_unseen_prior_candidate(self):
        self.assertTrue(allow_prior({'sid':'A-9'},{'B'}))
    def test_observed_prior_block(self):
        self.assertFalse(allow_prior({'sid':'A-9'},{'A'}));self.assertFalse(allow_prior({'sid':'broken'},set()))
    def test_valid_urls(self):
        self.assertTrue(official_url('https://www.g2b.go.kr/x'));self.assertTrue(official_url('https://g2b.go.kr:443/x'))
    def test_bad_urls(self):
        for u in ['http://g2b.go.kr/x','https://g2b.go.kr.evil/x','https://other.example/x','https://user@g2b.go.kr/x','https://g2b.go.kr:444/x','https://g2b.go.kr/ x','https://g2b.go.kr\\x']:
            self.assertFalse(official_url(u),u)
    def test_fragment_rejected_to_match_public_audit(self):
        self.assertFalse(official_url('https://www.g2b.go.kr/notice#fragment'))

    def test_deadline(self):
        self.assertEqual(deadline('2027-01-01 10:30:00'),'2027-01-01T10:30:00+09:00');self.assertEqual(deadline('202701011030'),'2027-01-01T10:30:00+09:00')
    def test_invalid_deadline(self):
        for s in ['2027-02-30 10:00','2027-01-01 10:00junk','2027-01-01 25:00','2027-01-01']:
            self.assertEqual(deadline(s),'')
    def test_exact_large_amount(self):
        self.assertEqual(amount({'presmptPrce':'9007199254740993'}),9007199254740993)
    def test_bad_amount(self):
        for s in ['inf','NaN','1e999','-1','1,2,3','1e9']:
            self.assertEqual(amount({'presmptPrce':s}),0)
    def test_amount_valid_fallback(self):
        self.assertEqual(amount({'presmptPrce':'inf','asignBdgtAmt':'500,000,000.00'}),500000000)

if __name__=='__main__': unittest.main()

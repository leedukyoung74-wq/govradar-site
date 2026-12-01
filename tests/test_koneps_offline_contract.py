"""KONEPS normalization review uses fixed fixtures and zero network/keys."""
import datetime as dt
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
import koneps_offline_contract as K

NOW=dt.datetime(2026,12,1,14,tzinfo=dt.timezone.utc)

def row(**kw):
    base={"bidNtceNo":"2026-012345678","bidNtceOrd":"00",
          "bidNtceNm":"입찰공고 시험", "dminsttNm":"한국 수요기관",
          "bidClseDt":"2026-12-02 15:00:00",
          "bidNtceDtlUrl":"https://www.g2b.go.kr/link/notice/2026"}
    base.update(kw)
    return base

def page(items, total=None):
    return {"response":{"header":{"resultCode":"00", "resultMsg":"NORMAL SERVICE."},
            "body":{"items":{"item":items}, "totalCount":len(items) if total is None else total,
                    "pageNo":1, "numOfRows":100}}}

class ContractTest(unittest.TestCase):
    def test_normalize_official_kst_deadline_and_candidate_grade(self):
        a=K.parse_page(page([row()]),"services",now=NOW)
        self.assertEqual(a["status"],"PARTIAL")
        self.assertFalse(a["verified_live_api"])
        self.assertEqual(len(a["rows"]),1)
        x=a["rows"][0]
        self.assertEqual(x["iso"],"KR")
        self.assertEqual(x["deadline_at"],"2026-12-02T15:00:00+09:00")
        self.assertEqual(x["verify"],"search")
        self.assertEqual(x["source"],"KONEPS (Korea)")

    def test_provider_error_fails_closed_not_empty_success(self):
        a=page([]);a["response"]["header"]["resultCode"]="20"
        with self.assertRaisesRegex(ValueError,"provider_result_not_success"):
            K.parse_page(a,"goods",now=NOW)

    def test_actual_zero_total_is_partial_not_proof_of_full_coverage(self):
        a=K.parse_page(page([],0),"foreign",now=NOW)
        self.assertEqual(a["status"],"PARTIAL")
        self.assertEqual(a["rows"],[])

    def test_nonzero_total_empty_page_is_not_success(self):
        with self.assertRaisesRegex(ValueError,"nonempty_total"):
            K.parse_page(page([],12),"construction",now=NOW)

    def test_cancelled_and_expired_do_not_appear_active(self):
        a=K.parse_page(page([
            row(bidNtceOrd="00",bidNtceSttusNm="취소공고"),
            row(bidNtceOrd="01",bidClseDt="2026-12-01 10:00:00")]),"services",now=NOW)
        self.assertEqual(a["rows"],[])
        self.assertEqual(a["skipped"],2)

    def test_refuse_external_url_and_malformed_buyer(self):
        a=K.parse_page(page([row(bidNtceDtlUrl="https://not-g2b.kr/item"),
                             row(bidNtceOrd="01",dminsttNm="",ntceInsttNm="")]),"goods",now=NOW)
        self.assertEqual(a["rejected"],2)

    def test_notice_revision_preserved_without_collapsing_distinct_revision(self):
        a=K.parse_page(page([row(),row(),row(bidNtceOrd="01")]),"goods",now=NOW)
        self.assertEqual(len(a["rows"]),2)
        self.assertEqual(a["skipped"],1)

    def test_wrong_shape_or_category_rejected(self):
        for payload,cat in (({}, "goods"),(page("bad"),"services"),(page([]),"other")):
            with self.subTest(cat=cat):
                with self.assertRaises(ValueError):
                    K.parse_page(payload,cat,now=NOW)

    def test_aware_deadline_is_not_relabelled_utc(self):
        x=K.normalize_notice(row(bidClseDt="2026-12-02T15:00:00+09:00"),"goods",now=NOW)
        self.assertEqual(x["deadline_at"],"2026-12-02T15:00:00+09:00")


if __name__=="__main__":
    unittest.main()

"""KONEPS normalization review uses fixed fixtures and zero network/keys."""
import datetime as dt
import json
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

    def test_xml_official_response_is_bounded_and_never_full_coverage(self):
        xml = """<response><header><resultCode>00</resultCode></header>
          <body><totalCount>1</totalCount><pageNo>1</pageNo>
            <numOfRows>5</numOfRows><items><item>
              <bidNtceNo>2026-012345678</bidNtceNo><bidNtceOrd>00</bidNtceOrd>
              <bidNtceNm>입찰공고 시험</bidNtceNm>
              <dminsttNm>한국 수요기관</dminsttNm>
              <bidClseDt>2026-12-02 15:00:00</bidClseDt>
              <bidNtceDtlUrl>https://www.g2b.go.kr/link/notice/2026</bidNtceDtlUrl>
            </item></items></body></response>"""
        out=K.parse_document(xml.encode("utf-8"),"works",now=NOW)
        self.assertEqual(out["status"],"PARTIAL")
        self.assertFalse(out["verified_live_api"])
        self.assertEqual(len(out["rows"]),1)
        self.assertEqual(out["rows"][0]["source"],"KONEPS (Korea)")
        self.assertEqual(out["rows"][0]["type"],"construction")

    def test_xml_gateway_and_nonzero_success_codes_never_mean_no_bids(self):
        errors=[
            "<OpenAPI_ServiceResponse><cmmMsgHeader><returnReasonCode>"
            "SERVICE_KEY_IS_NOT_REGISTERED_ERROR</returnReasonCode></cmmMsgHeader></OpenAPI_ServiceResponse>",
            "<response><header><resultCode>PERMISSION_DENIED</resultCode>"
            "</header><body><totalCount>0</totalCount></body></response>",
            "<response><header><resultCode>00</resultCode></header><body>",
            "<!DOCTYPE response [<!ENTITY e SYSTEM 'file:///etc/passwd'>]>"
            "<response><header><resultCode>00</resultCode></header>"
            "<body><totalCount>0</totalCount></body></response>",
        ]
        for xml in errors:
            with self.subTest(xml=xml[:26]):
                with self.assertRaises(ValueError):
                    K.parse_document(xml,"goods",now=NOW)

    def test_bounded_payload_and_json_contract_match(self):
        obj=page([row()])
        out=K.parse_document(json.dumps(obj), "goods", now=NOW)
        self.assertEqual(out["rows"], K.parse_page(obj,"goods",now=NOW)["rows"])
        with self.assertRaisesRegex(ValueError,"response_too_large"):
            K.parse_document("x" * 450001,"goods",now=NOW)
        with self.assertRaisesRegex(ValueError,"response_not_text"):
            K.parse_document({"response":obj},"goods",now=NOW)
        with self.assertRaisesRegex(ValueError,"provider_json_invalid"):
            K.parse_document("{bad","goods",now=NOW)

    def test_xml_duplicate_fields_and_fake_totals_are_rejected(self):
        xml="""<response><header><resultCode>00</resultCode></header>
        <body><totalCount>0</totalCount><pageNo>1</pageNo>
        <numOfRows>5</numOfRows><items><item><bidNtceNo>abcde12345</bidNtceNo>
        <bidNtceNo>abcdef12345</bidNtceNo></item></items></body></response>"""
        with self.assertRaisesRegex(ValueError,"provider_xml_duplicate_field"):
            K.parse_document(xml,"goods",now=NOW)
        bad=page([row()]);bad["response"]["body"]["totalCount"]=0
        with self.assertRaisesRegex(ValueError,"zero_total_but_records_present"):
            K.parse_page(bad,"goods",now=NOW)

    def test_only_official_https_default_port_clean_urls_allowed(self):
        for url in ("https://staging.g2b.go.kr/item/123",
                    "https://www.g2b.go.kr:4443/item/123",
                    "https://www.g2b.go.kr/item/123#fragment",
                    "https://who@www.g2b.go.kr/item/123",
                    "https://www.g2b.go.kr:invalid/item/123",
                    "http://www.g2b.go.kr/item/123"):
            with self.subTest(url=url):
                out=K.parse_page(page([row(bidNtceDtlUrl=url)]),
                                 "goods",now=NOW)
                self.assertEqual(out["rows"],[])
                self.assertEqual(out["rejected"],1)
        good=K.parse_page(page([row(bidNtceDtlUrl=
                        "https://www.g2b.go.kr:443/item/123")]),
                          "goods",now=NOW)
        self.assertEqual(len(good["rows"]),1)
        apex=K.parse_page(page([row(bidNtceDtlUrl="https://g2b.go.kr/item/123")]),"goods",now=NOW)
        self.assertEqual(len(apex["rows"]),1)

    def test_match_existing_main_probe_success_result_codes(self):
        for code in ("00","0","NORMAL_SERVICE"):
            with self.subTest(resultCode=code):
                payload=page([row()]);payload["response"]["header"]["resultCode"]=code
                out=K.parse_page(payload,"goods",now=NOW)
                self.assertEqual(out["status"],"PARTIAL")
                self.assertEqual(len(out["rows"]),1)
        payload=page([row()]);payload["response"]["header"]["resultCode"]="PERMISSION_DENIED"
        with self.assertRaisesRegex(ValueError,"provider_result_not_success"):
            K.parse_page(payload,"goods",now=NOW)

    def test_main_probe_works_alias_keeps_construction_category(self):
        out=K.parse_page(page([row()]),"works",now=NOW)
        self.assertEqual(out["rows"][0]["type"],"construction")
        q=K.plan_query_windows("2026-12-01","2026-12-01","works")
        self.assertEqual(q[0]["category"],"works")
        self.assertEqual(q[0]["days_inclusive"],1)

    def test_wrong_shape_or_category_rejected(self):
        for payload,cat in (({}, "goods"),(page("bad"),"services"),(page([]),"other")):
            with self.subTest(cat=cat):
                with self.assertRaises(ValueError):
                    K.parse_page(payload,cat,now=NOW)

    def test_official_seven_day_query_cap_one_window(self):
        windows=K.plan_query_windows("2026-11-25","2026-12-01","goods")
        self.assertEqual(len(windows),1)
        self.assertEqual(windows[0]["from_kst"],"202611250000")
        self.assertEqual(windows[0]["to_kst"],"202612012359")
        self.assertEqual(windows[0]["days_inclusive"],7)

    def test_eight_day_range_becomes_two_bounded_windows(self):
        windows=K.plan_query_windows("2026-11-25","2026-12-02","services")
        self.assertEqual(len(windows),2)
        self.assertEqual([v["days_inclusive"] for v in windows],[7,1])
        self.assertEqual(windows[1]["from_kst"],"202612020000")

    def test_long_backfill_exceeding_five_windows_fails_closed(self):
        with self.assertRaisesRegex(ValueError,"request_window_budget_exceeded"):
            K.plan_query_windows("2026-11-01","2026-12-15","construction")

    def test_invalid_window_or_category_does_not_build_api_query(self):
        pairs=[("2026-12-02","2026-12-01","goods"),
               ("2026-13-01","2026-13-02","goods"),
               ("2026-12-01T00:00","2026-12-02","goods"),
               ("2026-12-01","2026-12-02","unknown")]
        for start,end,category in pairs:
            with self.subTest(start=start,category=category):
                with self.assertRaises(ValueError):
                    K.plan_query_windows(start,end,category)

    def test_known_category_codes_and_alias_plan_without_network(self):
        for kind in sorted(K.CATEGORIES):
            x=K.plan_query_windows("2026-12-01","2026-12-01",kind)
            self.assertEqual([kind],[v["category"] for v in x])
            self.assertEqual(x[0]["days_inclusive"],1)

    def test_aware_deadline_is_not_relabelled_utc(self):
        x=K.normalize_notice(row(bidClseDt="2026-12-02T15:00:00+09:00"),"goods",now=NOW)
        self.assertEqual(x["deadline_at"],"2026-12-02T15:00:00+09:00")


if __name__=="__main__":
    unittest.main()

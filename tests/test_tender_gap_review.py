"""Stored sample gap review is not an authorization or live-feed result."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from tender_gap_review import build_tender_gap_review
import world_source_coverage_audit as W

class TenderGapReviewTests(unittest.TestCase):
    def inputs(self):
        countries=json.loads((ROOT/"src/countries_meta.json").read_text(encoding="utf8"))
        regions=json.loads((ROOT/"src/regions.json").read_text(encoding="utf8"))
        registry=[
          {"id":"NAT-KR","iso":"KR","kind":"national-portal","url":"https://example.org/kr","url_status":200,"robots":"allowed"},
          {"id":"NAT-CA","iso":"CA","kind":"national-portal","url":"https://example.org/ca","url_status":200,"robots":"disallowed"},
          {"id":"NAT-AU","iso":"AU","kind":"national-portal","url":"https://example.org/au","url_status":403},
          {"id":"NAT-JP","iso":"JP","kind":"national-portal","url":"https://example.org/jp","url_status":"URLError"}]
        feed={"updated":"2026-12-15T15:22Z","count":3,"items":[{"iso":"ET"},{"iso":"ET"},{"iso":"BL"}]}
        return countries,regions,registry,feed
    def test_scope_and_actions(self):
        r=build_tender_gap_review(*self.inputs())
        self.assertEqual(len(r["records"]),216)
        self.assertEqual(r["sovereign_with_sample"],1)
        self.assertEqual(r["sovereign_without_sample"],192)
        self.assertEqual(r["special_regions_with_sample"],0)
        self.assertEqual(r["outside_scope"],["BL"])
        by={x["iso"]:x for x in r["records"]}
        self.assertEqual(by["KR"]["next_action"],"VERIFY_SCHEMA_ACCESS_REUSE")
        self.assertEqual(by["CA"]["next_action"],"AUTHORIZED_ALTERNATIVE_ONLY")
        self.assertEqual(by["AU"]["next_action"],"REVIEW_ACCESS_RESTRICTION")
        self.assertEqual(by["JP"]["next_action"],"VERIFY_OFFICIAL_ROUTE")
        self.assertEqual(by["KP"]["next_action"],"POLICY_REVIEW")
        self.assertEqual(by["NZ"]["next_action"],"REQUIRE_GETS_PERMISSION_OR_LICENSED_ALTERNATIVE")
        self.assertEqual(by["CO"]["next_action"],"VERIFY_SECOP_OPEN_DATA_SCHEMA_AND_STATUS")
        self.assertTrue(by["NZ"]["policy_reference"].endswith("GetsTermsAndConditions.htm"))
        self.assertIn("p6dx-8zbt",by["CO"]["review_reference"])
        self.assertEqual(by["GB-SCT"]["sample_rows"],0)
        self.assertTrue(all(not x["live_feed_verified"] and not x["publication_approved"] for x in r["records"]))
        self.assertEqual(r["network_requests"],0)
    def test_malformed_input_rejected(self):
        c,g,r,f=self.inputs()
        for invalid in ({**f,"count":4},{**f,"updated":""},{**f,"items":[{"iso":"?"}],"count":1}):
            with self.assertRaises(ValueError):
                build_tender_gap_review(c,g,r,invalid)
        with self.assertRaises(ValueError):
            build_tender_gap_review(c,g,r+[r[0]],f)
    def test_explicit_snapshot_only(self):
        self.assertIsNone(W.build_coverage(ROOT)["runtime_tender_gap_review"])
        c,g,r,f=self.inputs()
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            (p/"tenders.json").write_text(json.dumps(f),encoding="utf8")
            (p/"sources_registry.json").write_text(json.dumps(r),encoding="utf8")
            report=W.build_coverage(ROOT,p)
            self.assertEqual(report["runtime_tender_gap_review"],build_tender_gap_review(c,g,r,f))

if __name__=="__main__":
    unittest.main()

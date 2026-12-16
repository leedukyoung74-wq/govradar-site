"""Known failed sources are not automatically promoted by reference evidence."""
import json
from pathlib import Path
import sys
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
import failed_source_recovery_review as R

class FailedSourceRecoveryReviewTests(unittest.TestCase):
    def registry(self):
        return json.loads((ROOT/"tools/sources/registry.json").read_text(encoding="utf-8"))
    def test_five_routes_and_no_permission_escalation(self):
        p=R.build_recovery_review(self.registry())
        self.assertEqual(len(p["sources"]),5)
        self.assertEqual(p["network_requests"],0)
        self.assertEqual(p["automatic_substitutions"],0)
        self.assertFalse(p["publication_approved"])
        for row in p["sources"]:
            self.assertFalse(row["live_feed_verified"])
            self.assertFalse(row["production_import"])
            self.assertFalse(row["publication_approved"])
            self.assertTrue(row["references"])
            for ref in row["references"]:
                self.assertFalse(ref["network_allowed"])
                self.assertFalse(ref["automatic_substitution_allowed"])
                self.assertFalse(ref["publication_approved"])
    def test_distinct_scope_and_permission_routes(self):
        p=R.build_recovery_review(self.registry())
        rows={r["source_id"]:r for r in p["sources"]}
        self.assertEqual(rows["INT-UNGM"]["action"],"REQUIRE_WRITTEN_REUSE_AND_API_SCOPE_PERMISSION")
        self.assertEqual(rows["INT-AFDB"]["action"],"VERIFY_OFFICIAL_RSS_ENDPOINT_AND_PERMISSION")
        self.assertIn("CONSULTING_ONLY",{r["kind"] for r in rows["INT-ADB"]["references"]})
        self.assertIn("HISTORICAL_AWARDS_NOT_OPEN_TENDERS",{r["kind"] for r in rows["INT-ADB"]["references"]})
        self.assertIn("OFFICIAL_ALERT_SUBSCRIPTION_NOT_FEED",{r["kind"] for r in rows["INT-AFDB"]["references"]})
        self.assertIn("OFFICIAL_SUBSCRIPTION_INSTRUCTIONS_NOT_FEED",{r["kind"] for r in rows["NAT-CA-CANADABUYS"]["references"]})
        self.assertIn("CATALOG_SAME_HOST_NOT_ALTERNATE",{r["kind"] for r in rows["NAT-CA-CANADABUYS"]["references"]})
    def test_missing_duplicate_or_changed_source_fails_closed(self):
        rows=self.registry()
        with self.assertRaises(ValueError):
            R.build_recovery_review(rows+[rows[0]])
        with self.assertRaises(ValueError):
            R.build_recovery_review([r for r in rows if r["id"]!="INT-UNGM"])
        with self.assertRaises(ValueError):
            R.build_recovery_review([{**r,"url":"https://example.org"} if r["id"]=="INT-UNDP" else r for r in rows])
    def test_world_audit_includes_review_only_routes(self):
        import world_source_coverage_audit as W
        self.assertEqual(W.build_coverage(ROOT)["failed_source_recovery_review"],R.build_recovery_review(self.registry()))

if __name__=="__main__":
    unittest.main()

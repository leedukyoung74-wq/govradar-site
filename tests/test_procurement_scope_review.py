"""Exact place identity matters more than matching registry row totals."""
import sys
from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
import world_source_coverage_audit as W

class ProcurementScopeTests(unittest.TestCase):
    def test_full_repository_scope(self):
        report=W.build_coverage(ROOT)["procurement_scope_review"]
        rows=report["records"]
        self.assertEqual(len(rows),216)
        self.assertEqual(len({r["iso"] for r in rows}),216)
        self.assertEqual(report["sovereign_missing"],["KP","LI","SM"])
        self.assertEqual(report["out_of_scope_national_codes"],["PS","TW","XK"])
        self.assertEqual(report["regional_registry_associations"],3)
        by={r["iso"]:r for r in rows}
        self.assertEqual(by["KP"]["status"],"POLICY_REVIEW")
        self.assertEqual(by["LI"]["reference"]["url"],"https://vergaben.llv.li/")
        self.assertEqual(by["SM"]["status"],"OFFICIAL_REFERENCE_REVIEW")
        self.assertEqual(by["GB-SCT"]["registry_ids"],["SUB-GB-12"])
        self.assertEqual(by["GB-WLS"]["registry_ids"],["SUB-GB-13"])
        self.assertEqual(by["GB-NIR"]["registry_ids"],["SUB-GB-14"])
        self.assertTrue(all(not r["live_feed_verified"] and not r["publication_approved"] for r in rows))
        self.assertEqual(report["network_requests"],0)

    def test_all_region_review_routes_have_exact_catalog_evidence(self):
        rows=W.build_coverage(ROOT)["procurement_scope_review"]["records"]
        regional=[r for r in rows if r["scope"]=="special_region"]
        self.assertEqual(len(regional),23)
        refs=[r for r in regional if r["reference"]]
        self.assertEqual(len(refs),20)
        self.assertEqual({r["iso"] for r in refs},set(W.REGIONAL_REVIEW_ROUTES))
        self.assertTrue(all(r["reference"]["access"]=="not_live_tested" for r in refs))
        self.assertEqual(sum(r["reference"]["kind"]=="PROCUREMENT_CANDIDATE" for r in refs),11)
        self.assertEqual(sum(r["reference"]["kind"]=="PARENT_PORTAL_REGION_FILTER_REVIEW" for r in refs),2)
        self.assertTrue(all(not r["live_feed_verified"] for r in regional))

    def test_changed_catalog_reference_fails_closed(self):
        with self.assertRaises(ValueError):
            W.procurement_scope_review({},{"PH-BARMM":{"parent":"PH"}},[],
                {"PH-BARMM":{"government_business":[{"url":"https://example.org/","access":"not_live_tested"}]}})

    def test_wrong_parent_rejected(self):
        with self.assertRaises(ValueError):
            W.procurement_scope_review({},{"GB-SCT":{"parent":"GB"}},
                [{"id":"SUB-GB-12","kind":"sub-national","iso":"FR"}])

    def test_duplicate_ids_rejected(self):
        with self.assertRaises(ValueError):
            W.procurement_scope_review({}, {}, [{"id":"A"},{"id":"A"}])

if __name__=="__main__":
    unittest.main()

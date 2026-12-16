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

    def test_wrong_parent_rejected(self):
        with self.assertRaises(ValueError):
            W.procurement_scope_review({},{"GB-SCT":{"parent":"GB"}},
                [{"id":"SUB-GB-12","kind":"sub-national","iso":"FR"}])

    def test_duplicate_ids_rejected(self):
        with self.assertRaises(ValueError):
            W.procurement_scope_review({}, {}, [{"id":"A"},{"id":"A"}])

if __name__=="__main__":
    unittest.main()

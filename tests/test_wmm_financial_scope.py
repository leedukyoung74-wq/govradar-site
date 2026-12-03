import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from wmm_financial_scope import build, DOMAINS
class FinancialScopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.report=build(ROOT)
    def test_exact_scope(self):
        r=self.report
        self.assertEqual(r["scope"],{"countries":193,"special_regions":23,"total":216})
        self.assertEqual(len(r["jurisdictions"]),216)
        self.assertEqual(r["research_slots"],216*len(DOMAINS))
        self.assertEqual(sum(r["status_counts"].values()),r["research_slots"])
    def test_regions_not_inherited(self):
        rows=self.report["jurisdictions"]
        self.assertEqual(rows["CN-HK"]["registry_parent"],"CN")
        self.assertIsNone(rows["CN-HK"]["monetary_authority"])
        self.assertEqual(rows["GB-SCT"]["cbdc_milestones"],[])
        self.assertEqual(rows["GB-SCT"]["domains"]["retail_cbdc"]["status"],"RESEARCH_REQUIRED")
    def test_evidence_not_live(self):
        r=self.report
        self.assertEqual(r["live_verified_jurisdictions"],0)
        self.assertFalse(r["production_deployed"])
        self.assertEqual(r["jurisdictions"]["US"]["domains"]["bank_resolution"]["evidence_count"],1)
        self.assertEqual(r["jurisdictions"]["KR"]["domains"]["retail_cbdc"]["evidence_count"],0)
        self.assertEqual(r["jurisdictions"]["KR"]["domains"]["wholesale_cbdc"]["evidence_count"],1)
    def test_shared_euro_not_duplicate(self):
        r=self.report
        self.assertEqual(len(r["shared_cbdc_milestones"]),1)
        self.assertNotIn("EURO_AREA",r["jurisdictions"])
        self.assertEqual(r["jurisdictions"]["FR"]["cbdc_milestones"],[])

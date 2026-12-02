import datetime as dt
import pathlib
import sys
import unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
import wmm_specialist_coverage as c
DAY=dt.date(2026,12,2)
def row(**kwargs):
    return dict({"stage":"facts","canonical_family_id":"fixture/model","kind":"AI",
        "official_url":"https://example.org/model","stage_evidence_url":"https://example.org/eval",
        "checked_date":"2026-12-02","version":"1","cost_class":"unknown","license_status":"unverified"},**kwargs)
class CoverageTests(unittest.TestCase):
    def test_target(self):
        x=c.audit([],DAY)
        self.assertEqual(len(x["stages"]),20)
        self.assertEqual(sum(r["target"] for r in x["stages"].values()),400)
        self.assertEqual(x["associations"],0)
    def test_versions_not_duplicate_coverage(self):
        x=c.audit([row(),row(version="2"),row(stage="translation")],DAY)
        self.assertEqual(x["associations"],2)
        self.assertEqual(x["unique_families"],1)
        self.assertEqual(x["duplicates"],1)
    def test_bad_records_not_counted(self):
        x=c.audit([row(kind="non_ai_tool"),row(stage_evidence_url=""),row(checked_date="2026-12-03")],DAY)
        self.assertEqual(x["associations"],0)
        self.assertEqual(x["rejected"],3)
    def test_target_not_approval(self):
        x=c.audit([row(canonical_family_id=f"fixture/model-{i}") for i in range(20)],DAY)
        self.assertEqual(x["stages"]["facts"]["status"],"TARGET_MET_RECORDS_ONLY")
        self.assertFalse(x["paid_call_allowed"])
        self.assertFalse(x["install_allowed"])
        self.assertFalse(x["publish_allowed"])
if __name__=="__main__":
    unittest.main()

import datetime as dt
import pathlib, sys, unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
import country_refresh_ledger as ledger

def snapshot():
    codes=[chr(65+a)+chr(65+b) for a in range(8) for b in range(26)][:193]
    return {"generated":"2026-12-01",
            "countries":[{"iso":c,"updated":"2026-10-30"} for c in codes],
            "regions":[{"iso":"AA-R%02d"%i,"updated":"2026-11-14"} for i in range(23)]}

class LedgerTests(unittest.TestCase):
    def test_complete_and_recomputed_not_claimed(self):
        out=ledger.build(snapshot(),dt.date(2026,12,2))
        self.assertEqual(out["total"],216)
        self.assertEqual((out["country_backlog"],out["region_backlog"]),(193,23))
        self.assertEqual([len(x) for x in out["plan"]["country_batches"]],[4,4,4,4])
        self.assertEqual(len(out["plan"]["regions"]),2)
        self.assertEqual(out["snapshot_generation_status"],"STALE_OR_UNKNOWN")
        self.assertTrue(all(r["pipeline_stage"]=="UNKNOWN" and r["last_live_publish"] is None for r in out["records"]))
    def test_incomplete_or_duplicate_fails(self):
        s=snapshot(); s["countries"].pop()
        with self.assertRaises(ValueError): ledger.build(s,dt.date(2026,12,2))
        s=snapshot(); s["regions"][1]=s["regions"][0]
        with self.assertRaises(ValueError): ledger.build(s,dt.date(2026,12,2))
    def test_bad_dates_prioritized_and_14_days_boundary(self):
        s=snapshot()
        s["countries"][0]["updated"]="2026-12-03"
        s["countries"][1]["updated"]="2026-11-18"
        s["countries"][2]["missing_record"]=True
        out=ledger.build(s,dt.date(2026,12,2))
        self.assertEqual(out["records"][0]["freshness_status"],"MISSING")
        self.assertEqual(out["records"][1]["freshness_status"],"INVALID_DATE")
        self.assertEqual(out["counts"]["country"]["CURRENT_DATE_ONLY"],1)
    def test_date_regression_and_no_content_claim(self):
        s=snapshot(); prev=snapshot()
        prev["countries"][0]["updated"]="2026-11-20"
        s["countries"][1]["updated"]="2026-12-01"
        out=ledger.build(s,dt.date(2026,12,2),prev)
        self.assertEqual(out["date_regressions"],["AA"])
        self.assertEqual(next(r for r in out["records"] if r["iso"]=="AB")["snapshot_date_movement"],"DATE_ADVANCED")
        self.assertEqual(next(r for r in out["records"] if r["iso"]=="AB")["leader_status"],"UNKNOWN")
if __name__=="__main__": unittest.main()

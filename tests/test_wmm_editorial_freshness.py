import datetime as dt
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from wmm_editorial_freshness import build,inspect
NOW=dt.datetime(2026,12,3,0,tzinfo=dt.timezone.utc)
class FreshnessTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)
        (self.root/"src").mkdir()
        for name in ("countries_meta.json","regions.json"):
            shutil.copyfile(ROOT/"src"/name,self.root/"src"/name)
    def write(self,iso,value,region=False):
        p=self.root/"export"/("regions" if region else "countries")/(iso+".json")
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(json.dumps(value),encoding="utf-8")
        return p
    def test_unavailable_is_not_stale_or_live(self):
        r=build(self.root,NOW)
        self.assertEqual(r["status_counts"]["RECORD_UNAVAILABLE"],216)
        self.assertEqual(r["status_counts"]["REVIEW_DUE"],0)
        self.assertEqual(r["suggested_review_batch"],[])
        self.assertFalse(r["native_queue_attached"])
    def test_age_research_not_edit(self):
        self.write("KR",{"updated":"2026-12-03","asof":"2026-11-19"})
        self.write("US",{"updated":"2026-12-01","asof":"2026-11-01"})
        self.write("CN-HK",{"updated":"2026-12-02","asof":"2026-12-02"},True)
        r=build(self.root,NOW,batch_size=1)
        self.assertEqual(r["status_counts"]["REVIEW_DUE"],2)
        self.assertEqual(r["status_counts"]["DATED_RECORD_ONLY"],1)
        self.assertEqual(r["suggested_review_batch"],["US"])
    def test_missing_future_and_inconsistent_dates(self):
        for data in ({"updated":"2026-12-03"},{"updated":"2026-12-04","asof":"2026-12-01"},
                     {"updated":"2026-12-01","asof":"2026-12-02"}):
            p=self.write("KR",data)
            self.assertEqual(inspect(p,NOW.date(),14)["status"],"DATE_UNVERIFIED")
    def test_invalid_json_and_duplicate_keys(self):
        p=self.write("KR",{})
        for raw in ("broken",'{"updated":"2026-12-01","updated":"2026-12-03"}'):
            p.write_text(raw)
            self.assertEqual(inspect(p,NOW.date(),14)["status"],"RECORD_INVALID")
    def test_policy_bound(self):
        for size in (0,9,True):
            with self.assertRaises(ValueError): build(self.root,NOW,batch_size=size)

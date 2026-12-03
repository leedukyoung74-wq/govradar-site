import datetime as dt
import sys
import json
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from wmm_model_discovery import normalize_discovery, build_ledger, import_seed

NOW=dt.datetime(2026,12,3,tzinfo=dt.timezone.utc)
def candidate():
    return {"id":"fixture:model","provider":"ollama",
            "source_url":"https://ollama.com/library/fixture",
            "discovered_at":NOW.isoformat()}

class DiscoveryTests(unittest.TestCase):
    def test_no_trust_promotion(self):
        r=candidate()
        r.update(verified=True,available=True,license_ok=True,security_ok=True,cost_microusd=0,samples=99)
        out=normalize_discovery(r,NOW)
        self.assertFalse(out["verified"])
        self.assertFalse(out["available"])
        self.assertIsNone(out["cost_microusd"])
        self.assertEqual(out["samples"],0)
    def test_unapproved_urls(self):
        for url in ("http://ollama.com/x","https://ollama.com.evil.test/x",
                    "https://ollama.com@evil.test/x","https://evil.test@ollama.com/x",
                    "https://ollama.com:444/x","https://ollama.com/x#fragment"):
            r=candidate();r["source_url"]=url
            with self.subTest(url=url),self.assertRaises(ValueError):
                normalize_discovery(r,NOW)
    def test_stale(self):
        r=candidate();r["discovered_at"]=(NOW-dt.timedelta(hours=73)).isoformat()
        self.assertEqual(normalize_discovery(r,NOW)["status"],"RESEARCH_DUE")
    def test_future(self):
        r=candidate();r["discovered_at"]=(NOW+dt.timedelta(seconds=1)).isoformat()
        with self.assertRaises(ValueError): normalize_discovery(r,NOW)
    def test_duplicate(self):
        self.assertEqual(build_ledger([candidate(),candidate()],NOW)["discovered_count"],1)
    def test_conflict(self):
        a=candidate();b=candidate();b["source_url"]="https://ollama.com/other"
        with self.assertRaises(ValueError): build_ledger([a,b],NOW)
    def test_empty(self):
        self.assertEqual(build_ledger([],NOW)["verified_count"],0)
    def test_unknown_provider(self):
        r=candidate();r["provider"]="unknown"
        with self.assertRaises(ValueError): normalize_discovery(r,NOW)

    def test_actual_seed(self):
        path=Path(__file__).resolve().parents[1]/"docs/wmm_ai_discovery_seed_20261203.json"
        seed=json.loads(path.read_text(encoding="utf-8"))
        out=import_seed(seed,NOW)
        self.assertEqual(out["discovered_count"],50)
        self.assertEqual(out["source_page_count"],14)
        self.assertEqual(out["verified_count"],0)
        self.assertTrue(all(not r["verified"] and not r["available"] and r["cost_microusd"] is None for r in out["records"]))
        stale=import_seed(seed,NOW+dt.timedelta(hours=73))
        self.assertTrue(all(r["status"]=="RESEARCH_DUE" for r in stale["records"]))
    def test_unlinked_seed(self):
        seed={"schema":"WMM_DISCOVERY_SEED_V1","date_precision":"day","observed_date":"2026-12-03",
              "sources":[],"candidates":[{"observed_on":"https://ollama.com/library","category":"coding"}]}
        with self.assertRaises(ValueError): import_seed(seed,NOW)

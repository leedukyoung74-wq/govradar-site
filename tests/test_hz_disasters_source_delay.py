"""Source-specific disaster freshness must survive a global checked heartbeat.

Offline synthetic fixtures only; no HTTP, no keys, no published data changes.
"""
import datetime as dt
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
PY = ROOT / "tools" / "hz_disasters.py"
KST = dt.timezone(dt.timedelta(hours=9))
TODAY = dt.datetime.now(KST).date().isoformat()

def audit(eonet_ok, include_eonet=True, eonet_last_ok="2026-12-01T22:53"):
    with tempfile.TemporaryDirectory() as tmp:
        work = pathlib.Path(tmp)
        source = {
            "checked": "2026-12-02T14:46",
            "sources": {
                x: {"ok": True, "last_ok": "2026-12-02T14:46", "n": 1}
                for x in ("usgs", "gdacs", "who", "cneos")
            },
            "items": {
                "usgs": [{"k": "quake", "t": "M5.9 Synthetic Event, Alaska", "date": TODAY, "src": "USGS", "url": "https://example.org/usgs"}],
                "eonet": [{"k": "wildfire", "t": "Wildfire Synthetic, Arizona", "date": TODAY, "src": "NASA EONET", "url": "https://example.org/eonet"}],
            },
        }
        if include_eonet:
            source["sources"]["eonet"] = {"ok": eonet_ok, "last_ok": eonet_last_ok, "n": 1}
        (work / "official.json").write_text(json.dumps(source), encoding="utf-8")
        (work / "hazards.json").write_text(json.dumps({"updated":"2026-11-29T10:00+09:00",
                                                      "summary_ko":"fixture", "disasters":[]}),encoding="utf-8")
        run = subprocess.run([sys.executable, str(PY), str(work)], cwd=ROOT,
                             capture_output=True,text=True,timeout=20)
        if run.returncode:
            raise AssertionError("Offline hazard test failed: " + run.stderr[-250:])
        return json.loads((work / "hazards.json").read_text(encoding="utf-8"))

class DisasterSourceFreshness(unittest.TestCase):
    def test_failed_eonet_retained_item_is_explicitly_labeled_delayed(self):
        doc=audit(False)
        row=next(x for x in doc["disasters"] if x["src"]=="NASA EONET")
        self.assertTrue(row["source_delayed"])
        self.assertEqual(row["source_last_ok"],"2026-12-01T22:53")
        self.assertIn("자료 갱신 지연",row["ko"])
        self.assertIn("update delayed",row["en"])
        self.assertEqual(doc["disasters_source_health"]["eonet"]["status"],"DELAYED")
        self.assertIn("eonet",doc["disasters_degraded_sources"])
        self.assertEqual(doc["disasters_checked"],"2026-12-02T14:46")

    def test_successful_source_has_no_false_delayed_label(self):
        doc=audit(True,eonet_last_ok="2026-12-02T14:46")
        row=next(x for x in doc["disasters"] if x["src"]=="NASA EONET")
        self.assertFalse(row["source_delayed"])
        self.assertNotIn("자료 갱신 지연",row["ko"])
        self.assertNotIn("eonet",doc["disasters_degraded_sources"])
        self.assertEqual(doc["disasters_source_health"]["eonet"]["status"],"PASS")

    def test_missing_source_status_fails_closed_not_falsely_fresh(self):
        doc=audit(False,include_eonet=False)
        row=next(x for x in doc["disasters"] if x["src"]=="NASA EONET")
        self.assertTrue(row["source_delayed"])
        self.assertEqual(row["source_last_ok"],"")
        self.assertIn("기록 없음",row["ko"])
        self.assertEqual(doc["disasters_source_health"]["eonet"]["status"],"DELAYED")

    def test_other_healthy_source_remains_clean_when_eonet_fails(self):
        doc=audit(False)
        good=next(x for x in doc["disasters"] if x["src"]=="USGS")
        self.assertFalse(good["source_delayed"])
        self.assertNotIn("update delayed",good["en"])

    def test_swpc_silent_provider_is_reported_when_status_missing(self):
        doc=audit(False)
        self.assertEqual(doc["disasters_source_health"]["swpc"]["status"], "DELAYED")
        self.assertIn("swpc", doc["disasters_degraded_sources"])

if __name__=="__main__":
    unittest.main()

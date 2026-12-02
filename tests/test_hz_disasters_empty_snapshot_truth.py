"""No previously published disaster card may survive an empty eligible official snapshot.
Synthetic local files only. No network, real data writes, or release permissions.
"""
import datetime as dt
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "tools" / "hz_disasters.py"
KST = dt.timezone(dt.timedelta(hours=9))
TODAY = dt.datetime.now(KST).date()
SOURCES = ("usgs", "gdacs", "eonet", "who", "cneos", "swpc")
CHECKED = dt.datetime.now(KST).strftime("%Y-%m-%dT%H:%M")


def build(healthy=True, rows=None, old_disasters=None):
    with tempfile.TemporaryDirectory() as td:
        hz = Path(td)
        feed = {
            "checked": CHECKED,
            "sources": {
                name: {"ok": healthy if name == "eonet" else True,
                       "last_ok": CHECKED if name != "eonet" or healthy else "2026-12-01T22:53",
                       "n": 0}
                for name in SOURCES
            },
            "items": rows if rows is not None else {},
        }
        prior = {
            "updated": "2026-11-28T12:00+09:00",
            "summary_ko": "Unchanged editorial summary",
            "disasters": old_disasters if old_disasters is not None else [{
                "kind": "fire", "src": "NASA EONET", "date": "11-15",
                "ko": "Outdated event card", "en": "Outdated event card"
            }]
        }
        (hz / "official.json").write_text(json.dumps(feed), encoding="utf-8")
        (hz / "hazards.json").write_text(json.dumps(prior), encoding="utf-8")
        run = subprocess.run(
            [sys.executable, str(RUNNER), str(hz)], cwd=ROOT,
            capture_output=True, text=True, timeout=30,
        )
        if run.returncode:
            raise AssertionError(run.stderr[-1500:])
        return json.loads((hz / "hazards.json").read_text(encoding="utf-8"))


class EmptySnapshotTruthTests(unittest.TestCase):
    def test_successful_zero_event_snapshot_clears_previous_card(self):
        result = build(healthy=True)
        self.assertEqual(result["disasters"], [])
        self.assertEqual(result["disasters_empty_reason"], "NO_ELIGIBLE_EVENTS_IN_SNAPSHOT")
        self.assertEqual(result["disasters_degraded_sources"], [])
        self.assertFalse(result["disasters_incomplete"])
        self.assertEqual(result["checked"], CHECKED)
        self.assertEqual(result["disasters_checked"], CHECKED)
        self.assertEqual(result["editorial_updated"], "2026-11-28T12:00+09:00")
        self.assertEqual(result["summary_ko"], "Unchanged editorial summary")

    def test_failed_eonet_zero_eligible_rows_clears_card_but_not_error(self):
        result = build(healthy=False)
        self.assertEqual(result["disasters"], [])
        self.assertTrue(result["disasters_incomplete"])
        self.assertEqual(result["disasters_degraded_sources"], ["eonet"])
        self.assertEqual(result["disasters_source_health"]["eonet"]["status"], "DELAYED")
        self.assertEqual(result["disasters_empty_reason"], "DEGRADED_NO_ELIGIBLE_EVENTS_IN_SNAPSHOT")

    def test_expired_official_event_is_not_mistaken_for_new_event(self):
        old = (TODAY - dt.timedelta(days=21)).isoformat()
        result = build(rows={
            "usgs": [{"k": "quake", "t": "Outdated old test event", "date": old,
                      "src": "USGS", "url": "https://example.org/test"}]
        })
        self.assertEqual(result["disasters"], [])
        self.assertEqual(result["disasters_empty_reason"], "NO_ELIGIBLE_EVENTS_IN_SNAPSHOT")

    def test_eligible_event_remains_visible_without_empty_reason(self):
        result = build(rows={
            "usgs": [{"k": "quake", "t": "Synthetic event",
                      "date": TODAY.isoformat(), "src": "USGS",
                      "url": "https://example.org/test"}]
        })
        self.assertEqual(len(result["disasters"]), 1)
        self.assertEqual(result["disasters"][0]["src"], "USGS")
        self.assertNotIn("disasters_empty_reason", result)
        self.assertFalse(result["disasters_incomplete"])

    def test_failed_eonet_eligible_last_good_rows_stay_labeled_delayed(self):
        result = build(healthy=False, rows={
            "eonet": [{"k": "wildfire", "t": "Synthetic last good wildfire",
                       "date": TODAY.isoformat(), "src": "NASA EONET",
                       "url": "https://example.org/test"}]
        })
        self.assertEqual(len(result["disasters"]), 1)
        self.assertTrue(result["disasters"][0]["source_delayed"])
        self.assertIn("자료 갱신 지연", result["disasters"][0]["ko"])
        self.assertTrue(result["disasters_incomplete"])
        self.assertNotIn("disasters_empty_reason", result)


if __name__ == "__main__":
    unittest.main()

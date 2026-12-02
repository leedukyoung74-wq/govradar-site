"""USGS ComCat tsunami flag is NOT a current tsunami warning.
Official definition: https://earthquake.usgs.gov/data/comcat/data-eventterms.php#tsunami
No network, credentials, production files or agency calls.
"""
import datetime as dt
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import feed_official as daily
import wmm_fast_usgs_publish as fast

KST = dt.timezone(dt.timedelta(hours=9))
TODAY = dt.datetime.now(KST).date().isoformat()
EVENT_TIME = int(dt.datetime.now(dt.timezone.utc).timestamp() * 1000)
PY_HAZARDS = ROOT / "tools" / "hz_disasters.py"


def feature(mag, tsunami, suffix):
    return {
        "properties": {
            "mag": mag, "tsunami": tsunami,
            "time": EVENT_TIME, "place": "Synthetic offshore " + suffix,
            "url": "https://earthquake.usgs.gov/earthquakes/eventpage/" + suffix,
            "alert": None
        },
        "geometry": {"coordinates": [-152, 58, 12]}
    }


def summarize(items):
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        sources = {
            name: {"ok": True, "last_ok": "2026-12-02T14:46", "n": 0}
            for name in ("usgs", "gdacs", "eonet", "who", "cneos", "swpc")
        }
        official = {"checked": "2026-12-02T14:46", "sources": sources,
                    "items": items}
        prior = {"updated": "2026-11-30T12:00+09:00",
                 "summary_ko": "Keep editorial", "disasters": []}
        (root / "official.json").write_text(json.dumps(official), encoding="utf-8")
        (root / "hazards.json").write_text(json.dumps(prior), encoding="utf-8")
        subprocess.run([sys.executable, str(PY_HAZARDS), str(root)],
                       capture_output=True, text=True, check=True,
                       cwd=ROOT, timeout=30)
        return json.loads((root / "hazards.json").read_text(encoding="utf-8"))


class TsunamiFlagTruthTests(unittest.TestCase):
    def test_daily_usgs_flag_is_quake_not_warning(self):
        data = {"features": [feature(5.2, 1, "ak-synthetic"),
                             feature(6.2, 0, "us-synthetic"),
                             feature(4.9, 0, "low-synthetic")]}
        with patch.object(daily, "get", return_value=json.dumps(data).encode()):
            rows = daily.usgs()
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(row["k"] == "quake" for row in rows))
        tagged = next(row for row in rows if row["tsu_flag_review"])
        self.assertTrue(tagged["t"].startswith("M5.2 "))
        self.assertEqual(tagged["src"], "USGS")
        self.assertNotIn("warning", tagged)

    def test_fast_and_daily_agree_on_sub55_review_flag(self):
        raw = {"features": [feature(5.2, 1, "sub55-oceanic"),
                            feature(5.2, 0, "sub55-normal")]}
        with patch.object(daily, "get", return_value=json.dumps(raw).encode()):
            day_rows = daily.usgs()
        fast_rows = fast.quake_rows(raw)
        self.assertEqual(len(day_rows), 1)
        self.assertEqual(len(fast_rows), 1)
        self.assertEqual(day_rows[0]["k"], fast_rows[0]["k"])
        self.assertTrue(day_rows[0]["tsu_flag_review"])
        self.assertTrue(fast_rows[0]["tsu_flag_review"])
        self.assertEqual(day_rows[0]["url"], fast_rows[0]["url"])

    def test_legacy_tsunami_k_is_demoted_without_dropping_event(self):
        legacy = {"k": "tsunami", "src": "USGS", "date": TODAY,
                  "t": "M5.2 Synthetic Alaska",
                  "url": "https://earthquake.usgs.gov/earthquakes/eventpage/synthetic"}
        result = summarize({"usgs": [legacy]})
        self.assertEqual(len(result["disasters"]), 1)
        item = result["disasters"][0]
        self.assertEqual(item["kind"], "quake")
        self.assertTrue(item["tsu_flag_review"])
        self.assertIn("플래그는 경보가 아님", item["ko"])
        self.assertIn("not an active tsunami warning", item["en"])
        self.assertEqual(item["tsunami_warning_source"], "https://www.tsunami.gov/")
        self.assertEqual(item["url"], legacy["url"])

    def test_fast_style_flagged_quake_has_no_warning_classification(self):
        data = {"k": "quake", "src": "USGS", "date": TODAY,
                "t": "M7.4 Synthetic Alaska", "tsu_flag_review": True}
        item = summarize({"usgs": [data]})["disasters"][0]
        self.assertEqual(item["kind"], "quake")
        self.assertTrue(item["tsu_flag_review"])
        self.assertIn("official alerts", item["en"])

    def test_real_gdacs_tsunami_alert_remains_distinct(self):
        data = {"k": "tsunami", "src": "GDACS", "date": TODAY,
                "t": "Synthetic GDACS TS alert"}
        item = summarize({"gdacs": [data]})["disasters"][0]
        self.assertEqual(item["kind"], "tsunami")
        self.assertFalse(item["tsu_flag_review"])
        self.assertNotIn("USGS", item["en"])

    def test_unflagged_usgs_quake_does_not_claim_warning_or_flag(self):
        data = {"k": "quake", "src": "USGS", "date": TODAY,
                "t": "M6.2 Synthetic inland event", "tsu_flag_review": False}
        item = summarize({"usgs": [data]})["disasters"][0]
        self.assertEqual(item["kind"], "quake")
        self.assertFalse(item["tsu_flag_review"])
        self.assertNotIn("tsunami warning", item["en"])
        self.assertEqual(item["tsunami_warning_source"], "")


if __name__ == "__main__":
    unittest.main()

"""P0 read-only regression: required upstream inputs cannot fake a fresh home feed."""
import datetime as dt
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import feed_today as F

NOW = dt.datetime(2026, 12, 1, 14, 0, tzinfo=dt.timezone.utc)


class TodayInputGate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for p in ("feeds", "hz"):
            (self.root / p).mkdir()
        self.write("feeds/tenders.json", {"updated":"2026-12-01T13:48Z",
            "count":1, "items":[{"iso":"US","deadline":"2026-12-10"}]})
        self.write("feeds/sources_status.json", {"World Bank":
            {"state":"SUCCESS","last_success":"2026-12-01T13:48Z"}})
        self.write("hz/official.json", {"checked":"2026-12-01T22:53",
            "sources":{"usgs":{"ok":True,"last_ok":"2026-12-01T22:53"}},
            "items":{"usgs":[]}})

    def write(self, p, data):
        (self.root / p).write_text(json.dumps(data), encoding="utf8")

    def valid(self):
        return F.validate_required_snapshots(str(self.root), NOW)

    def test_current_valid_snapshots_pass(self):
        self.assertEqual(self.valid()["status"], "REQUIRED_INPUTS_OK")

    def test_missing_tenders_blocks(self):
        (self.root / "feeds/tenders.json").unlink()
        with self.assertRaises(FileNotFoundError):
            self.valid()

    def test_corrupted_tenders_blocks(self):
        (self.root / "feeds/tenders.json").write_text("{bad json", encoding="utf8")
        with self.assertRaises(json.JSONDecodeError):
            self.valid()

    def test_mismatched_tender_count_blocks(self):
        self.write("feeds/tenders.json", {"updated":"2026-12-01T13:48Z",
            "count":2,"items":[{}]})
        with self.assertRaisesRegex(ValueError, "count_mismatch"):
            self.valid()

    def test_stale_or_future_tenders_block(self):
        for stamp in ("2026-11-29T00:00Z", "2026-12-01T14:10Z", "bad"):
            with self.subTest(stamp=stamp):
                self.write("feeds/tenders.json", {"updated":stamp,"count":0,"items":[]})
                with self.assertRaisesRegex(ValueError, "tenders_missing_or_stale"):
                    self.valid()

    def test_only_archival_provider_cannot_prove_live_tenders(self):
        self.write("feeds/sources_status.json", {"DAPA (Korea)":
            {"state":"SUCCESS","last_success":"2026-12-01T13:48Z"}})
        with self.assertRaisesRegex(ValueError, "no_recent_successful_live_tender_source"):
            self.valid()

    def test_all_official_sources_failed_blocks_zero_alerts(self):
        self.write("hz/official.json", {"checked":"2026-12-01T22:53",
            "sources":{"usgs":{"ok":False,"last_ok":"2026-12-01T22:53"}},
            "items":{"usgs":[]}})
        with self.assertRaisesRegex(ValueError, "no_recent_successful_official_source"):
            self.valid()

    def test_official_stale_or_broken_blocks(self):
        for stamp in ("2026-11-29T10:00","2026-12-01T23:10","bad"):
            with self.subTest(stamp=stamp):
                self.write("hz/official.json", {"checked":stamp,
                    "sources":{"usgs":{"ok":True,"last_ok":"2026-12-01T22:53"}},
                    "items":{"usgs":[]}})
                with self.assertRaisesRegex(ValueError, "official_snapshot_missing_or_stale"):
                    self.valid()

    def test_missing_required_source_does_not_overwrite_last_good_file(self):
        target = self.root / "feeds/today.json"
        target.write_text('{"updated":"older","n":{"open":7}}', encoding="utf8")
        (self.root / "feeds/tenders.json").unlink()
        result = subprocess.run([sys.executable, str(ROOT / "tools/feed_today.py"),
            str(self.root)], text=True, capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("HOME_PUBLISH_BLOCKED", result.stderr)
        self.assertEqual(json.loads(target.read_text(encoding="utf8"))["n"]["open"], 7)


if __name__ == "__main__":
    unittest.main()

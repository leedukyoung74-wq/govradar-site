"""Offline NASA EONET transient-5xx recovery; network calls are mocked."""
import importlib.util
import json
from pathlib import Path
import urllib.error
import unittest
from unittest.mock import patch

FILE = Path(__file__).resolve().parents[1] / "tools" / "feed_official.py"
spec = importlib.util.spec_from_file_location("feed_official_eonet_review", FILE)
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)

DATA = {"events": [{
    "categories": [{"id": "wildfires"}],
    "geometry": [{"date": "2026-12-02T03:00:00Z", "type": "Point", "coordinates": [100, 20]}],
    "sources": [{"url": "https://example.org/event/1"}],
    "title": "Offline synthetic fixture"
}]}

def http(code):
    return urllib.error.HTTPError("https://eonet.gsfc.nasa.gov/api/v3/events",
                                  code, "fixture", None, None)

class EonetRetryTests(unittest.TestCase):
    def test_one_http_500_then_success(self):
        with patch.object(M, "get", side_effect=[http(500), json.dumps(DATA).encode()]) as get, \
             patch.object(M.time, "sleep") as sleep:
            rows = M.eonet()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["k"], "wildfire")
        self.assertEqual(get.call_count, 2)
        sleep.assert_called_once_with(1)

    def test_persistent_5xx_stays_failure_not_fresh_success(self):
        with patch.object(M, "get", side_effect=[http(503)] * 3) as get, \
             patch.object(M.time, "sleep") as sleep:
            with self.assertRaises(urllib.error.HTTPError):
                M.eonet()
        self.assertEqual(get.call_count, 3)
        self.assertEqual(sleep.call_count, 2)

    def test_http_403_is_not_retried(self):
        with patch.object(M, "get", side_effect=http(403)) as get, \
             patch.object(M.time, "sleep") as sleep:
            with self.assertRaises(urllib.error.HTTPError):
                M.eonet()
        self.assertEqual(get.call_count, 1)
        sleep.assert_not_called()

    def test_invalid_schema_is_not_retried(self):
        with patch.object(M, "get", return_value=b'{}') as get, \
             patch.object(M.time, "sleep") as sleep:
            with self.assertRaises(KeyError):
                M.eonet()
        self.assertEqual(get.call_count, 1)
        sleep.assert_not_called()

    def test_json_error_is_not_retried(self):
        with patch.object(M, "get", return_value=b'not json') as get, \
             patch.object(M.time, "sleep") as sleep:
            with self.assertRaises(ValueError):
                M.eonet()
        self.assertEqual(get.call_count, 1)
        sleep.assert_not_called()

    def test_provider_failure_records_http_code_but_keeps_last_verified_items(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "official.json"
            old_item = {"k": "wildfire", "t": "Previously verified item"}
            dest.write_text(json.dumps({
                "sources": {"eonet": {"ok": True, "last_ok": "2026-12-01T22:53", "n": 1}},
                "items": {"eonet": [old_item]}
            }), encoding="utf-8")
            with patch.object(M, "OUT", str(dest)), \\
                 patch.object(M, "usgs", return_value=[]), \\
                 patch.object(M, "gdacs", return_value=[]), \\
                 patch.object(M, "eonet", side_effect=http(503)), \\
                 patch.object(M, "who", return_value=[]), \\
                 patch.object(M, "cneos", return_value=[]), \\
                 patch.object(M, "swpc", return_value={}):
                M.main()
            saved = json.loads(dest.read_text(encoding="utf-8"))
            self.assertFalse(saved["sources"]["eonet"]["ok"])
            self.assertEqual(saved["sources"]["eonet"]["err"], "HTTPError")
            self.assertEqual(saved["sources"]["eonet"]["http_status"], 503)
            self.assertEqual(saved["sources"]["eonet"]["last_ok"], "2026-12-01T22:53")
            self.assertEqual(saved["items"]["eonet"], [old_item])

if __name__ == "__main__":
    unittest.main()

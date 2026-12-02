"""NASA EONET bounded retry and honest provider-health regression (offline only)."""
import json
import pathlib
import sys
import tempfile
import unittest
import urllib.error
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import feed_official as F


def http_error(code, retry_after=None):
    headers = {} if retry_after is None else {"Retry-After": retry_after}
    return urllib.error.HTTPError(
        "https://eonet.gsfc.nasa.gov/api/v3/events", code, "synthetic error", headers, None
    )


class EONETBoundedRetryTests(unittest.TestCase):
    def test_429_short_retry_after_then_success(self):
        with patch.object(F, "get", side_effect=[http_error(429, "1"), b'{"events":[]}']) as got:
            with patch.object(F.time, "sleep") as sleep:
                self.assertEqual(F.eonet(), [])
        self.assertEqual(got.call_count, 2)
        sleep.assert_called_once_with(1)

    def test_429_long_retry_after_is_not_retried(self):
        with patch.object(F, "get", side_effect=http_error(429, "30")) as got:
            with patch.object(F.time, "sleep") as sleep:
                with self.assertRaises(urllib.error.HTTPError):
                    F.eonet()
        got.assert_called_once()
        sleep.assert_not_called()

    def test_429_without_retry_after_does_not_retry(self):
        with patch.object(F, "get", side_effect=http_error(429)) as got:
            with patch.object(F.time, "sleep") as sleep:
                with self.assertRaises(urllib.error.HTTPError):
                    F.eonet()
        got.assert_called_once()
        sleep.assert_not_called()

    def test_503_bounded_retry_then_success(self):
        with patch.object(F, "get", side_effect=[http_error(503), http_error(503), b'{"events":[]}']) as got:
            with patch.object(F.time, "sleep") as sleep:
                self.assertEqual(F.eonet(), [])
        self.assertEqual(got.call_count, 3)
        self.assertEqual([x.args[0] for x in sleep.call_args_list], [1, 2])

    def test_503_three_failures_then_stop(self):
        with patch.object(F, "get", side_effect=http_error(503)) as got:
            with patch.object(F.time, "sleep") as sleep:
                with self.assertRaises(urllib.error.HTTPError):
                    F.eonet()
        self.assertEqual(got.call_count, 3)
        self.assertEqual([x.args[0] for x in sleep.call_args_list], [1, 2])

    def test_429_total_delay_budget_is_respected(self):
        with patch.object(F, "get", side_effect=http_error(429, "2")) as got:
            with patch.object(F.time, "sleep") as sleep:
                with self.assertRaises(urllib.error.HTTPError):
                    F.eonet()
        self.assertEqual(got.call_count, 2)
        sleep.assert_called_once_with(2)

    def test_403_fails_without_retry(self):
        with patch.object(F, "get", side_effect=http_error(403)) as got:
            with patch.object(F.time, "sleep") as sleep:
                with self.assertRaises(urllib.error.HTTPError):
                    F.eonet()
        got.assert_called_once()
        sleep.assert_not_called()

    def test_bad_schema_does_not_retry(self):
        with patch.object(F, "get", return_value=b'{"events_missing":[]}') as got:
            with self.assertRaises(KeyError):
                F.eonet()
        got.assert_called_once()


class IndependentProviderHealthTests(unittest.TestCase):
    def test_eonet_http_failure_preserves_last_good_without_faking_freshness(self):
        with tempfile.TemporaryDirectory() as temp:
            filename = pathlib.Path(temp) / "official.json"
            prev_items = [{"k": "wildfire", "t": "previous source item"}]
            filename.write_text(json.dumps({
                "sources": {"eonet": {"ok": True, "last_ok": "2026-12-01T22:53", "n": 1}},
                "items": {"eonet": prev_items},
                "usgs_fast_checked": "2026-12-02T14:40"
            }))
            with patch.object(F, "OUT", str(filename)):
                with patch.object(F, "usgs", return_value=[{"k": "quake"}]), \
                     patch.object(F, "gdacs", return_value=[]), \
                     patch.object(F, "eonet", side_effect=http_error(429, "60")), \
                     patch.object(F, "who", return_value=[]), \
                     patch.object(F, "cneos", return_value=[]), \
                     patch.object(F, "swpc", return_value={"r": "R0"}):
                    F.main()
            result = json.loads(filename.read_text())
        eonet = result["sources"]["eonet"]
        self.assertFalse(eonet["ok"])
        self.assertEqual(eonet["http_status"], 429)
        self.assertEqual(eonet["err"], "HTTPError")
        self.assertEqual(eonet["last_ok"], "2026-12-01T22:53")
        self.assertEqual(result["items"]["eonet"], prev_items)
        self.assertEqual(result["usgs_fast_checked"], "2026-12-02T14:40")
        self.assertTrue(all(result["sources"][source]["ok"] for source in ("usgs", "gdacs", "who", "cneos", "swpc")))

    def test_success_clears_old_source_failure_code(self):
        with tempfile.TemporaryDirectory() as temp:
            filename = pathlib.Path(temp) / "official.json"
            filename.write_text(json.dumps({
                "sources": {"eonet": {"ok": False, "last_ok": "2026-12-01T22:53", "http_status": 429}},
                "items": {"eonet": [{"k": "wildfire", "t": "old"}]},
            }))
            with patch.object(F, "OUT", str(filename)):
                with patch.object(F, "usgs", return_value=[]), \
                     patch.object(F, "gdacs", return_value=[]), \
                     patch.object(F, "eonet", return_value=[]), \
                     patch.object(F, "who", return_value=[]), \
                     patch.object(F, "cneos", return_value=[]), \
                     patch.object(F, "swpc", return_value={"r": "R0"}):
                    F.main()
            result = json.loads(filename.read_text())
        self.assertTrue(result["sources"]["eonet"]["ok"])
        self.assertNotIn("http_status", result["sources"]["eonet"])
        self.assertEqual(result["items"]["eonet"], [])


if __name__ == "__main__":
    unittest.main()

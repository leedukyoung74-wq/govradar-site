"""Build-time 'today' counters must not lie when JS is disabled or slow."""
import datetime as dt
import pathlib
import sys
import unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import pages3 as P3


def utc(timestamp):
    return dt.datetime.fromisoformat(timestamp.replace("Z", "+00:00"))


class StaticTodayFreshnessTests(unittest.TestCase):
    stamp = "2026-12-02T05:46Z"

    def test_snapshot_is_current_while_same_day_in_kst(self):
        self.assertTrue(P3._static_today_is_current(self.stamp, utc("2026-12-02T14:59:59Z")))

    def test_midnight_kst_expires_static_today_numbers(self):
        self.assertFalse(P3._static_today_is_current(self.stamp, utc("2026-12-02T15:00:00Z")))

    def test_future_and_invalid_timestamps_fail_closed(self):
        for stamp in (None, "", "bad", "2026-12-02T15:00", "2026-02-31T08:00Z",
                      "2026-12-02T15:06Z"):
            with self.subTest(stamp=stamp):
                self.assertFalse(P3._static_today_is_current(stamp, utc("2026-12-02T15:00:00Z")))

    def test_stale_static_html_labels_are_blank_and_date_remains_visible(self):
        old = {"new": 119, "urgent": 228, "open": 1062, "alerts": 8}
        with patch.object(P3, "_today_n", return_value=(old, self.stamp)):
            with patch.object(P3, "_static_today_is_current", return_value=False):
                for lang in ("ko", "en", "es", "fr", "ar", "vi", "id"):
                    with self.subTest(lang=lang):
                        html = P3.today_band(lang)
                        self.assertIn('<b id="td-new">–</b>', html)
                        self.assertIn('<b id="td-urg">–</b>', html)
                        self.assertIn('<b id="td-open">1,062</b>', html)
                        self.assertIn('id="td-up"', html)
                        self.assertIn("2026-12-02 05:46 UTC", html)
                        self.assertIn(P3.TD[lang][13], html)
                        explanation = html.split('id="td-up">', 1)[1].split("</p>", 1)[0]
                        self.assertTrue(len(explanation) > len("2026-12-02 05:46 UTC") + 15)
                        self.assertIn(" · ", explanation)

    def test_same_day_static_html_preserves_fresh_counters(self):
        old = {"new": 119, "urgent": 228}
        with patch.object(P3, "_today_n", return_value=(old, self.stamp)):
            with patch.object(P3, "_static_today_is_current", return_value=True):
                html = P3.today_band("ko")
        self.assertIn('<b id="td-new">119</b>', html)
        self.assertIn('<b id="td-urg">228</b>', html)


if __name__ == "__main__":
    unittest.main()

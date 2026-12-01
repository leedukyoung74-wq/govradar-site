"""Offline regression: capped carry checks must rotate across notices."""
import datetime as dt
import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import feed_tenders as FT

class TenderVerificationRotation(unittest.TestCase):
    def test_rotation_preserves_last_real_verification(self):
        source = "UK Contracts Finder"
        prior = "2026-11-30T04:00Z"
        prev = {str(i): {"source": source, "sid": str(i), "url": str(i),
                         "title": "Tender " + str(i), "last_verified_at": prior}
                for i in range(3)}
        calls = []
        def lookup(item):
            calls.append(item["sid"])
            return None
        with patch("deadline.is_open", return_value=True):
            now = dt.datetime(2026, 12, 1, 4, tzinfo=dt.timezone.utc)
            for hour in range(3):
                instant = now + dt.timedelta(hours=hour)
                stamp = instant.strftime("%Y-%m-%dT%H:%MZ")
                rows, counts = FT.carry(source, [], "SUCCESS", prev, instant,
                                        stamp, lookup, [1])
                self.assertEqual(counts["verify_lookups"], 1)
                self.assertEqual(len(rows), 3)
                self.assertTrue(all(x["stale"] and x["verify"] == "partial" for x in rows))
                self.assertTrue(all(x["last_verified_at"] == prior for x in rows))
                prev = {x["url"]: x for x in rows}
        self.assertEqual(calls, ["0", "1", "2"])

    def test_malformed_attempt_does_not_hide_older_notice(self):
        self.assertLess(
            FT.verification_order({"sid": "2", "last_verify_attempt_at": "invalid"}),
            FT.verification_order({"sid": "1", "last_verified_at": "2026-12-01T04:00Z"}),
        )

if __name__ == "__main__":
    unittest.main()

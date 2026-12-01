"""A failed or empty search must not overwrite official by-ID results."""
import datetime as dt
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from contextlib import ExitStack
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import feed_tenders as FT
import feed_more as FM
import verify_samples as VS


class EmptySearchCarry(unittest.TestCase):
    def test_main_preserves_verified_cancelled_and_attempt_results(self):
        now = dt.datetime.now(dt.timezone.utc)
        deadline = (now + dt.timedelta(days=2)).replace(microsecond=0).isoformat()
        earlier = (now - dt.timedelta(hours=2)).strftime("%Y-%m-%dT%H:%MZ")
        rows = []
        for sid in ("active", "cancelled", "unknown"):
            rows.append({"source": "UK Contracts Finder", "iso": "GB",
                         "sid": sid, "url": "https://example.org/" + sid,
                         "title": "Tender " + sid, "buyer": "Fixture",
                         "deadline": deadline[:10], "deadline_at": deadline,
                         "added": now.date().isoformat(),
                         "last_verified_at": earlier, "urgent": True})
        stats = {}
        def stat(name):
            return stats.setdefault(name, {"requests": 1, "failed": 0,
                                           "raw": 0, "notes": []})
        def lookup(x):
            if x["sid"] == "unknown":
                return None
            return {"ok": True, "title": x["title"],
                    "status": "ACTIVE" if x["sid"] == "active" else "CANCELLED",
                    "deadline_at": deadline, "timed": True}
        def empty(name):
            def run():
                return []
            run.__name__ = name
            return run
        with tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
            out = Path(directory) / "tenders.json"
            out.write_text(json.dumps({"items": rows}), encoding="utf8")
            stack.enter_context(patch.object(FT, "OUT", str(out)))
            stack.enter_context(patch.object(FT, "worldbank", empty("worldbank")))
            for name in ("ted", "uk", "ukcf", "prozorro", "dapa", "sam"):
                stack.enter_context(patch.object(FM, name, empty(name)))
            stack.enter_context(patch.object(FM, "stat", stat))
            stack.enter_context(patch.object(VS, "official_record", lookup))
            FT.main()
            result = {x["sid"]: x for x in json.loads(out.read_text(encoding="utf8"))["items"]}
            self.assertEqual(set(result), {"active", "unknown"})
            self.assertEqual(result["active"]["verify"], "full")
            self.assertFalse(result["active"].get("stale", False))
            self.assertNotEqual(result["active"]["last_verified_at"], earlier)
            self.assertEqual(result["unknown"]["verify"], "partial")
            self.assertTrue(result["unknown"]["stale"])
            self.assertFalse(result["unknown"]["urgent"])
            self.assertEqual(result["unknown"]["last_verified_at"], earlier)
            self.assertTrue(result["unknown"]["last_verify_attempt_at"])
            st = json.loads((Path(directory) / "sources_status.json").read_text(encoding="utf8"))
            self.assertEqual(st["UK Contracts Finder"]["dropped_cancelled"], 1)
            self.assertEqual(st["UK Contracts Finder"]["carried_verified"], 1)
            self.assertEqual(st["UK Contracts Finder"]["carried_stale"], 1)
            self.assertEqual(st["UK Contracts Finder"]["kept"], 2)
            # Exercise the same collector with a small cap; no large fixtures/network.
            with patch.object(FT, "PUBLISH_CAP", 1):
                FT.main()
            capped = json.loads(out.read_text(encoding="utf8"))
            self.assertEqual(capped["count"], len(capped["items"]))
            self.assertEqual(capped["count"], 1)
            self.assertEqual(capped["eligible_count"], 2)
            self.assertEqual(capped["omitted_by_publish_cap"], 1)
            st = json.loads((Path(directory) / "sources_status.json").read_text(encoding="utf8"))
            self.assertEqual(st["UK Contracts Finder"]["published"], 1)
            self.assertEqual(st["UK Contracts Finder"]["omitted_by_publish_cap"], 1)


if __name__ == "__main__":
    unittest.main()

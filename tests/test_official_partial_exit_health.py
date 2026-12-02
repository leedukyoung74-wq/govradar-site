"""Official six-provider feed must not claim PASS for 5/6 successes.

All fixtures are synthetic, offline and isolated from the production data branch.
The CLI return status is consumed by the existing GitHub Actions optional-collector
wrapper; successes are persisted before it marks the run degraded.
"""
import contextlib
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


def old_data():
    return {
        "v": 1,
        "checked": "2026-12-02T14:46",
        "usgs_fast_checked": "2026-12-02T14:48",
        "sources": {
            "eonet": {"ok": True, "last_ok": "2026-12-01T22:53", "n": 1},
            "swpc": {"ok": True, "last_ok": "2026-12-01T22:53", "n": 1}
        },
        "items": {"eonet": [{"t": "previous verified NASA event"}]},
        "space": {"R": 1}
    }


class OfficialProviderExitHealth(unittest.TestCase):
    def execute(self, folder, failed=()):
        filename = pathlib.Path(folder) / "hz" / "official.json"
        filename.parent.mkdir(parents=True, exist_ok=True)
        filename.write_text(json.dumps(old_data()), encoding="utf-8")
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(F, "OUT", str(filename)))
            for name in ("usgs", "gdacs", "eonet", "who", "cneos"):
                if name in failed:
                    effect = urllib.error.HTTPError("https://source.example", 503, "synthetic", {}, None)
                    stack.enter_context(patch.object(F, name, side_effect=effect))
                else:
                    stack.enter_context(patch.object(F, name, return_value=[{"t": name}]))
            if "swpc" in failed:
                stack.enter_context(patch.object(F, "swpc", side_effect=TimeoutError("synthetic timeout")))
            else:
                stack.enter_context(patch.object(F, "swpc", return_value={"R": 0}))
            status = F.main()
        return status, json.loads(filename.read_text(encoding="utf-8"))

    def test_all_six_success_is_zero_exit_and_updates_each_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            status, data = self.execute(tmp)
        self.assertEqual(status, 0)
        self.assertEqual(sum(1 for source in data["sources"].values() if source["ok"]), 6)
        self.assertTrue(data["sources"]["eonet"]["ok"])
        self.assertEqual(data["items"]["eonet"], [{"t": "eonet"}])
        self.assertEqual(data["space"], {"R": 0})
        self.assertEqual(data["usgs_fast_checked"], "2026-12-02T14:48")

    def test_single_eonet_503_is_nonzero_but_saves_other_five(self):
        with tempfile.TemporaryDirectory() as tmp:
            status, data = self.execute(tmp, failed=("eonet",))
        self.assertEqual(status, 2, "Partial refresh must not exit as PASS")
        self.assertEqual(sum(1 for source in data["sources"].values() if source["ok"]), 5)
        self.assertEqual(data["sources"]["eonet"]["err"], "HTTPError")
        self.assertEqual(data["sources"]["eonet"]["http_status"], 503)
        self.assertFalse(data["sources"]["eonet"]["ok"])
        self.assertEqual(data["sources"]["eonet"]["last_ok"], "2026-12-01T22:53")
        self.assertEqual(data["items"]["eonet"], [{"t": "previous verified NASA event"}])
        self.assertTrue(all(data["sources"][name]["ok"] for name in ("usgs","gdacs","who","cneos","swpc")))
        self.assertEqual(data["space"], {"R": 0})
        self.assertEqual(data["usgs_fast_checked"], "2026-12-02T14:48")

    def test_multiple_failures_still_persist_last_good_space_and_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            status, data = self.execute(tmp, failed=("eonet", "swpc"))
        self.assertEqual(status, 2)
        self.assertEqual(sum(1 for source in data["sources"].values() if source["ok"]), 4)
        self.assertEqual(data["space"], {"R": 1}, "Failed SWPC may not erase prior-good space status")
        self.assertFalse(data["sources"]["swpc"]["ok"])
        self.assertEqual(data["sources"]["swpc"]["last_ok"], "2026-12-01T22:53")
        self.assertEqual(data["items"]["eonet"], [{"t": "previous verified NASA event"}])



class AtomicOfficialSnapshotTests(unittest.TestCase):
    def test_success_replaces_original_only_with_complete_utf8_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = pathlib.Path(tmp) / "hz" / "official.json"
            target.parent.mkdir(parents=True)
            target.write_text('{"old":true}', encoding="utf-8")
            payload = {"items": {"eonet": [{"t": "정상 재난 기록"}]}, "sources": {"eonet": {"ok": True}}}
            with patch.object(F, "OUT", str(target)):
                F._atomic_save(payload)
            self.assertEqual(json.loads(target.read_text(encoding="utf-8")), payload)
            self.assertFalse(list(target.parent.glob(".official-*.tmp")))

    def test_failed_atomic_replace_never_truncates_last_good_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = pathlib.Path(tmp) / "hz" / "official.json"
            target.parent.mkdir(parents=True)
            original = '{"sources":{"eonet":{"ok":true,"last_ok":"2026-12-01T22:53"}}}'
            target.write_text(original, encoding="utf-8")
            with patch.object(F, "OUT", str(target)):
                with patch.object(F.os, "replace", side_effect=OSError("synthetic interrupted filesystem")):
                    with self.assertRaises(OSError):
                        F._atomic_save({"sources": {"eonet": {"ok": False}}})
            self.assertEqual(target.read_text(encoding="utf-8"), original)
            self.assertFalse(list(target.parent.glob(".official-*.tmp")))



if __name__ == "__main__":
    unittest.main()

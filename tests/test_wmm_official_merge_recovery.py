"""Concurrent collector merge regressions; no network or deployment."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from merge_official_sources import merge, write_atomic


def snapshot(checked, success, title, *, ok=True, heartbeat=None, source="usgs"):
    status={"ok":ok,"last_ok":success,"n":1}
    if not ok:
        status.update(err="HTTPError",http_status=503)
    return {"v":1,"checked":checked,"usgs_fast_checked":heartbeat or "",
            "sources":{source:status},"items":{source:[{"t":title}]}}


class OfficialMergeRecoveryTests(unittest.TestCase):
    def test_failed_daily_keeps_newer_fast_success_payload(self):
        remote=snapshot("2026-12-03T09:00","2026-12-03T10:00","newest",
                        heartbeat="2026-12-03T10:00")
        daily=snapshot("2026-12-03T11:00","2026-12-03T09:00","old",
                       ok=False,heartbeat="2026-12-03T09:00")
        result=merge(remote,daily)
        self.assertEqual(result["items"]["usgs"],[{"t":"newest"}])
        self.assertEqual(result["sources"]["usgs"]["last_ok"],"2026-12-03T10:00")
        self.assertFalse(result["sources"]["usgs"]["ok"])
        self.assertEqual(result["sources"]["usgs"]["http_status"],503)
        self.assertEqual(result["usgs_fast_checked"],"2026-12-03T10:00")
        self.assertEqual(remote["sources"]["usgs"]["ok"],True)

    def test_later_failed_fast_attempt_does_not_discard_daily_success_payload(self):
        remote=snapshot("2026-12-03T09:00","2026-12-03T09:00","old",
                        ok=False,heartbeat="2026-12-03T11:00")
        daily=snapshot("2026-12-03T10:00","2026-12-03T10:00","new",
                       heartbeat="2026-12-03T09:00")
        result=merge(remote,daily)
        self.assertEqual(result["items"]["usgs"],[{"t":"new"}])
        self.assertEqual(result["sources"]["usgs"]["last_ok"],"2026-12-03T10:00")
        self.assertFalse(result["sources"]["usgs"]["ok"])

    def test_failed_other_provider_retains_remote_payload(self):
        remote=snapshot("2026-12-03T10:00","2026-12-03T10:00","new",source="who")
        daily=snapshot("2026-12-03T11:00","2026-12-03T09:00","old",source="who",ok=False)
        result=merge(remote,daily)
        self.assertEqual(result["items"]["who"],[{"t":"new"}])
        self.assertEqual(result["sources"]["who"]["last_ok"],"2026-12-03T10:00")
        self.assertFalse(result["sources"]["who"]["ok"])

    def test_new_success_replaces_prior_failed_snapshot(self):
        remote=snapshot("2026-12-03T09:00","2026-12-02T09:00","old",ok=False,source="who")
        daily=snapshot("2026-12-03T10:00","2026-12-03T10:00","new",source="who")
        result=merge(remote,daily)
        self.assertTrue(result["sources"]["who"]["ok"])
        self.assertNotIn("err",result["sources"]["who"])
        self.assertEqual(result["items"]["who"],[{"t":"new"}])

    def test_noncanonical_timestamp_is_rejected(self):
        remote=snapshot("2026-12-03T09:00","2026-12-03T09:00","old")
        daily=snapshot("2026-12-3T10:00","2026-12-03T10:00","new")
        with self.assertRaises(ValueError):
            merge(remote,daily)

    def test_serialization_failure_preserves_previous_file(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"official.json"
            p.write_text('{"previous":true}',encoding="utf-8")
            with self.assertRaises(ValueError):
                write_atomic(p,{"bad":float("nan")})
            self.assertEqual(json.loads(p.read_text()),{"previous":True})
            self.assertEqual(list(p.parent.iterdir()),[p])


if __name__=="__main__":
    unittest.main()

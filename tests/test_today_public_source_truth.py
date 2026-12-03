"""Fail-closed public source labels; no network, production data or writes."""
import sys
import datetime as dt
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import feed_today as F


class PublicSourceTruthTests(unittest.TestCase):
    def test_dapa_archival_sample_not_current_success(self):
        x = {"state":"SUCCESS", "kept":0, "data_freshness":"HISTORICAL_SAMPLE",
             "coverage":"FIRST_AND_LAST_PAGES_ONLY", "date_filter_verified":False}
        self.assertEqual("HISTORICAL_ONLY", F.public_source_state("DAPA (Korea)", x))
        self.assertEqual("SUCCESS", F.public_source_state("World Bank", x))
        self.assertEqual("ERROR", F.public_source_state("DAPA (Korea)", dict(x, state="ERROR")))
        self.assertEqual("SUCCESS", F.public_source_state("DAPA (Korea)", dict(x, kept=1)))

    def test_us_partial_pagination_not_full_coverage(self):
        x = {"state":"SUCCESS", "coverage_partial":True, "kept":80,
             "coverage":"BOUNDED_PAGES_NOT_ALL_US_NOTICES"}
        self.assertEqual("PARTIAL", F.public_source_state("SAM.gov (US)", x))
        self.assertEqual("SUCCESS", F.public_source_state(
            "SAM.gov (US)", dict(x, coverage_partial=False, coverage="COMPLETE")))
        self.assertEqual("ERROR", F.public_source_state("SAM.gov (US)", dict(x, state="ERROR")))

    def test_other_provider_states_retained(self):
        for label in ("SUCCESS", "PARTIAL", "ERROR", "EMPTY_SUCCESS", "UNKNOWN"):
            self.assertEqual(label, F.public_source_state("UK Find a Tender", {"state":label}))

    def test_official_stale_success_not_public_success(self):
        now=dt.datetime(2026,12,3,3,tzinfo=dt.timezone.utc)
        with patch.object(F,"NOW",now):
            old=F.source_public_health({"ok":True,"last_ok":"2026-11-30T09:00"},"official")
            self.assertEqual(old["state"],"PARTIAL")
            self.assertEqual(old["ingestion_state"],"SUCCESS")
            self.assertEqual(old["collection_clock"],"STALE")
            fresh=F.source_public_health({"ok":True,"last_ok":"2026-12-03T09:00"},"official")
            self.assertEqual(fresh["state"],"SUCCESS")
            self.assertFalse(fresh["event_freshness_verified"])
            self.assertEqual(F.source_public_health({"ok":True},"official")["state"],"UNKNOWN")
            self.assertEqual(F.source_public_health({"ok":False},"official")["state"],"ERROR")
            self.assertEqual(F.source_public_health({"ok":1},"official")["state"],"UNKNOWN")

    def test_usgs_fast_attempt_is_not_success(self):
        now=dt.datetime(2026,12,3,3,tzinfo=dt.timezone.utc)
        with patch.object(F,"NOW",now):
            doc={"usgs_fast_checked":"2026-12-03T11:59",
                 "sources":{"usgs":{"ok":True,"last_ok":"2026-12-03T08:00"}}}
            fast=F.usgs_fast_health(doc)
            self.assertEqual(fast["status"],"STALE")
            self.assertEqual(fast["attempt_age_seconds"],60)
            self.assertEqual(fast["success_age_seconds"],14400)
            doc["sources"]["usgs"]["ok"]=False
            self.assertEqual(F.usgs_fast_health(doc)["status"],"ERROR")
            doc["sources"]["usgs"]={"ok":True,"last_ok":"2026-12-03T11:00"}
            self.assertEqual(F.usgs_fast_health(doc)["status"],"WITHIN_AGE_LIMIT")
            doc.pop("usgs_fast_checked")
            self.assertEqual(F.usgs_fast_health(doc)["status"],"UNKNOWN")
            self.assertFalse(F.usgs_fast_health(doc)["live_warning_verified"])

    def test_usgs_stale_heartbeat_downgrades_home_label(self):
        now=dt.datetime(2026,12,3,3,tzinfo=dt.timezone.utc)
        doc={"usgs_fast_checked":"2026-12-03T09:00",
             "sources":{"usgs":{"ok":True,"last_ok":"2026-12-03T11:00"}}}
        def fake_load(name):
            return {"feeds/tenders.json":{"items":[],"count":0},
                    "hz/official.json":doc}.get(name,{})
        with patch.object(F,"NOW",now),patch.object(F,"load",side_effect=fake_load):
            result=F.build()
        src={x["name"]:x for x in result["src"]}
        self.assertEqual(src["USGS"]["state"],"PARTIAL")
        self.assertEqual(src["USGS"]["ingestion_state"],"SUCCESS")
        self.assertEqual(src["USGS"]["fast_collection"]["status"],"STALE")

    def test_group_requires_every_registered_provider(self):
        now=dt.datetime(2026,12,3,3,tzinfo=dt.timezone.utc)
        with patch.object(F,"NOW",now):
            r=F.grouped_public_health({"src":{"fx":{"ok":True,"at":"2026-12-03T00:00Z"}}},"econ")
            self.assertEqual(r["state"],"PARTIAL")
            self.assertEqual(len(r["providers"]),6)
            self.assertEqual(r["providers"]["pop"]["state"],"UNKNOWN")
            self.assertEqual(F.grouped_public_health({},"sanctions")["state"],"UNKNOWN")

    def test_missing_official_providers_visible_in_home(self):
        def fake_load(name):
            return {"feeds/tenders.json":{"items":[],"count":0},
                    "hz/official.json":{"sources":{"eonet":{"ok":False}}}}.get(name,{})
        with patch.object(F,"load",side_effect=fake_load):
            result=F.build()
        src={x["name"]:x for x in result["src"]}
        self.assertEqual(src["EONET"]["state"],"ERROR")
        self.assertEqual(src["USGS"]["state"],"UNKNOWN")
        self.assertEqual(src["WHO"]["state"],"UNKNOWN")
        self.assertEqual(src["World Bank indicators / FX"]["state"],"UNKNOWN")
        self.assertEqual(src["Sanctions lists"]["state"],"UNKNOWN")

    def test_today_summary_preserves_ingestion_state_provenance(self):
        records = {
            "DAPA (Korea)":{"state":"SUCCESS", "kept":0, "new_today":0,
                "data_freshness":"HISTORICAL_SAMPLE", "date_filter_verified":False,
                "coverage":"FIRST_AND_LAST_PAGES_ONLY"},
            "SAM.gov (US)":{"state":"SUCCESS", "kept":80, "new_today":4,
                "coverage_partial":True, "coverage":"BOUNDED_PAGES_NOT_ALL_US_NOTICES"},
            "World Bank":{"state":"SUCCESS", "kept":317, "new_today":20},
        }
        def fake_load(filename):
            return {"feeds/sources_status.json":records,
                    "feeds/tenders.json":{"items":[],"count":0}}.get(filename,{})
        with patch.object(F, "load", side_effect=fake_load):
            out = F.build()
        src = {x["name"]:x for x in out["src"]}
        self.assertEqual("HISTORICAL_ONLY", src["DAPA (Korea)"]["state"])
        self.assertEqual("SUCCESS", src["DAPA (Korea)"]["ingestion_state"])
        self.assertEqual("PARTIAL", src["SAM.gov (US)"]["state"])
        self.assertEqual("SUCCESS", src["SAM.gov (US)"]["ingestion_state"])
        self.assertEqual("SUCCESS", src["World Bank"]["state"])
        self.assertEqual(0, out["n"]["open"])


if __name__ == "__main__":
    unittest.main()

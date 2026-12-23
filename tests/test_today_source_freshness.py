"""No-network review for source-specific stale status + seven-language labels."""
import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import feed_today as F

NOW = dt.datetime(2026, 12, 1, 14, 0, tzinfo=dt.timezone.utc)

class TodaySourceFreshnessTests(unittest.TestCase):
    def test_recent_live_tender_source_keeps_success(self):
        x = {"state":"SUCCESS", "last_success":"2026-12-01T13:48Z"}
        self.assertEqual(F.public_source_state("World Bank",x,NOW),"SUCCESS")

    def test_old_or_future_tender_success_must_not_show_green(self):
        for when in ("2026-11-29T10:00Z","2026-12-01T14:10Z",None,"bad"):
            with self.subTest(when=when):
                x={"state":"SUCCESS", "last_success":when}
                self.assertEqual(F.public_source_state("EU TED",x,NOW),"STALE")

    def test_old_partial_sam_needs_delay_not_just_partial(self):
        x={"state":"PARTIAL","last_success":"2026-11-29T10:00Z",
           "coverage_partial":True}
        self.assertEqual(F.public_source_state("SAM.gov (US)",x,NOW),"STALE")
        x["last_success"]="2026-12-01T13:48Z"
        self.assertEqual(F.public_source_state("SAM.gov (US)",x,NOW),"PARTIAL")

    def test_archival_dapa_keeps_historical_only_not_live_or_stale(self):
        x={"state":"SUCCESS","last_success":"2026-11-20T13:48Z",
           "data_freshness":"HISTORICAL_SAMPLE",
           "date_filter_verified":False,"kept":0}
        self.assertEqual(F.public_source_state("DAPA (Korea)",x,NOW),
                         "HISTORICAL_ONLY")

    def test_official_source_independent_last_ok(self):
        good={"ok":True,"last_ok":"2026-12-01T22:53"}
        self.assertEqual(F.official_source_state(good,NOW),"SUCCESS")
        for value in ("2026-11-29T01:00","2026-12-01T23:15",None,"bad"):
            with self.subTest(value=value):
                self.assertEqual(
                    F.official_source_state({"ok":True,"last_ok":value},NOW),
                    "STALE")
        self.assertEqual(
            F.official_source_state({"ok":False,"last_ok":"2026-12-01T22:53"},NOW),
            "ERROR")

    def test_home_build_does_not_relabel_stale_agency_green(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            (root/"feeds").mkdir();(root/"hz").mkdir()
            (root/"feeds"/"tenders.json").write_text(
                json.dumps({"updated":"2026-12-01T13:48Z","items":[]}),
                encoding="utf8")
            (root/"feeds"/"sources_status.json").write_text(
                json.dumps({
                    "World Bank":{"state":"SUCCESS",
                                  "last_success":"2026-11-29T10:00Z"},
                    "EU TED":{"state":"SUCCESS",
                              "last_success":"2026-12-01T13:48Z"}}),
                encoding="utf8")
            (root/"hz"/"official.json").write_text(
                json.dumps({"sources":{
                    "usgs":{"ok":True,"last_ok":"2026-11-29T22:53","n":12},
                    "gdacs":{"ok":True,"last_ok":"2026-12-01T22:53","n":1}
                },"items":{}}),encoding="utf8")
            with mock.patch.object(F,"D",str(root)), mock.patch.object(F,"NOW",NOW):
                result=F.build()
            states={x["name"]:x["state"] for x in result["src"]}
            self.assertEqual(states["World Bank"],"STALE")
            self.assertEqual(states["EU TED"],"SUCCESS")
            self.assertEqual(states["USGS"],"STALE")
            self.assertEqual(states["GDACS"],"SUCCESS")

    def test_stale_and_failed_agency_alerts_not_promoted_to_recent(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);(root/"feeds").mkdir();(root/"hz").mkdir()
            (root/"feeds"/"tenders.json").write_text(
                json.dumps({"items":[]}),encoding="utf8")
            (root/"hz"/"official.json").write_text(json.dumps({
                "checked":"2026-12-01T22:53",
                "sources":{
                    "usgs":{"ok":True,"last_ok":"2026-12-01T22:53","n":1},
                    "gdacs":{"ok":True,"last_ok":"2026-11-29T01:00","n":1},
                    "who":{"ok":False,"last_ok":"2026-12-01T22:53","n":1}},
                "items":{
                    "usgs":[{"t":"USGS fresh","date":"2026-12-01","src":"USGS"}],
                    "gdacs":[{"t":"GDACS stale","date":"2026-12-01","src":"GDACS"}],
                    "who":[{"t":"WHO failed","date":"2026-12-01","src":"WHO"}]}
            }),encoding="utf8")
            with mock.patch.object(F,"D",str(root)), mock.patch.object(F,"NOW",NOW):
                result=F.build()
            self.assertEqual(result["n"]["alerts"],1)
            self.assertEqual([x["t"] for x in result["alerts"]],["USGS fresh"])
            statuses={x["name"]:x["state"] for x in result["src"]}
            self.assertEqual(statuses["USGS"],"SUCCESS")
            self.assertEqual(statuses["GDACS"],"STALE")
            self.assertEqual(statuses["WHO"],"ERROR")

    def test_home_alerts_are_not_reclassified_using_shared_checked_time(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);(root/"feeds").mkdir();(root/"hz").mkdir()
            (root/"hz"/"official.json").write_text(json.dumps({
                "checked":"2026-12-01T22:53",
                "sources":{"who":{"ok":True,"last_ok":"2026-11-29T01:00"}},
                "items":{"who":[{"t":"Old source event","date":"2026-12-01"}]}
            }),encoding="utf8")
            with mock.patch.object(F,"D",str(root)), mock.patch.object(F,"NOW",NOW):
                result=F.build()
            self.assertEqual(result["n"]["alerts"],0)
            self.assertEqual(result["alerts"],[])
            self.assertEqual(result["src"][0]["state"],"STALE")

    def test_source_generator_has_seven_delayed_labels_and_state_not_green(self):
        js=(ROOT/"pages3.py").read_text(encoding="utf8")
        labels=("갱신 지연","Update delayed","Actualización retrasada",
                "Mise à jour retardée","تأخر التحديث","Cập nhật chậm",
                "Pembaruan tertunda")
        for label in labels:
            self.assertIn(label,js)
        self.assertIn('st==="STALE"?DS',js)
        self.assertIn('st==="HISTORICAL_ONLY"?HS',js)

if __name__ == "__main__":
    unittest.main()

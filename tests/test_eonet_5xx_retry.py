"""Offline NASA EONET transient-5xx recovery; network calls are mocked."""
import importlib.util
import json
from pathlib import Path
import urllib.error
import unittest
import tempfile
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
            with patch.object(M, "OUT", str(dest)), \
                 patch.object(M, "usgs", return_value=[]), \
                 patch.object(M, "gdacs", return_value=[]), \
                 patch.object(M, "eonet", side_effect=http(503)), \
                 patch.object(M, "who", return_value=[]), \
                 patch.object(M, "cneos", return_value=[]), \
                 patch.object(M, "swpc", return_value={}):
                M.main()
            saved = json.loads(dest.read_text(encoding="utf-8"))
            self.assertFalse(saved["sources"]["eonet"]["ok"])
            self.assertEqual(saved["sources"]["eonet"]["err"], "HTTPError")
            self.assertEqual(saved["sources"]["eonet"]["http_status"], 503)
            self.assertEqual(saved["sources"]["eonet"]["last_ok"], "2026-12-01T22:53")
            self.assertEqual(saved["items"]["eonet"], [old_item])

class OfficialSnapshotSafetyTests(unittest.TestCase):
    def test_invalid_event_list_not_success(self):
        for events in ({}, None, "not a list", [None]):
            with self.subTest(events=events), patch.object(M, "get", return_value=json.dumps({"events":events}).encode()):
                with self.assertRaises(ValueError):
                    M.eonet()

    def test_corrupt_previous_snapshot_not_overwritten(self):
        for content in ("broken JSON", "[]", '{"sources":{},"items":{"eonet":{}}}'):
            with self.subTest(content=content), tempfile.TemporaryDirectory() as folder:
                dest = Path(folder) / "official.json"
                dest.write_text(content, encoding="utf-8")
                with patch.object(M, "OUT", str(dest)), patch.object(M, "usgs") as collect:
                    with self.assertRaises(ValueError):
                        M.main()
                    collect.assert_not_called()
                self.assertEqual(dest.read_text(encoding="utf-8"),content)

    def test_failed_serialization_preserves_previous(self):
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "official.json"
            original='{"sources":{},"items":{}}'
            dest.write_text(original,encoding="utf-8")
            with patch.object(M,"OUT",str(dest)):
                with self.assertRaises(ValueError):
                    M.save_snapshot({"bad":float("nan")})
            self.assertEqual(dest.read_text(encoding="utf-8"),original)
            self.assertEqual(list(dest.parent.iterdir()),[dest])

    def test_invalid_provider_payload_retains_previous(self):
        with tempfile.TemporaryDirectory() as folder:
            dest=Path(folder)/"official.json"
            original={"sources":{"eonet":{"ok":True,"last_ok":"2026-12-01T22:53","n":1}},
                      "items":{"eonet":[{"k":"wildfire","t":"previous"}]}}
            dest.write_text(json.dumps(original),encoding="utf-8")
            with patch.object(M,"OUT",str(dest)), patch.object(M,"usgs",return_value=[]), patch.object(M,"gdacs",return_value=[]), patch.object(M,"eonet",return_value={}), patch.object(M,"who",return_value=[]), patch.object(M,"cneos",return_value=[]), patch.object(M,"swpc",return_value={}):
                M.main()
            saved=json.loads(dest.read_text(encoding="utf-8"))
            self.assertFalse(saved["sources"]["eonet"]["ok"])
            self.assertEqual(saved["sources"]["eonet"]["last_ok"],"2026-12-01T22:53")
            self.assertEqual(saved["items"]["eonet"],original["items"]["eonet"])

    def test_initial_run_snapshot(self):
        with tempfile.TemporaryDirectory() as folder:
            dest=Path(folder)/"official.json"
            with patch.object(M,"OUT",str(dest)):
                self.assertEqual(M.load_previous(),{"sources":{},"items":{}})
                M.save_snapshot({"sources":{},"items":{}})
                self.assertEqual(M.load_previous(),{"sources":{},"items":{}})


class ProviderContractTests(unittest.TestCase):
    def payload(self, fn, value):
        with patch.object(M,"get",return_value=json.dumps(value).encode()):
            return fn()

    def test_who_missing_list_not_zero(self):
        for value in ({}, {"value":None}, {"value":[],"error":"fixture"}, {"value":[{}]}):
            with self.subTest(value=value),self.assertRaises(ValueError):
                self.payload(M.who,value)
        self.assertEqual(self.payload(M.who,{"value":[]}),[])

    def test_cad_documented_zero_and_positive(self):
        signature={"source":"NASA/JPL SBDB Close Approach Data API","version":"1.5"}
        self.assertEqual(self.payload(M.cneos,{"signature":signature,"count":0}),[])
        rows=self.payload(M.cneos,{"signature":signature,"count":1,
            "fields":["des","cd","dist"],"data":[["fixture","2026-Dec-04 09:00","0.001"]]})
        self.assertEqual(rows[0]["date"],"2026-12-04")
        self.assertEqual(rows[0]["event_type"],"close_approach")
        self.assertFalse(rows[0]["is_impact_warning"])

    def test_cad_malformed_not_zero(self):
        sig={"source":"NASA/JPL SBDB Close Approach Data API","version":"1.5"}
        for value in ({},{"signature":sig,"count":True},
            {"signature":sig,"count":0,"data":[[]]},
            {"signature":sig,"count":1,"fields":["des","cd","dist"],"data":[]},
            {"signature":sig,"count":1,"fields":["des","cd","dist"],"data":[["fixture","2026-Dec-04 09:00","nan"]]}):
            with self.subTest(value=value),self.assertRaises(ValueError):
                self.payload(M.cneos,value)

    def test_swpc_unknown_not_zero(self):
        good={"0":{"R":{"Scale":"0"},"S":{"Scale":0},"G":{"Scale":2}}}
        self.assertEqual(self.payload(M.swpc,good)["g"],"G2")
        for value in ({},{"0":{}},{"0":{"R":{"Scale":None},"S":{"Scale":0},"G":{"Scale":2}}},
                      {"0":{"R":{"Scale":False},"S":{"Scale":0},"G":{"Scale":2}}}):
            with self.subTest(value=value),self.assertRaises(ValueError):
                self.payload(M.swpc,value)

    def test_official_response_read_limit(self):
        from unittest.mock import MagicMock
        response=MagicMock()
        response.__enter__.return_value=response
        for raw in (b"",b"x"*9):
            with self.subTest(raw=raw),patch.object(M,"MAX_RESPONSE_BYTES",8),patch.object(M.urllib.request,"urlopen",return_value=response):
                response.read.return_value=raw
                with self.assertRaises(ValueError): M.get("https://example.invalid")
                response.read.assert_called_with(9)


class EonetObservationTests(unittest.TestCase):
    def event(self, **overrides):
        row={"id":"fixture-1","title":"Synthetic storm",
             "closed":None,"categories":[{"id":"severeStorms"}],
             "geometry":[{"date":"2026-12-02T03:00:00Z","type":"Point","coordinates":[100,20]}],
             "sources":[{"url":"https://example.org/event/1"}]}
        return {**row,**overrides}

    def parse(self, events):
        with patch.object(M,"NOW",M.dt.datetime(2026,12,3,0,tzinfo=M.dt.timezone.utc)):
            return M.parse_eonet({"events":events})

    def test_newest_observation_not_last_array_position(self):
        row=self.event(geometry=[
            {"date":"2026-12-02T10:00:00Z","type":"Point","coordinates":[10,20]},
            {"date":"2026-12-01T10:00:00Z","type":"Point","coordinates":[30,40]}])
        result=self.parse([row])[0]
        self.assertEqual(result["x"],10)
        self.assertEqual(result["observed_at"],"2026-12-02T10:00:00+00:00")

    def test_multiple_categories_and_unknown_first(self):
        row=self.event(categories=[{"id":"unknown"},{"id":"floods"},{"id":"landslides"}])
        result=self.parse([row])[0]
        self.assertEqual(result["k"],"flood")
        self.assertEqual(result["categories"],["flood","landslide"])

    def test_duplicate_identity(self):
        row=self.event()
        self.assertEqual(len(self.parse([row,row])),1)
        with self.assertRaises(ValueError):
            self.parse([row,{**row,"title":"conflicting title"}])

    def test_bad_coordinates_and_time(self):
        for geometry in (
                {"date":"2026-12-02T03:00:00Z","type":"Point","coordinates":[181,20]},
                {"date":"2026-12-02T03:00:00Z","type":"Point","coordinates":[True,20]},
                {"date":"2026-12-04T03:00:00Z","type":"Point","coordinates":[10,20]},
                {"date":"2026-12-02T03:00:00","type":"Point","coordinates":[10,20]}):
            with self.subTest(geometry=geometry),self.assertRaises(ValueError):
                self.parse([self.event(geometry=[geometry])])

    def test_closed_and_missing_sources(self):
        for row in (self.event(closed="2026-12-02T00:00:00Z"),
                    self.event(sources=[])):
            with self.assertRaises(ValueError):
                self.parse([row])


if __name__ == "__main__":
    unittest.main()

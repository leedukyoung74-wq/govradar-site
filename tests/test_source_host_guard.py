import datetime as dt
import pathlib
import sys
import tempfile
import unittest
import urllib.error
from unittest.mock import Mock, patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import source_health as sh
import source_host_guard as guard
import probe_sources as legacy
import feed_tenders
import feed_intel
from test_source_health import NOW, catalog, registry

URL = sh.PILOT[0][1]


class HostGuardTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=pathlib.Path(self.tmp.name)
        self.path=self.root/"cooldown.json"
        self.env=patch.dict(guard.os.environ,{"WMM_SOURCE_STATE_REPO":str(self.root),"WMM_SOURCE_RUN_COOLDOWN":str(self.path)})
        self.env.start()
        self.addCleanup(self.env.stop)

    def prior(self, until=None):
        rows={p[0]:{"url":p[1]} for p in sh.PILOT}
        if until:
            rows[sh.PILOT[0][0]]["defer_until"]=sh.stamp(until)
        return {"report":{"sources":rows}}

    def test_committed_sibling_limit_blocks_daily_client(self):
        with patch.object(guard.state,"read_committed",return_value=self.prior(NOW+dt.timedelta(days=1))):
            with self.assertRaises(guard.HostDeferred):
                guard.before_request(sh.PILOT[1][1], NOW)
            with patch.object(feed_tenders.urllib.request,"urlopen") as network:
                with patch.object(guard,"before_request",side_effect=guard.HostDeferred("held")):
                    with self.assertRaises(guard.HostDeferred):
                        feed_tenders.get(URL)
                network.assert_not_called()

    def test_daily_observed_limit_shared_until_expiry(self):
        err=urllib.error.HTTPError(URL,429,"",{"Retry-After":"172800"},None)
        guard.observe_http_error(URL,err,NOW)
        self.assertEqual(guard.local_deadline(self.path),NOW+dt.timedelta(days=2))
        with patch.object(guard.state,"read_committed",return_value=self.prior()):
            with self.assertRaises(guard.HostDeferred):
                guard.before_request(sh.PILOT[1][1],NOW+dt.timedelta(hours=1))
            guard.before_request(URL,NOW+dt.timedelta(days=3))

    def test_http_entry_records_actual_error_and_next_call_skips(self):
        err=urllib.error.HTTPError(URL,429,"",{"Retry-After":"172800"},None)
        with patch.object(guard.state,"read_committed",return_value=self.prior()):
            with patch.object(feed_tenders.urllib.request,"urlopen",side_effect=err) as network:
                with self.assertRaises(urllib.error.HTTPError):
                    feed_tenders.get(URL)
                with self.assertRaises(guard.HostDeferred):
                    feed_tenders.get(sh.PILOT[1][1])
                self.assertEqual(network.call_count,1)
                self.assertTrue(self.path.exists())

    def test_corrupt_local_fails_closed_and_other_host_not_blocked(self):
        self.path.write_text("{}")
        with patch.object(guard.state,"read_committed",return_value=self.prior()):
            with self.assertRaises(ValueError):
                guard.before_request(URL,NOW)
            guard.before_request("https://example.org/",NOW)

    def test_legacy_check_skips_url_and_robots(self):
        row={"url":URL,"checked":"2026-12-01","collect":"PASS"}
        with patch.object(legacy,"head") as head, patch.object(legacy,"robots") as robots:
            r=legacy.check(row,self.prior(NOW+dt.timedelta(days=1))["report"],NOW)
            head.assert_not_called()
            robots.assert_not_called()
        self.assertEqual(r["url_status"],"rate-limit-deferred")
        self.assertEqual(r["checked"],"2026-12-01")
        self.assertEqual(r["collect"],"PASS")

    def test_partial_intelligence_page_failure_propagates(self):
        with patch.object(feed_intel,"get",side_effect=[{"procnotices":[{}]},guard.HostDeferred("held")]):
            with self.assertRaises(guard.HostDeferred):
                feed_intel.awards()
        first={"projects":{str(i):{"id":str(i)} for i in range(500)}}
        with patch.object(feed_intel,"get",side_effect=[first,guard.HostDeferred("held")]):
            with self.assertRaises(guard.HostDeferred):
                feed_intel.pipeline()

if __name__=="__main__":
    unittest.main()

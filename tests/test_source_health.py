import datetime as dt
import json
import pathlib
import sys
import tempfile
import unittest
import urllib.error
from unittest.mock import Mock, patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import source_health as sh

NOW = dt.datetime(2026, 12, 16, tzinfo=dt.timezone.utc)
SPEC = sh.PILOT[0]
GOOD = (200, "application/json; charset=utf-8", b'{"procnotices":[{"id":"1"}],"time":1}')


def registry():
    return [{"id": p[0], "url": p[1].split("?")[0], "official": True, "auth": "none",
             "access": "api", "reuse": "PASS", "collect": "PASS"} for p in sh.PILOT]


def catalog():
    places = [[f"P{i}", "name", "name"] for i in range(216)]
    return {"schema": "wmm.source.directory.v1", "places": places,
            "rows": [["P0", "gov", "label", "https://example.org/a", "reference"]]}


class SourceHealthTest(unittest.TestCase):
    def test_inventory_and_offline_zero_requests(self):
        t = Mock(side_effect=AssertionError("no network"))
        r = sh.run(catalog(), registry(), {}, NOW, transport=t)
        self.assertEqual(r["inventory"]["places"], 216)
        self.assertEqual(r["inventory"]["directory_rows_not_automatically_approved_for_collection"], 1)
        self.assertEqual(r["approved_pilot_count"], 2)
        self.assertFalse(r["publication_approved"])
        t.assert_not_called()

    def test_policy_revoked_no_request(self):
        reg = registry()
        reg[0]["reuse"] = "UNKNOWN"
        reg[1]["auth"] = "login"
        t = Mock(side_effect=AssertionError("no network"))
        r = sh.run(catalog(), reg, {}, NOW, network=True, transport=t)
        self.assertEqual(r["approved_pilot_count"], 0)
        self.assertTrue(all(x["status"] == "POLICY_HOLD" for x in r["sources"].values()))
        t.assert_not_called()

    def test_reject_credentials_and_private_literals(self):
        for url in ["http://example.org", "https://user:pass@example.org", "https://127.0.0.1",
                    "https://[::1]", "https://example.org/?token=x", "https://example.org:443",
                    "https://example.org/#fragment", "https://localhost", "https://example.org\\x"]:
            with self.subTest(url=url):
                self.assertFalse(sh.safe_url(url))
        self.assertTrue(sh.safe_url("https://example.org/a?rows=1"))

    def test_access_restriction_no_retry(self):
        for status in (401, 403, 451, 404, 410, 301):
            t = Mock(side_effect=urllib.error.HTTPError(SPEC[1], status, "", {}, None))
            r = sh.probe(SPEC, {}, NOW, t, Mock())
            self.assertEqual(r["attempts"], 1)
            self.assertFalse(r["publication_approved"])
            self.assertEqual(t.call_count, 1)

    def test_rate_limit_defers_without_new_requests(self):
        t = Mock(side_effect=urllib.error.HTTPError(SPEC[1], 429, "", {"Retry-After":"172800"}, None))
        r = sh.probe(SPEC, {}, NOW, t, Mock())
        self.assertEqual(r["status"], "RATE_LIMIT_DEFERRED")
        self.assertEqual(r["attempts"], 1)
        self.assertEqual(r["defer_until"], sh.stamp(NOW+dt.timedelta(days=2)))
        t.reset_mock()
        later = sh.probe(SPEC, {"sources":{SPEC[0]:r}}, NOW+dt.timedelta(hours=1), t, Mock())
        self.assertEqual(later["attempts"], 0)
        t.assert_not_called()

    def test_host_rate_limit_stops_second_api_in_same_run(self):
        t=Mock(side_effect=urllib.error.HTTPError(SPEC[1],429,"",{"Retry-After":"172800"},None))
        r=sh.run(catalog(),registry(),{},NOW,True,t,Mock())
        t.assert_called_once_with(SPEC[1])
        first,second=[r["sources"][p[0]] for p in sh.PILOT]
        self.assertEqual(first["defer_until"],second["defer_until"])
        self.assertEqual(second["attempts"],0)
        self.assertIsNone(second["checked_at"])
        t.reset_mock()
        sh.run(catalog(),registry(),r,NOW+dt.timedelta(hours=1),True,t,Mock())
        t.assert_not_called()

    def test_second_api_limit_blocks_first_on_next_run_until_expiry(self):
        t=Mock(side_effect=[GOOD,urllib.error.HTTPError(sh.PILOT[1][1],429,"",{"Retry-After":"86400"},None)])
        r=sh.run(catalog(),registry(),{},NOW,True,t,Mock())
        self.assertEqual(r["sources"][SPEC[0]]["status"],"API_SHAPE_MATCH")
        t.reset_mock()
        q=sh.run(catalog(),registry(),r,NOW+dt.timedelta(hours=1),True,t,Mock())
        t.assert_not_called()
        self.assertEqual(q["sources"][SPEC[0]]["last_good_sha256"],r["sources"][SPEC[0]]["last_good_sha256"])
        t=Mock(side_effect=[GOOD,(200,"text/plain",b'{"projects":{"x":{"id":"1"}}}')])
        sh.run(catalog(),registry(),q,NOW+dt.timedelta(days=2),True,t,Mock())
        self.assertEqual(t.call_count,2)

    def test_unrelated_host_not_deferred(self):
        rows={SPEC[0]:{"url":SPEC[1],"defer_until":sh.stamp(NOW+dt.timedelta(days=1))}}
        self.assertIsNone(sh.host_defer_until(rows,"https://www.worldbank.org/",NOW))
        self.assertIsNotNone(sh.host_defer_until(rows,sh.PILOT[1][1],NOW))

    def test_retry_only_transient(self):
        t = Mock(side_effect=[TimeoutError(), GOOD])
        delay = Mock()
        r = sh.probe(SPEC, {}, NOW, t, delay)
        self.assertEqual(r["status"], "API_SHAPE_MATCH")
        self.assertEqual(r["attempts"], 2)
        delay.assert_called_once_with(1)
        self.assertFalse(r["semantic_verified"])

    def test_retry_exhaustion_preserves_last_good(self):
        first = sh.probe(SPEC, {}, NOW, Mock(return_value=GOOD))
        t = Mock(side_effect=TimeoutError())
        failed = sh.probe(SPEC, {"sources":{SPEC[0]:first}}, NOW+dt.timedelta(days=1), t, Mock())
        self.assertEqual(failed["status"], "TRANSIENT_NETWORK")
        self.assertEqual(failed["attempts"], 2)
        for k in ("last_shape_match_at", "last_good_sha256", "last_good_content_changed_at"):
            self.assertEqual(first[k], failed[k])

    def test_same_record_does_not_advance_changed_date(self):
        first = sh.probe(SPEC, {}, NOW, Mock(return_value=GOOD))
        next_response = (200, "application/json", b'{"time":2,"procnotices":[{"id":"1"}]}')
        later = sh.probe(SPEC, {"sources":{SPEC[0]:first}}, NOW+dt.timedelta(days=1), Mock(return_value=next_response))
        self.assertFalse(later["sample_changed"])
        self.assertEqual(later["last_good_content_changed_at"], first["last_good_content_changed_at"])
        self.assertNotEqual(later["last_shape_match_at"], first["last_shape_match_at"])

    def test_wrong_content_and_empty_results_are_not_success(self):
        for response in [(200,"text/html",b"<html>blocked</html>"),
                         (200,"application/json",b'{"procnotices":[]}'),
                         (200,"application/json",b'{"procnotices":["bad"]}'),
                         (200,"application/json",b"bad"),
                         (200,"application/json",b"x"*(sh.MAX_BYTES+1))]:
            with self.subTest(response=response[:2]):
                t=Mock(return_value=response)
                r=sh.probe(SPEC, {}, NOW, t, Mock())
                self.assertNotEqual(r["status"], "API_SHAPE_MATCH")
                self.assertIsNone(r["last_shape_match_at"])
                self.assertEqual(t.call_count,1)

    def test_world_bank_plain_text_json_exception_is_exact(self):
        r = sh.probe(SPEC, {}, NOW, Mock(return_value=(200, "text/plain; charset=utf-8", GOOD[2])))
        self.assertEqual(r["status"], "API_SHAPE_MATCH")
        self.assertEqual(r["content_type"], "text/plain; charset=utf-8")
        other = ("OTHER", "https://example.org/api", "procnotices", list)
        r = sh.probe(other, {}, NOW, Mock(return_value=(200, "text/plain", GOOD[2])))
        self.assertEqual(r["status"], "CONTENT_TYPE_MISMATCH")
        for body in (b"<html>login</html>", b'{"procnotices":[]}'):
            r = sh.probe(SPEC, {}, NOW, Mock(return_value=(200, "text/plain", body)))
            self.assertNotEqual(r["status"], "API_SHAPE_MATCH")

    def test_service_unavailable_retry_after_defers(self):
        t = Mock(side_effect=urllib.error.HTTPError(SPEC[1], 503, "", {"Retry-After":"86400"}, None))
        r = sh.probe(SPEC, {}, NOW, t, Mock())
        self.assertEqual(r["status"], "RATE_LIMIT_DEFERRED")
        self.assertEqual(r["attempts"], 1)

    def test_dns_and_certificate_errors_are_distinguished(self):
        t = Mock(side_effect=[sh.socket.gaierror("DNS"), GOOD])
        r = sh.probe(SPEC, {}, NOW, t, Mock())
        self.assertEqual(r["status"], "API_SHAPE_MATCH")
        self.assertEqual(r["attempts"], 2)
        t = Mock(side_effect=urllib.error.URLError(sh.ssl.SSLCertVerificationError("bad certificate")))
        r = sh.probe(SPEC, {}, NOW, t, Mock())
        self.assertEqual(r["status"], "TLS_VERIFICATION_FAILED")
        self.assertEqual(r["attempts"], 1)

    def test_policy_rejects_unapproved_request_and_private_dns(self):
        with self.assertRaises(ValueError):
            sh.fetch("https://example.org")
        with patch.object(sh.socket, "getaddrinfo", return_value=[(0,0,0,"",("127.0.0.1",443))]):
            with self.assertRaises(ValueError):
                sh.fetch(SPEC[1])

    def test_atomic_write_keeps_old_on_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=pathlib.Path(tmp)/"health.json"
            sh.atomic_write(path, {"old":True})
            with patch.object(sh.os,"replace",side_effect=OSError("write failed")):
                with self.assertRaises(OSError):
                    sh.atomic_write(path, {"old":False})
            self.assertEqual(json.loads(path.read_text()), {"old":True})
            self.assertEqual(len(list(path.parent.iterdir())),1)

    def test_invalid_previous_and_duplicate_registry_fail(self):
        with self.assertRaises(ValueError):
            sh.run(catalog(), registry(), {"schema":"bad"}, NOW)
        with self.assertRaises(ValueError):
            sh.inventory(catalog(),registry()+registry())


if __name__ == "__main__":
    unittest.main()

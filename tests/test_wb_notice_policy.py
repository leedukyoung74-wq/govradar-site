import datetime as dt
import json
import pathlib
import sys
import unittest
import urllib.error
from unittest.mock import patch,Mock
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
import wb_notice_policy as p
import verify_samples as v
import source_host_guard as guard
import feed_tenders as ft

P={"id":"OP00487221","notice_type":"Invitation for Bids","notice_status":"Published",
   "procurement_method_code":"RFB","submission_deadline_date":"2027-01-13T00:00:00Z",
   "bid_description":"Test solicitation","project_id":"P169930"}
X={"source":"World Bank","sid":P["id"],"title":P["bid_description"]}

class PolicyTest(unittest.TestCase):
    def test_observed_open_types(self):
        for kind in p.OPEN_TYPES:
            self.assertEqual(p.check({**P,"notice_type":kind})["reason"],"")
        self.assertEqual(p.check(P)["deadline"],"2027-01-13")
    def test_award_no_deadline_is_not_open(self):
        r=p.check({**P,"notice_type":"Contract Award","submission_deadline_date":None})
        self.assertEqual(r["reason"],"award-notice")
        self.assertFalse(r["deadline_required"])
    def test_unknown_cancelled_blank_status_and_invalid_deadline(self):
        for changes,reason in [
            ({"notice_type":"Cancellation of Invitation for Bids"},"cancelled-notice"),
            ({"notice_type":"Unknown"},"non-solicitation-or-unknown"),
            ({"notice_type":"General Procurement Notice"},"non-solicitation-or-unknown"),
            ({"notice_status":""},"not-published"),
            ({"notice_status":"Withdrawn"},"cancelled-notice"),
            ({"submission_deadline_date":"2027-02-30"},"no-deadline"),
            ({"submission_deadline_date":"2027-01-13 garbage"},"no-deadline"),
            ({"id":"not-id"},"invalid-notice-id"),
            ({"procurement_method_code":"INDV"},"individual-consultant")]:
            with self.subTest(changes=changes):
                self.assertEqual(p.check({**P,**changes})["reason"],reason)
    def official(self,rows,code=200):
        with patch.object(v,"http",return_value=(code,json.dumps({"procnotices":rows}))):
            return v.official_record(X)
    def test_exact_record_required_even_if_title_matches(self):
        wrong={**P,"id":"OP00487222"}
        self.assertFalse(self.official([wrong])["ok"])
        self.assertFalse(self.official([P,P])["ok"])
        r=self.official([wrong,P])
        self.assertTrue(r["ok"])
        self.assertEqual(r["id"],P["id"])
        self.assertEqual(r["deadline_at"],"2027-01-13")
        self.assertFalse(r["timed"])
    def test_award_and_cancel_are_terminal_with_no_deadline(self):
        for typ,status in [("Contract Award","CLOSED"),("Cancellation Notice","CANCELLED")]:
            r=self.official([{**P,"notice_type":typ,"submission_deadline_date":None}])
            self.assertTrue(r["ok"])
            self.assertEqual(r["status"],status)
            self.assertEqual(r["deadline_at"],"")
    def test_blank_status_and_unknown_type_never_confirm(self):
        self.assertFalse(self.official([{**P,"notice_status":""}])["ok"])
        self.assertFalse(self.official([{**P,"notice_type":"New type"}])["ok"])
    def test_http_error_even_with_matching_body_never_confirms(self):
        self.assertFalse(self.official([P],429)["ok"])
    def test_http_guard_stops_request(self):
        with patch.object(guard,"before_request",side_effect=guard.HostDeferred("held")),patch.object(v.urllib.request,"urlopen") as network:
            code,_=v.http("https://search.worldbank.org/api/v2/procnotices")
            self.assertEqual(code,"HostDeferred")
            network.assert_not_called()
    def test_http_429_shared_with_existing_guard(self):
        url="https://search.worldbank.org/api/v2/procnotices"
        err=urllib.error.HTTPError(url,429,"",{},None)
        with patch.object(guard,"before_request"),patch.object(guard,"observe_http_error") as observe,patch.object(v.urllib.request,"urlopen",side_effect=err):
            self.assertEqual(v.http(url)[0],429)
            observe.assert_called_once_with(url,err)
    def test_search_collector_filters_invalid_notices(self):
        import feed_more as fm
        candidate={**P,"project_ctry_name":"Kenya"}
        invalid=[{**candidate,"notice_type":"Contract Award"},{**candidate,"notice_status":""},
                 {**candidate,"notice_type":"Cancellation Notice"},{**candidate,"id":"bad"}]
        with patch.object(ft,"get",side_effect=[{"procnotices":[candidate]+invalid},{"procnotices":[]}]),patch.object(fm,"_keep",return_value=True),patch.object(fm,"drop") as drop,patch.object(fm,"stat",return_value={"requests":0,"raw":0,"failed":0,"notes":[]}):
            got=ft.worldbank()
        self.assertEqual([r["sid"] for r in got],[P["id"]])
        self.assertEqual(drop.call_count,4)

if __name__=="__main__":
    unittest.main()

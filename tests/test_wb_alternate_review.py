import datetime as dt
import pathlib
import sys
import unittest
import urllib.error
from unittest.mock import Mock

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
import wb_alternate_review as wb
import source_health as sh
from test_source_health import NOW, registry
from test_source_health_state import report

P={"id":"OP00000009","project_id":"P123456","notice_type":"Invitation for Bids",
   "submission_date":"2026-12-15","submission_deadline_date":"2027-01-10"}
A={"id":9,"project_id":"P123456","notice_type":"Invitation for Bids",
   "publication_date":"15-Dec-2026","deadline_date":"10-Jan-2027",
   "url":"https://projects.worldbank.org/en/projects-operations/procurement-detail/OP00000009"}
META={"http":200,"content_type":"application/json","bytes":100,"sha256":"a"*64}

class ReviewTest(unittest.TestCase):
    def test_matching_sample_never_approves_publication(self):
        r=wb.compare([P],[A],NOW.date())
        self.assertEqual(r["exact_field_matches"],1)
        self.assertEqual(r["verdict"],"SAMPLE_MATCH_REVIEW_REQUIRED")
        self.assertFalse(r["automatic_substitution_allowed"])
        self.assertFalse(r["publication_approved"])

    def test_conflict_and_missing_fields(self):
        for key,value in [("project_id","P654321"),("notice_type","Contract Award"),
                          ("deadline_date","11-Jan-2027"),("publication_date","14-Dec-2026")]:
            r=wb.compare([P],[{**A,key:value}],NOW.date())
            self.assertEqual(r["exact_field_matches"],0)
            self.assertEqual(len(r["conflicts"]),1)
        r=wb.compare([P],[{**A,"deadline_date":None}],NOW.date())
        self.assertEqual(r["incomplete_matches"],1)

    def test_numeric_id_or_untrusted_url_not_identity(self):
        for url in (None,"https://example.org/en/projects-operations/procurement-detail/OP00000009",
                    "https://projects.worldbank.org.evil.test/en/projects-operations/procurement-detail/OP00000009"):
            r=wb.compare([P],[{**A,"url":url}],NOW.date())
            self.assertEqual(r["overlap"],0)

    def test_stale_and_future_dates_held(self):
        for day,display in [("2026-08-10","10-Aug-2026"),("2026-12-17","17-Dec-2026")]:
            r=wb.compare([{**P,"submission_date":day}],[{**A,"publication_date":display}],NOW.date())
            self.assertEqual(r["exact_field_matches"],1)
            self.assertFalse(r["recent_sample_only"])
            self.assertTrue(r["verdict"].startswith("HOLD"))

    def test_duplicate_or_oversized_sample_rejected(self):
        with self.assertRaises(ValueError): wb.compare([P,P],[A],NOW.date())
        with self.assertRaises(ValueError): wb.compare([P],[A]*21,NOW.date())

    def test_bounded_pilot_uses_documented_filters(self):
        t=Mock(side_effect=[({"procnotices":[P]},META),({"data":[A]},META)])
        r=wb.pilot(report(),registry(),NOW,t)
        self.assertEqual(r["requests"],2)
        self.assertEqual(r["exact_field_matches"],1)
        self.assertEqual(t.call_args_list[1].args[1]["project_id"],"P123456")
        self.assertEqual(t.call_args_list[1].args[1]["publication_date"],"15-Dec-2026")
        self.assertEqual(t.call_args_list[1].args[1]["top"],20)

    def test_filter_violation_is_explicitly_held(self):
        wrong={**A,"project_id":"P654321"}
        t=Mock(side_effect=[({"procnotices":[P]},META),({"data":[wrong]},META)])
        r=wb.pilot(report(),registry(),NOW,t)
        self.assertEqual(r["outside_requested_filter"],1)
        self.assertEqual(r["verdict"],"HOLD_ALTERNATE_FILTER_MISMATCH")

    def test_tail_uses_bounded_documented_pagination(self):
        t=Mock(side_effect=[({"procnotices":[P]},META),({"data":[A],"count":400000},META),({"data":[A]},META)])
        r=wb.pilot(report(),registry(),NOW,t,tail=True)
        self.assertEqual(r["requests"],3)
        self.assertEqual(t.call_args_list[-1].args[1]["skip"],399980)
        self.assertEqual(t.call_args_list[-1].args[1]["top"],20)
        self.assertFalse(r["publication_approved"])
        t=Mock(side_effect=[({"procnotices":[P]},META),({"data":[A],"count":True},META)])
        r=wb.pilot(report(),registry(),NOW,t,tail=True)
        self.assertEqual(r["requests"],2)
        self.assertEqual(r["verdict"],"HOLD_ALTERNATE_COUNT_INVALID")

    def test_cooldown_and_policy_hold_before_network(self):
        def limited(url): raise urllib.error.HTTPError(url,429,"",{"Retry-After":"172800"},None)
        t=Mock(side_effect=AssertionError("network prohibited"))
        self.assertEqual(wb.pilot(report(transport=limited),registry(),NOW,t)["verdict"],"HOLD_PRIMARY_COOLDOWN")
        reg=[{**r,"reuse":"UNKNOWN"} if r["id"]=="INT-WB-NOTICES" else r for r in registry()]
        self.assertEqual(wb.pilot(report(),reg,NOW,t)["verdict"],"HOLD_PRIMARY_POLICY")
        t.assert_not_called()

    def test_primary_failure_never_switches_to_avoid_limit(self):
        t=Mock(side_effect=urllib.error.HTTPError(wb.PRIMARY,429,"",{},None))
        r=wb.pilot(report(),registry(),NOW,t)
        self.assertEqual(r["requests"],1)
        self.assertTrue(r["rate_limited"])
        t.assert_called_once()

if __name__=="__main__":
    unittest.main()

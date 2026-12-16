import datetime as dt
import pathlib
import sys
import unittest
import urllib.error
from unittest.mock import Mock
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
import wb_shadow_intake as shadow
import wb_alternate_review as wb
from test_source_health import NOW,registry
from test_source_health_state import report

P={"id":"OP00487221","project_id":"P169930","notice_type":"Invitation for Bids",
   "notice_status":"Published","submission_date":"2026-12-13T00:00:00Z",
   "submission_deadline_date":"2027-01-13T00:00:00Z"}
A={"id":1,"project_id":"P169930","notice_type":"Invitation for Bids",
   "publication_date":"13-Dec-2026","deadline_date":"13-Jan-2027",
   "url":"https://projects.worldbank.org/en/projects-operations/procurement-detail/OP00487221"}
META={"http":200,"sha256":"a"*64}

class ShadowTest(unittest.TestCase):
    def classify(self,p=P,a=A):
        r=shadow.classify(p,a,NOW.date(),"a"*64,"b"*64)
        self.assertFalse(r["publication_approved"])
        self.assertFalse(r["automatic_substitution_allowed"])
        self.assertEqual(r["current_open_status"],"UNVERIFIED")
        return r
    def test_matching_solicitation_only_review_candidate(self):
        r=self.classify()
        self.assertEqual(r["verdict"],"SOLICITATION_REVIEW_CANDIDATE")
        self.assertEqual(r["fields"]["deadline"]["comparison"],"MATCH")
        self.assertEqual(r["alternate_response_sha256"],"b"*64)
    def test_award_without_deadline_is_history_only(self):
        r=self.classify({**P,"notice_type":"Contract Award","submission_deadline_date":None},
                        {**A,"notice_type":"Contract Award"})
        self.assertEqual(r["verdict"],"HISTORY_REVIEW_ONLY")
        self.assertFalse(r["deadline_required"])
    def test_never_fill_missing_deadline_from_alternate(self):
        r=self.classify({**P,"submission_deadline_date":None})
        self.assertEqual(r["verdict"],"HOLD_PRIMARY_POLICY")
        self.assertIsNone(r["fields"]["deadline"]["primary"])
    def test_deadline_conflict_and_missing_alternate_held(self):
        for value in ("14-Jan-2027",None):
            self.assertEqual(self.classify(P,{**A,"deadline_date":value})["verdict"],"HOLD_DEADLINE")
    def test_status_type_and_stale_guard(self):
        self.assertEqual(self.classify({**P,"notice_status":""})["verdict"],"HOLD_PRIMARY_POLICY")
        self.assertEqual(self.classify({**P,"notice_type":"Contract Award"})["verdict"],"HOLD_CORE_FIELDS_OR_FRESHNESS")
        self.assertEqual(self.classify({**P,"submission_date":"2026-11-01"},{**A,"publication_date":"01-Nov-2026"})["verdict"],"HOLD_CORE_FIELDS_OR_FRESHNESS")
    def test_same_day_and_expired_hold(self):
        for v in ("2026-12-16","2026-12-15"):
            self.assertEqual(self.classify({**P,"submission_deadline_date":v},{**A,"deadline_date":v})["verdict"],"HOLD_EXPIRED_OR_SAME_DAY")
    def test_identity_mismatch_rejected(self):
        with self.assertRaises(ValueError): self.classify({**P,"id":"OP00487222"})
    def test_bounded_shadow_and_nonunique_hold(self):
        t=Mock(side_effect=[({"count":100,"data":[A]},META),({"data":[A]},META),({"procnotices":[P,P]},META)])
        r=shadow.run(report(),registry(),NOW,t)
        self.assertEqual(r["requests"],3)
        self.assertEqual(r["records"][0]["verdict"],"HOLD_ID_NOT_UNIQUE")
        self.assertFalse(r["publication_approved"])
    def test_stop_on_rate_limit_and_prior_cooldown(self):
        e=urllib.error.HTTPError(wb.PRIMARY,429,"",{},None)
        t=Mock(side_effect=[({"count":100,"data":[A]},META),({"data":[A]},META),e])
        r=shadow.run(report(),registry(),NOW,t)
        self.assertEqual(r["requests"],3)
        self.assertTrue(r["rate_limited"])
        def limited(url): raise e
        t=Mock(side_effect=AssertionError("no request"))
        r=shadow.run(report(transport=limited),registry(),NOW,t)
        self.assertEqual(r["verdict"],"HOLD_PRIMARY_COOLDOWN")
        t.assert_not_called()
    def test_bounded_five_targets(self):
        rows=[{**A,"url":A["url"].replace("00487221",f"{i:08}")} for i in range(1,11)]
        t=Mock(side_effect=[({"count":100,"data":[A]},META),({"data":rows},META)]+[({"procnotices":[]},META)]*5)
        r=shadow.run(report(),registry(),NOW,t)
        self.assertEqual(r["requests"],7)
        self.assertEqual(len(r["records"]),5)

if __name__=="__main__":
    unittest.main()

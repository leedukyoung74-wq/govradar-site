import datetime as dt
import pathlib
import sys
import unittest
import urllib.error
from unittest.mock import Mock
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
import wb_identity_review as ir
import wb_alternate_review as wb
from test_wb_alternate_review import P,A,META
from test_source_health import NOW,registry
from test_source_health_state import report

class IdentityTest(unittest.TestCase):
    def fixture(self,rows=None):
        return [({"count":100,"data":[A]},META),({"data":rows if rows is not None else [A]},META)]
    def test_exact_id_not_just_search_hit(self):
        for result,expected in [([P],1),([{**P,"id":"OP00000008"}],0),([],0)]:
            t=Mock(side_effect=self.fixture()+[({"procnotices":result},META)])
            r=ir.reconcile(report(),registry(),NOW,t)
            self.assertEqual(r["exact_identity_count"],expected)
            self.assertEqual(r["exact_field_count"],expected)
            self.assertFalse(r["publication_approved"])
            self.assertFalse(r["automatic_substitution_allowed"])
            self.assertEqual(t.call_args_list[-1].args[1]["qterm"],P["id"])
    def test_same_id_conflicting_fields_held(self):
        t=Mock(side_effect=self.fixture()+[({"procnotices":[{**P,"project_id":"P654321"}]},META)])
        r=ir.reconcile(report(),registry(),NOW,t)
        self.assertEqual(r["exact_identity_count"],1)
        self.assertEqual(r["exact_field_count"],0)
        self.assertEqual(r["targets"][0]["current_open_status"],"UNKNOWN")
    def test_missing_fields_do_not_hide_other_conflicts(self):
        diagnostics=ir.field_diagnostics({**P,"project_id":"P654321","submission_deadline_date":None},A)
        self.assertEqual(diagnostics["project_id"],"CONFLICT")
        self.assertEqual(diagnostics["deadline"],"MISSING_PRIMARY")
        self.assertEqual(diagnostics["published"],"MATCH")
        t=Mock(side_effect=self.fixture()+[({"procnotices":[{**P,"project_id":"P654321","submission_deadline_date":None}]},META)])
        row=ir.reconcile(report(),registry(),NOW,t)["targets"][0]
        self.assertTrue(row["has_field_conflict"])
        self.assertEqual(row["comparison"]["exact_field_matches"],0)

    def test_max_five_requests(self):
        rows=[{**A,"url":A["url"].replace("00000009",f"{i:08}")} for i in range(1,6)]
        t=Mock(side_effect=self.fixture(rows)+[({"procnotices":[]},META)]*3)
        r=ir.reconcile(report(),registry(),NOW,t)
        self.assertEqual(r["requests"],5)
        self.assertEqual(len(r["targets"]),3)
    def test_rate_limit_stops_all_remaining_calls(self):
        t=Mock(side_effect=self.fixture()+[urllib.error.HTTPError(wb.PRIMARY,429,"",{},None)])
        r=ir.reconcile(report(),registry(),NOW,t)
        self.assertEqual(r["requests"],3)
        self.assertTrue(r["rate_limited"])
    def test_cooldown_blocks_all_requests(self):
        def limited(url): raise urllib.error.HTTPError(url,429,"",{},None)
        t=Mock(side_effect=AssertionError("no network"))
        r=ir.reconcile(report(transport=limited),registry(),NOW,t)
        self.assertEqual(r["verdict"],"HOLD_PRIMARY_COOLDOWN")
        t.assert_not_called()
    def test_old_and_future_records_are_not_targets(self):
        t=Mock(side_effect=self.fixture([{**A,"publication_date":"10-Aug-2026"},{**A,"url":A["url"].replace("00000009","00000008"),"publication_date":"17-Dec-2026"}]))
        r=ir.reconcile(report(),registry(),NOW,t)
        self.assertEqual(r["requests"],2)
        self.assertEqual(r["targets"],[])
    def test_duplicate_identity_stops_before_lookup(self):
        t=Mock(side_effect=self.fixture([A,A]))
        r=ir.reconcile(report(),registry(),NOW,t)
        self.assertEqual(r["verdict"],"HOLD_READBACK_FAILURE")
        self.assertEqual(r["requests"],2)

if __name__=="__main__":
    unittest.main()

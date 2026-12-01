"""No-network contract tests for scheduled daily publication proof."""
import datetime as dt
import importlib.util
from pathlib import Path
from unittest import TestCase
ROOT=Path(__file__).resolve().parents[2]
s=importlib.util.spec_from_file_location("audit",ROOT/"ops"/"wmm_post_daily_proof.py")
P=importlib.util.module_from_spec(s);s.loader.exec_module(P)
NOW=dt.datetime(2026,12,1,13,15,tzinfo=P.UTC)
def f(at="2026-12-01T03:26Z"):
    return {"tenders.json":{"updated":at,"count":2,"items":[{},{}]},
            "today.json":{"updated":at,"n":{"open":2}},
            "cty/_summary.json":{"updated":at,"t":{"n":2}},
            "awards.json":{"updated":at,"count":2}}
def src(at="2026-12-01T09:51:53Z",conclusion="success"):
    return {"id":46620779408,"started":at,"conclusion":conclusion}
def jobs(d="skipped",s="skipped"):
    return [{"name":"preflight_daily","conclusion":"success"},{"name":"daily","conclusion":d},
            {"name":"sources","conclusion":s}]
def pages():return {p:True for p in P.PAGES}
class PostDailyTests(TestCase):
    def test_1851_false_success_caught(self):
        r=P.verify(src(),jobs(),f(),pages(),NOW)
        self.assertEqual(r["slot"],"pm")
        self.assertEqual(r["result"],"FAILED_PUBLISHED_DATA_FOR_SLOT")
    def test_pm_actual_collector_fresh(self):
        self.assertTrue(P.verify(src(),jobs("success"),f("2026-12-01T10:10Z"),pages(),NOW)["ok"])
    def test_pm_duplicate_covered_not_collected(self):
        self.assertEqual(P.verify(src(),jobs(),f("2026-12-01T10:10Z"),pages(),NOW)["result"],
                         "COVERED_BY_OTHER_PUBLICATION_DAILY_SKIPPED")
    def test_am_publication_dedup(self):
        self.assertTrue(P.verify(src("2026-12-01T00:51Z"),jobs("success"),f(),pages(),NOW)["ok"])
    def test_failed_collector_stays_red(self):
        self.assertEqual(P.verify(src(),jobs("failure"),f("2026-12-01T10:10Z"),pages(),NOW)["result"],"FAILED_DAILY_COLLECTOR")
    def test_count_mismatch_fails(self):
        v=f("2026-12-01T10:10Z");v["cty/_summary.json"]["t"]["n"]=3
        self.assertFalse(P.verify(src(),jobs("success"),v,pages(),NOW)["ok"])
    def test_list_length_mismatch_fails(self):
        v=f("2026-12-01T10:10Z");v["tenders.json"]["count"]=3
        self.assertFalse(P.verify(src(),jobs("success"),v,pages(),NOW)["ok"])
    def test_missing_html_fails(self):
        p=pages();p[P.PAGES[0]]=False
        self.assertFalse(P.verify(src(),jobs("success"),f("2026-12-01T10:10Z"),p,NOW)["ok"])
    def test_future_date_fails(self):
        self.assertFalse(P.verify(src(),jobs("success"),f("2026-12-03T10:10Z"),pages(),NOW)["ok"])
    def test_weekly_source_only_not_claimed_daily(self):
        self.assertEqual(P.verify(src(),jobs("skipped","success"),f(),pages(),NOW)["result"],"WEEKLY_SOURCE_ONLY_NOT_DAILY")
    def test_failed_run_fails(self):
        self.assertFalse(P.verify(src(conclusion="failure"),jobs("success"),f("2026-12-01T10:10Z"),pages(),NOW)["ok"])
    def test_missing_job_fails(self):
        self.assertFalse(P.verify(src(),[],f("2026-12-01T10:10Z"),pages(),NOW)["ok"])
    def test_workflow_readonly_without_cron(self):
        w=(ROOT/".github/workflows/wmm_post_daily_proof_review.yml").read_text()
        self.assertIn("workflow_run:",w)
        self.assertNotIn("    - cron:",w)
        self.assertNotIn("contents: write",w)
        self.assertIn("post_daily.json",w)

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
    def test_failed_weekly_source_only_does_not_override_upstream_failure(self):
        r=P.verify(src(conclusion="failure"),jobs("skipped","success"),
                   f("2026-12-01T10:10Z"),pages(),NOW)
        self.assertFalse(r["ok"])
        self.assertEqual(r["result"],"FAILED_WORKFLOW_RUN")
        self.assertTrue(r["public_feed_snapshot_fresh_for_slot"])

    def test_weekly_source_only_not_claimed_daily(self):
        self.assertEqual(P.verify(src(),jobs("skipped","success"),f(),pages(),NOW)["result"],"WEEKLY_SOURCE_ONLY_NOT_DAILY")
    def test_failed_run_fails(self):
        self.assertFalse(P.verify(src(conclusion="failure"),jobs("success"),f("2026-12-01T10:10Z"),pages(),NOW)["ok"])
    def test_failed_workflow_can_have_fresh_published_snapshot_but_stays_red(self):
        record=P.verify(src(conclusion="failure"),jobs("failure"),
                        f("2026-12-01T10:10Z"),pages(),NOW)
        self.assertEqual(record["result"],"FAILED_WORKFLOW_RUN")
        self.assertFalse(record["ok"])
        self.assertTrue(record["public_feed_snapshot_fresh_for_slot"])
        self.assertTrue(record["all_feeds_current"])
        self.assertFalse(record["source_run_write_attribution_proven"])
        self.assertEqual(record["data_writes"],0)

    def test_failed_workflow_with_old_snapshot_is_still_old(self):
        record=P.verify(src(conclusion="failure"),jobs("failure"),f(),pages(),NOW)
        self.assertEqual(record["result"],"FAILED_WORKFLOW_RUN")
        self.assertFalse(record["public_feed_snapshot_fresh_for_slot"])
        self.assertFalse(record["ok"])

    def test_missing_job_fails(self):
        self.assertFalse(P.verify(src(),[],f("2026-12-01T10:10Z"),pages(),NOW)["ok"])
    def test_conservative_utc_minus_12_deadline_boundary(self):
        now=dt.datetime(2026,12,1,13,15,tzinfo=P.UTC)
        x={"deadline":"2026-11-30","deadline_at":"2026-11-30T20:00"}
        self.assertTrue(P.passed_deadline(x,now))
        early=dt.datetime(2026,12,1,3,21,tzinfo=P.UTC)
        self.assertFalse(P.passed_deadline(x,early))
        self.assertTrue(P.passed_deadline({"deadline_at":"2026-12-01T00:00:00+09:00"},early))
        self.assertIsNone(P.passed_deadline({},now))
    def test_cache_vs_now_open_counts_separated(self):
        items=[
          {"source":"World Bank","verify":"search","deadline":"2026-11-30","deadline_at":"2026-11-30T20:00"},
          {"source":"World Bank","verify":"search","deadline":"2026-12-05"},
          {"source":"SAM.gov (US)","verify":"partial","stale":True,"deadline":"2026-12-05"},
        ]
        summary=P.quality_snapshot({"tenders.json":{"items":items}},
          {"DAPA (Korea)":{"state":"SUCCESS","data_freshness":"HISTORICAL_SAMPLE","kept":0},
           "SAM.gov (US)":{"coverage":"BOUNDED_PAGES_NOT_ALL_US_NOTICES","coverage_partial":True}},NOW)
        self.assertEqual(summary["cached_nonstale_total"],2)
        self.assertEqual(summary["candidate_unexpired_nonstale"],1)
        self.assertEqual(summary["closed_since_publication_or_at_readback"],1)
        self.assertEqual(summary["stale_labeled"],1)
        self.assertEqual(summary["verification_grades"],{"search":2,"partial":1})
        self.assertEqual(summary["dapa_current_notices"],0)
        self.assertFalse(summary["koneps_current_feed_present"])
        self.assertTrue(summary["sam_partial"])
    def test_koneps_status_and_cached_records_are_independent(self):
        status={"KONEPS (Korea)":{"state":"PARTIAL","last_success":"2026-12-01T10:00Z","coverage_partial":True}}
        a=P.quality_snapshot({"tenders.json":{"items":[]}},status,NOW)
        self.assertTrue(a["koneps_source_status_present"])
        self.assertFalse(a["koneps_current_feed_present"])
        self.assertEqual(a["koneps_state"],"PARTIAL")
        b=P.quality_snapshot({"tenders.json":{"items":[{"source":"KONEPS (Korea)","stale":True}]}},status,NOW)
        self.assertTrue(b["koneps_current_feed_present"])
        self.assertEqual(b["koneps_cached_records"],1)
        self.assertTrue(b["koneps_coverage_partial"])
        self.assertFalse(b["koneps_individual_notice_truth_verified"])
        c=P.quality_snapshot({"tenders.json":{"items":[]}},{"KONEPS":{"state":"SUCCESS"}},NOW)
        self.assertFalse(c["koneps_source_status_present"])
        self.assertEqual(c["koneps_state"],"UNKNOWN")

    def test_missing_deadline_never_claimed_open(self):
        q=P.quality_snapshot({"tenders.json":{"items":[{"verify":"search","source":"World Bank"}]}},{},NOW)
        self.assertEqual(q["unknown_deadline_state"],1)
        self.assertEqual(q["candidate_unexpired_nonstale"],0)
    def test_source_quality_get_has_no_customer_submission(self):
        src=(ROOT/"ops/wmm_post_daily_proof.py").read_text()
        self.assertIn('RAW+"sources_status.json"',src)
        self.assertIn('candidate_unexpired_nonstale',src)
        self.assertNotIn('method="POST"',src)
        self.assertNotIn('contents: write',src)

    def test_workflow_readonly_without_cron(self):
        w=(ROOT/".github/workflows/wmm_post_daily_proof_review.yml").read_text()
        self.assertIn("workflow_run:",w)
        self.assertNotIn("    - cron:",w)
        self.assertNotIn("contents: write",w)
        self.assertIn("post_daily.json",w)

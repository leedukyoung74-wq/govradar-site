"""Zero-network release contract for public redacted sample-verification evidence."""
import datetime as dt
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import publish_verify_samples as P

NOW = dt.datetime(2026,12,2,1,0,tzinfo=dt.timezone.utc)

def manifest(at="2026-12-02T00:25Z"):
    return {"updated":at,"count":1,"items":[{"source":"World Bank","sid":"OP0099999"}]}

def notice(**overrides):
    base={"source":"World Bank", "sid":"OP0099999",
          "url":"https://projects.worldbank.org/en/projects-operations/procurement-detail/OP0099999",
          "url_status":200,"link":"ok","record":"match","verdict":"PASS",
          "site_deadline":"2026-12-10","site_title":"Redacted in public",
          "official_title":"Redacted in public",
          "official_lookups":[{"url":"https://api.example.org/secret?apiKey=SECRET",
                               "response_body":"PRIVATE"}],
          "official_status_raw":"INTERNAL_PRIVATE"}
    base.update(overrides)
    return base

class SafeSamplePublication(unittest.TestCase):
    def test_valid_report_retains_count_not_upstream_traces(self):
        rows,meta=P.prepare([notice()],manifest(),now=NOW)
        self.assertEqual(meta["status"],"PASS")
        self.assertEqual(meta["sample_count"],1)
        self.assertEqual(meta["counts"],{"PASS":1,"FAIL":0,"UNKNOWN":0})
        self.assertEqual(meta["tenders_updated"],"2026-12-02T00:25:00Z")
        self.assertEqual(rows[0]["verdict"],"PASS")
        exposed=json.dumps([rows,meta])
        for bad in ("apiKey","SECRET","PRIVATE","official_lookups",
                    "official_title","site_title","official_status_raw"):
            self.assertNotIn(bad,exposed)
        self.assertTrue(meta["official_source_query_details_excluded"])

    def test_fail_and_unknown_are_preserved_not_rebranded_pass(self):
        rows,meta=P.prepare([notice(verdict="FAIL",record="mismatch"),
                             notice(sid="OP0099998",verdict="UNKNOWN",
                                    url_status=403,link="unconfirmed",
                                    record="unavailable")],
                            manifest(),now=NOW)
        self.assertEqual([r["verdict"] for r in rows],["FAIL","UNKNOWN"])
        self.assertEqual(meta["status"],"FAIL")
        self.assertEqual(meta["counts"],{"PASS":0,"FAIL":1,"UNKNOWN":1})

    def test_empty_sample_is_explicit_failure_not_success(self):
        rows,meta=P.prepare([],manifest(),now=NOW)
        self.assertEqual(rows,[])
        self.assertEqual(meta["status"],"FAIL")
        self.assertEqual(meta["sample_count"],0)

    def test_query_token_and_credentials_are_redacted_not_published(self):
        for url in ("https://projects.worldbank.org/x?apiKey=TOPSECRET",
                    "https://user:password@projects.worldbank.org/x",
                    "https://projects.worldbank.org:4444/x",
                    "https://projects.worldbank.org/x#fragment",
                    "https://api.example.org/x",
                    "http://projects.worldbank.org/x"):
            with self.subTest(url=url):
                rows,meta=P.prepare([notice(url=url)],manifest(),now=NOW)
                self.assertEqual(rows[0]["url"],"")
                self.assertTrue(rows[0]["url_redacted"])
                self.assertEqual(rows[0]["verdict"],"UNKNOWN")
                self.assertEqual(meta["status"],"FAIL")
                self.assertNotIn("TOPSECRET",json.dumps(rows))

    def test_untrusted_source_and_notice_id_block(self):
        for row in (notice(source="Unknown provider"),
                    notice(sid="id with spaces"),
                    notice(sid=None),
                    {"source":"World Bank","sid":"OP", "verdict":"BROKEN"},
                    "not a notice"):
            with self.subTest(row=repr(row)[:35]):
                with self.assertRaises(ValueError):
                    P.prepare([row],manifest(),now=NOW)

    def test_malformed_report_or_tender_count_blocks(self):
        for rows in (None, {}, [notice()]*65):
            with self.subTest(type=type(rows).__name__):
                with self.assertRaises(ValueError):
                    P.prepare(rows,manifest(),now=NOW)
        bad=manifest();bad["count"]=2
        with self.assertRaisesRegex(ValueError,"count_mismatch"):
            P.prepare([notice()],bad,now=NOW)

    def test_old_or_future_manifest_cannot_gain_new_verify_timestamp(self):
        for updated in ("2026-12-01T21:00Z","2026-12-02T01:15Z",
                        "garbage","2026-12-02T00:25"):
            with self.subTest(updated=updated):
                with self.assertRaises(ValueError):
                    P.prepare([notice()],manifest(updated),now=NOW)

    def test_newer_verification_evidence_wins(self):
        candidate={"checked_at":"2026-12-02T01:00:00Z"}
        self.assertFalse(P.should_publish(candidate,candidate))
        self.assertFalse(P.should_publish({"checked_at":"2026-12-02T01:00:01Z"},candidate))
        self.assertTrue(P.should_publish({"checked_at":"2026-12-01T23:55:00Z"},candidate))
        self.assertTrue(P.should_publish({"garbled":"unknown"},candidate))

    def test_detached_worktree_publishes_only_sanitized_evidence_to_local_bare_git(self):
        def git(*args):
            return subprocess.run(["git",*map(str,args)],check=True,
                                  text=True,capture_output=True).stdout.strip()
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);remote=root/"remote.git";checkout=root/"data_branch"
            git("init","--bare",remote)
            git("clone",remote,checkout)
            git("-C",checkout,"checkout","-b","data")
            git("-C",checkout,"config","user.name","Offline QA")
            git("-C",checkout,"config","user.email","qa@example.invalid")
            (checkout/"feeds").mkdir()
            (checkout/"feeds"/"tenders.json").write_text(
                json.dumps(manifest()),encoding="utf8")
            (checkout/"feeds"/"verify_samples.json").write_text(
                json.dumps([notice()]),encoding="utf8")
            git("-C",checkout,"add",".")
            git("-C",checkout,"commit","-m","fixture")
            git("-C",checkout,"push","-u","origin","data")
            meta=P.publish(checkout,now=NOW)
            self.assertEqual(meta["status"],"PASS")
            published=json.loads(git("--git-dir",remote,"show",
                                     "data:feeds/verify_samples.json"))
            remote_meta=json.loads(git("--git-dir",remote,"show",
                                      "data:feeds/verify_samples_meta.json"))
            self.assertEqual(remote_meta["status"],"PASS")
            self.assertEqual(len(published),1)
            self.assertEqual(published[0]["verdict"],"PASS")
            self.assertNotIn("official_lookups",str(published))
            self.assertNotIn("SECRET",str(published))
            self.assertTrue((root/"review-evidence"/
                             "verified_samples_safe.json").is_file())
            again=P.publish(checkout,now=NOW)
            self.assertEqual(again["status"],"PASS")
            self.assertEqual(git("--git-dir",remote,"rev-list","--count","data"),"2")

    def test_newer_remote_tender_catalogue_blocks_old_sample_evidence(self):
        def git(*args):
            return subprocess.run(["git",*map(str,args)],check=True,
                                  text=True,capture_output=True).stdout.strip()
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);remote=root/"remote.git";checkout=root/"data_branch"
            git("init","--bare",remote);git("clone",remote,checkout)
            git("-C",checkout,"checkout","-b","data")
            git("-C",checkout,"config","user.name","Offline QA")
            git("-C",checkout,"config","user.email","qa@example.invalid")
            (checkout/"feeds").mkdir()
            (checkout/"feeds"/"tenders.json").write_text(
                json.dumps(manifest()),encoding="utf8")
            (checkout/"feeds"/"verify_samples.json").write_text(
                json.dumps([notice()]),encoding="utf8")
            git("-C",checkout,"add",".")
            git("-C",checkout,"commit","-m","fixture")
            git("-C",checkout,"push","-u","origin","data")
            # Local sample comes from an older, but individually still recent,
            # catalogue while the public branch already has newer tenders.
            (checkout/"feeds"/"tenders.json").write_text(
                json.dumps(manifest("2026-12-02T00:20Z")),encoding="utf8")
            with self.assertRaisesRegex(
                    ValueError,"source_catalogue_changed_before_sample_persist"):
                P.publish(checkout,now=NOW)
            self.assertEqual(git("--git-dir",remote,"rev-list","--count","data"),"1")

    def test_workflow_only_persists_after_primary_publish(self):
        wf=(ROOT/".github"/"workflows"/"feeds.yml").read_text(encoding="utf8")
        self.assertIn("tools/publish_verify_samples.py data_branch",wf)
        self.assertIn("steps.publish_feeds.outcome == 'success'",wf)
        self.assertIn("always() && inputs.task == 'daily'",wf)
        self.assertIn("review-evidence/verified_samples_safe.json",wf)
        # No UNSANITIZED post-publish source traces in build artifacts.
        self.assertNotIn("            data_branch/feeds/verify_samples.json",wf)

if __name__=="__main__":
    unittest.main()

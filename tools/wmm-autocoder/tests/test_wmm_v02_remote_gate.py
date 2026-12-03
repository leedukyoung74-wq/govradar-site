"""Remote issue approval remains valid from claim through local commit."""
from __future__ import annotations
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

FILE=Path(__file__).resolve().parents[1]/"tools/wmm_local_autocoder.py"
spec=importlib.util.spec_from_file_location("wmm_remote_gate",FILE)
M=importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)
REMOTE="leedukyoung74-wq/govradar-site"


def git(repo,*args):
    return subprocess.run(["git",*args],cwd=repo,check=True,capture_output=True,text=True).stdout.strip()


class RemoteIssueGate(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.repo=Path(self.temp.name)/"repo"
        self.repo.mkdir()
        git(self.repo,"init","-q")
        (self.repo/"tools").mkdir()
        (self.repo/"tools/demo.py").write_text("X = 1\n",encoding="utf-8")
        git(self.repo,"add",".")
        git(self.repo,"-c","user.name=QA","-c","user.email=qa@localhost","commit","-qm","seed")
        git(self.repo,"remote","add","origin",f"https://github.com/{REMOTE}.git")
        self.state=Path(self.temp.name)/"state"
        self.order={"id":"GH-000487","instruction":"Change X variable from 1 to 42 and do not touch other files.",
                    "allowed_files":["tools/demo.py"],"test_mode":"static"}
        self.original_order={**self.order,"id":"WMM-PILOT-20261203-001"}
        self.doc={"number":487,"state":"open", "html_url":f"https://github.com/{REMOTE}/issues/487",
                  "title":"[WMM-AUTOCODE] Valid pilot", "user":{"login":"leedukyoung74-wq"},
                  "body":json.dumps({"schema":"WMM_LOCAL_WORKORDER_V1","approved":True,
                                     "order":self.original_order})}

    def tearDown(self):
        git(self.repo,"worktree","prune")
        self.temp.cleanup()

    def test_source_match_verified(self):
        with patch.object(M,"fetch_github_json",return_value=self.doc) as get:
            M.verify_live_issue(self.repo,REMOTE,self.order["id"],self.order)
        self.assertIn("/issues/487",get.call_args.args[0])

    def test_closure_blocks_even_if_queued(self):
        doc={**self.doc,"state":"closed"}
        with patch.object(M,"fetch_github_json",return_value=doc):
            with self.assertRaisesRegex(M.Blocked,"NO_LONGER_AUTHORIZED"):
                M.verify_live_issue(self.repo,REMOTE,self.order["id"],self.order)

    def test_owner_changed_blocks(self):
        doc={**self.doc,"user":{"login":"outsider"}}
        with patch.object(M,"fetch_github_json",return_value=doc):
            with self.assertRaisesRegex(M.Blocked,"NO_LONGER_AUTHORIZED"):
                M.verify_live_issue(self.repo,REMOTE,self.order["id"],self.order)

    def test_revoked_approval_blocks(self):
        body=json.loads(self.doc["body"]);body["approved"]=False
        doc={**self.doc,"body":json.dumps(body)}
        with patch.object(M,"fetch_github_json",return_value=doc):
            with self.assertRaisesRegex(M.Blocked,"GITHUB_APPROVAL_REVOKED"):
                M.verify_live_issue(self.repo,REMOTE,self.order["id"],self.order)

    def test_changed_scope_blocks(self):
        body=json.loads(self.doc["body"])
        body["order"]["allowed_files"]=["tools/elsewhere.py"]
        doc={**self.doc,"body":json.dumps(body)}
        with patch.object(M,"fetch_github_json",return_value=doc):
            with self.assertRaisesRegex(M.Blocked,"CHANGED_SINCE_INTAKE"):
                M.verify_live_issue(self.repo,REMOTE,self.order["id"],self.order)

    def test_remote_order_must_revalidate_before_execution(self):
        db=M.db_connect(self.state)
        try:
            self.assertEqual(M.submit(db,self.order),"QUEUED")
            doc={**self.doc,"state":"closed"}
            with patch.object(M,"fetch_github_json",return_value=doc),patch.object(M,"execute") as execute:
                receipt=M.once(db,self.repo,self.state,github_repo=REMOTE)
            self.assertEqual(receipt["status"],"HOLD")
            self.assertIn("NO_LONGER_AUTHORIZED",receipt["block_reason"])
            execute.assert_not_called()
        finally:
            db.close()

    def test_commit_time_revocation_blocks_after_review_and_tests(self):
        checks=[]
        def precommit():
            checks.append(1)
            raise M.Blocked("GITHUB_ISSUE_CLOSED_AFTER_REVIEW")
        def models(model,prompt,schema):
            if model==M.CODER:
                return {"summary":"update X","edits":[{"path":"tools/demo.py","content":"X = 42\n"}]}
            return {"approved":True,"reason":"reviewed"}
        result=M.execute(self.order,self.repo,self.state,model_call=models,require_models=False,precommit_gate=precommit)
        self.assertEqual(checks,[1])
        self.assertEqual(result["status"],"HOLD")
        self.assertEqual(result["block_reason"],"GITHUB_ISSUE_CLOSED_AFTER_REVIEW")
        self.assertNotIn("commit",result)

    def test_cursor_saved_and_used_for_incremental_poll(self):
        db=M.db_connect(self.state)
        try:
            pages=[]
            def get(url):
                pages.append(url)
                return []
            with patch.object(M,"fetch_github_json",side_effect=get):
                M.ingest_github_issues(db,self.repo,REMOTE)
                M.ingest_github_issues(db,self.repo,REMOTE)
            self.assertEqual(len(pages),2)
            self.assertNotIn("&since=",pages[0])
            self.assertIn("&since=",pages[1])
            self.assertTrue(db.execute("SELECT checked_at FROM sync_state").fetchone()[0])
        finally:
            db.close()

    def test_untrusted_domain_no_live_issue_fetch(self):
        git(self.repo,"remote","set-url","origin","https://example.net/leedukyoung74-wq/govradar-site")
        with patch.object(M,"fetch_github_json") as get:
            with self.assertRaisesRegex(M.Blocked,"GITHUB_ORIGIN_MISMATCH"):
                M.verify_live_issue(self.repo,REMOTE,self.order["id"],self.order)
            get.assert_not_called()

if __name__=="__main__":unittest.main()

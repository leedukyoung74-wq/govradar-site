"""v0.7: canonical provenance and fail-closed GitHub HTTP intake."""
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

FILE = Path(__file__).resolve().parents[1] / "tools" / "wmm_local_autocoder.py"
spec = importlib.util.spec_from_file_location("wmm_v07_provenance", FILE)
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)
REMOTE = "leedukyoung74-wq/govradar-site"


def git(folder, *args):
    return subprocess.run(["git", *args], cwd=folder, check=True,
                          capture_output=True, text=True).stdout.strip()


class VerifiedPolling(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q")
        (self.repo / "tools").mkdir()
        (self.repo / "tools" / "seed.py").write_text("A=1\n", encoding="utf-8")
        git(self.repo, "add", ".")
        git(self.repo, "-c", "user.name=QA", "-c", "user.email=qa@example.invalid", "commit", "-qm", "seed")
        git(self.repo, "remote", "add", "origin", f"https://github.com/{REMOTE}.git")
        self.db = M.db_connect(self.root / "state")
        self.doc = {"number": 487, "state": "open", "title": "[WMM-AUTOCODE] correct",
                    "html_url": f"https://github.com/{REMOTE}/issues/487",
                    "user": {"login": "leedukyoung74-wq"},
                    "body": json.dumps({"schema": "WMM_LOCAL_WORKORDER_V1", "approved": True,
                                        "order": {"id": "WMM-TEST-001",
                                                  "instruction": "Change one checked file with safe offline Python code.",
                                                  "allowed_files": ["tools/seed.py"], "test_mode": "static"}})}

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def fetch(self, docs):
        with patch.object(M, "fetch_github_json", return_value=docs):
            return M.ingest_github_issues(self.db, self.repo, REMOTE)

    def test_full_http_json_to_sqlite_issue_intake_without_other_work(self):
        class FakeOpener:
            def open(self, req, timeout):
                return io.BytesIO(json.dumps([self.self_good, self.self_bad]).encode("utf-8"))
        opener = FakeOpener()
        opener.self_good = self.doc
        opener.self_bad = {**self.doc, "number": 488}  # canonical link still 487
        with patch.object(M.request, "build_opener", return_value=opener):
            result = M.ingest_github_issues(self.db, self.repo, REMOTE)
        self.assertEqual(result, {"queued": 1, "conflicts": 0})
        self.assertEqual(self.db.execute("SELECT id FROM orders").fetchall(), [("GH-000487",)])

    def test_full_provenance_accepted(self):
        self.assertEqual(self.fetch([self.doc]), {"queued": 1, "conflicts": 0})
        self.assertEqual(self.db.execute("SELECT count(*) FROM orders").fetchone()[0], 1)

    def test_missing_or_wrong_canonical_url_never_enters_queue(self):
        for url in (None, "https://evil.invalid/issues/487", f"https://github.com/{REMOTE}/issues/488"):
            with self.subTest(url=url):
                self.assertEqual(self.fetch([{**self.doc, "html_url": url}])["queued"], 0)
                self.assertEqual(self.db.execute("SELECT count(*) FROM orders").fetchone()[0], 0)

    def test_closed_issue_never_enters_queue(self):
        self.assertEqual(self.fetch([{**self.doc, "state": "closed"}])["queued"], 0)
        self.assertEqual(self.db.execute("SELECT count(*) FROM orders").fetchone()[0], 0)

    def test_number_mismatch_and_pull_request_rejected(self):
        for item in ({**self.doc,"number": 488}, {**self.doc,"pull_request":{"url":"pr"}}):
            with self.subTest(item=item):
                self.assertEqual(self.fetch([item])["queued"], 0)
                self.assertEqual(self.db.execute("SELECT count(*) FROM orders").fetchone()[0], 0)

    def test_revoked_or_wrong_author_ignored(self):
        for item in ({**self.doc, "user":{"login":"other"}},
                     {**self.doc, "body": self.doc["body"].replace('"approved": true', '"approved": false')}):
            with self.subTest(item=item):
                self.assertEqual(self.fetch([item])["queued"], 0)

    def test_changed_open_valid_revision_quarantines_pending(self):
        self.assertEqual(self.fetch([self.doc])["queued"], 1)
        revised = json.loads(self.doc["body"])
        revised["order"]["instruction"] = "A genuinely different instruction to modify the test only."
        self.assertEqual(self.fetch([{**self.doc,"body":json.dumps(revised)}])["conflicts"], 1)
        self.assertIsNone(M.claim(self.db))


class CanonicalHTTP(unittest.TestCase):
    def test_rejects_non_github_hosts_and_other_endpoints_without_network(self):
        for url in ("http://api.github.com/repos/a/b/issues/1",
                    "https://evil.invalid/repos/a/b/issues/1",
                    "https://api.github.com/user",
                    "https://api.github.com/repos/a/b/issues/1?secret=1",
                    "https://api.github.com/repos/a/b/issues?page=9"):
            with self.subTest(url=url), patch.object(M.request, "build_opener") as build:
                with self.assertRaises(M.Blocked):
                    M.fetch_github_json(url)
                build.assert_not_called()

    def test_disables_proxy_and_redirects(self):
        class Response(io.BytesIO):
            def __enter__(self): return self
            def __exit__(self, *args): self.close()
        class Opener:
            def open(self, req, timeout):
                self.url = req.full_url
                self.method = req.get_method()
                return Response(b'[{"state":"open"}]')
        opener = Opener()
        with patch.object(M.request, "build_opener", return_value=opener) as build:
            result = M.fetch_github_json("https://api.github.com/repos/a/b/issues?state=open&per_page=100&page=1")
        self.assertEqual(result, [{"state":"open"}])
        self.assertTrue(opener.url.startswith("https://api.github.com/"))
        self.assertEqual(opener.method, "GET")
        handler = [x for x in build.call_args.args if isinstance(x, M.request.HTTPRedirectHandler)][0]
        with self.assertRaisesRegex(M.Blocked, "GITHUB_REDIRECT_DENIED"):
            handler.redirect_request(None, None, 302, "Moved", {}, "https://evil.invalid/")
        proxies = [x for x in build.call_args.args if isinstance(x, M.request.ProxyHandler)][0]
        self.assertEqual(proxies.proxies, {})

    def test_oversized_response_rejected(self):
        class FakeOpener:
            def open(self, req, timeout):
                return io.BytesIO(b'x'*3000001)
        with patch.object(M.request, "build_opener", return_value=FakeOpener()):
            with self.assertRaisesRegex(M.Blocked, "GITHUB_RESPONSE_TOO_LARGE"):
                M.fetch_github_json("https://api.github.com/repos/a/b/issues/1")

    def test_valid_single_issue_endpoint(self):
        class FakeOpener:
            def open(self, req, timeout):
                return io.BytesIO(b'{"state":"open"}')
        with patch.object(M.request,"build_opener",return_value=FakeOpener()):
            self.assertEqual(M.fetch_github_json("https://api.github.com/repos/a/b/issues/487"), {"state":"open"})

if __name__ == "__main__":
    unittest.main()

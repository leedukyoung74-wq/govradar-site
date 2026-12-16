import copy
import datetime as dt
import pathlib
import subprocess
import sys
import tempfile
import unittest
import urllib.error
from unittest.mock import Mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import source_health as sh
import source_health_state as state
from test_source_health import NOW, catalog, registry


def good(url):
    if "procnotices" in url:
        return 200, "text/plain", b'{"procnotices":[{"id":"1"}]}'
    return 200, "text/plain", b'{"projects":{"one":{"id":"1"}}}'


def report(now=NOW, previous=None, transport=good):
    return sh.run(catalog(), registry(), previous or {}, now, True, transport, Mock())


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], stderr=subprocess.PIPE).decode().strip()


def commit(repo, path, payload):
    p = pathlib.Path(repo) / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(payload, encoding="utf-8")
    git(repo, "add", "--", path)
    git(repo, "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-m", "fixture")


class StateTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name)
        self.remote = self.root / "remote.git"
        self.a = self.root / "a"
        subprocess.run(["git", "init", "--bare", "--initial-branch=data", str(self.remote)], check=True, capture_output=True)
        subprocess.run(["git", "clone", str(self.remote), str(self.a)], check=True, capture_output=True)
        self.seed = state.envelope(report())
        import json
        commit(self.a, state.STATE_PATH, json.dumps(self.seed))
        commit(self.a, "feeds/unrelated.json", '{"version":1}')
        git(self.a, "push", "origin", "data")

    def clone(self, name):
        dest = self.root / name
        subprocess.run(["git", "clone", str(self.remote), str(dest)], check=True, capture_output=True)
        return dest

    def prepare(self, repo, now, transport=good):
        return state.prepare(repo, catalog(), registry(), self.root / "report.json",
                             self.root / "candidate.json", now, transport, Mock())

    def test_fresh_checkout_preserves_rate_limit_and_actual_check_time(self):
        def limited(url):
            if "procnotices" in url:
                raise urllib.error.HTTPError(url,429,"",{"Retry-After":"172800"},None)
            return good(url)
        one = self.prepare(self.a, NOW+dt.timedelta(hours=1), limited)
        self.assertEqual(state.publish(self.a, one), "PERSISTED")
        b = self.clone("b")
        t = Mock(side_effect=good)
        two = self.prepare(b, NOW+dt.timedelta(hours=2), t)
        t.assert_not_called()
        row = two["report"]["sources"][sh.PILOT[0][0]]
        prior = one["report"]["sources"][sh.PILOT[0][0]]
        self.assertEqual(row["attempts"],0)
        self.assertEqual(row["checked_at"],prior["checked_at"])
        self.assertEqual(row["defer_until"],prior["defer_until"])
        self.assertEqual(row["last_good_sha256"],prior["last_good_sha256"])
        self.assertEqual(state.publish(b,two),"PERSISTED")

    def test_persisted_host_defer_rejects_forged_sibling_request(self):
        def limited(url):
            raise urllib.error.HTTPError(url,429,"",{"Retry-After":"172800"},None)
        first = self.prepare(self.a,NOW+dt.timedelta(hours=1),limited)
        self.assertEqual(state.publish(self.a,first),"PERSISTED")
        b=self.clone("b")
        next_state=self.prepare(b,NOW+dt.timedelta(hours=2),Mock(side_effect=AssertionError("no request")))
        altered=copy.deepcopy(next_state["report"])
        sibling=altered["sources"][sh.PILOT[1][0]]
        sibling["attempts"]=1
        with self.assertRaisesRegex(ValueError,"host defer"):
            state.check_transition(first,state.envelope(altered,first["sha256"]))

    def test_daily_http_cooldown_persists_across_fresh_checkout(self):
        import source_host_guard as guard
        from unittest.mock import patch
        file=self.root/"daily.json"
        observed=NOW+dt.timedelta(hours=1)
        with patch.dict(guard.os.environ,{"WMM_SOURCE_STATE_REPO":str(self.a),"WMM_SOURCE_RUN_COOLDOWN":str(file)}):
            guard.observe_http_error(sh.PILOT[0][1],urllib.error.HTTPError(sh.PILOT[0][1],429,"",{"Retry-After":"172800"},None),observed)
        self.assertEqual(guard.persist_local(self.a,file,observed+dt.timedelta(seconds=1)),"PERSISTED")
        b=self.clone("b")
        current=state.read_committed(b)
        for sid,row in current["report"]["sources"].items():
            self.assertEqual(row["cooldown_origin"],"DAILY_HTTP_ERROR")
            self.assertEqual(row["last_good_sha256"],self.seed["report"]["sources"][sid]["last_good_sha256"])
            self.assertEqual(row["checked_at"],self.seed["report"]["sources"][sid]["checked_at"])
            self.assertEqual(row["attempts"],0)
        t=Mock(side_effect=AssertionError("no network"))
        self.prepare(b,observed+dt.timedelta(hours=1),t)
        t.assert_not_called()

    def test_preserves_concurrent_unrelated_commit_and_primary_checkout(self):
        candidate = self.prepare(self.a,NOW+dt.timedelta(hours=1))
        b = self.clone("b")
        commit(b,"feeds/unrelated.json",'{"version":2}')
        git(b,"push","origin","data")
        (self.a / "local-note.txt").write_text("untouched")
        old_head = git(self.a,"rev-parse","HEAD")
        self.assertEqual(state.publish(self.a,candidate),"PERSISTED")
        c=self.clone("c")
        self.assertEqual((c/"feeds/unrelated.json").read_text(),'{"version":2}')
        self.assertEqual(state.read_committed(c)["sha256"],candidate["sha256"])
        self.assertEqual(git(self.a,"rev-parse","HEAD"),old_head)
        self.assertEqual((self.a/"local-note.txt").read_text(),"untouched")
        self.assertEqual(git(c,"diff-tree","--no-commit-id","--name-only","-r","HEAD"),state.STATE_PATH)

    def test_concurrent_newer_state_cannot_be_overwritten(self):
        older = self.prepare(self.a,NOW+dt.timedelta(hours=1))
        b=self.clone("b")
        newer = self.prepare(b,NOW+dt.timedelta(hours=2))
        self.assertEqual(state.publish(b,newer),"PERSISTED")
        with self.assertRaisesRegex(ValueError,"concurrently"):
            state.publish(self.a,older)
        self.assertEqual(state.read_committed(self.clone("c"))["sha256"],newer["sha256"])

    def test_same_candidate_idempotent(self):
        candidate=self.prepare(self.a,NOW+dt.timedelta(hours=1))
        self.assertEqual(state.publish(self.a,candidate),"PERSISTED")
        self.assertEqual(state.publish(self.a,candidate),"ALREADY_CURRENT")

    def test_missing_state_blocks_before_network(self):
        git(self.a,"rm",state.STATE_PATH)
        git(self.a,"-c","user.name=Test","-c","user.email=test@example.invalid","commit","-m","delete")
        t=Mock(side_effect=AssertionError("no request"))
        with self.assertRaisesRegex(ValueError,"missing"):
            self.prepare(self.a,NOW+dt.timedelta(hours=1),t)
        t.assert_not_called()

    def test_corrupt_state_blocks_before_network(self):
        import json
        bad=copy.deepcopy(self.seed)
        bad["report"]["sources"][sh.PILOT[0][0]]["last_good_sha256"]="0"*64
        commit(self.a,state.STATE_PATH,json.dumps(bad))
        t=Mock(side_effect=AssertionError("no request"))
        with self.assertRaisesRegex(ValueError,"checksum"):
            self.prepare(self.a,NOW+dt.timedelta(hours=1),t)
        t.assert_not_called()

    def test_nonmonotonic_clock_and_tampered_evidence_rejected(self):
        with self.assertRaisesRegex(ValueError,"non-monotonic"):
            self.prepare(self.a,NOW)
        def failed(url):
            raise TimeoutError()
        candidate=self.prepare(self.a,NOW+dt.timedelta(hours=1),failed)
        altered=copy.deepcopy(candidate["report"])
        altered["sources"][sh.PILOT[0][0]]["last_good_sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"modified"):
            state.check_transition(self.seed,state.envelope(altered,self.seed["sha256"]))

    def test_missing_or_invalid_publication_guard_rejected(self):
        bad=copy.deepcopy(self.seed["report"])
        bad["sources"][sh.PILOT[0][0]]["publication_approved"]=True
        with self.assertRaises(ValueError):
            state.envelope(bad)

    def test_prepare_without_persist_never_changes_remote(self):
        candidate=self.prepare(self.a,NOW+dt.timedelta(hours=1))
        self.assertNotEqual(candidate["sha256"],self.seed["sha256"])
        self.assertEqual(state.read_committed(self.clone("b"))["sha256"],self.seed["sha256"])


if __name__ == "__main__":
    unittest.main()

"""Live board accepts valid empty official snapshot without erasing last-good on invalid feed.

The overlay now has separate disaster and editorial source clocks. Run the exact
embedded JavaScript in Node (when present); do not test a detached obsolete guard.
No network, production writes, or live deployment.
"""
import importlib.util
from pathlib import Path
import json
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "tools" / "live_page.py"
spec = importlib.util.spec_from_file_location("live_snapshot_empty_guard", SOURCE)
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)
START = M.JS.index("(function(H){")
END = M.JS.index("})(a[2]);", START) + len("})(a[2]);")
SCRIPT = M.JS[START:END]


def evaluate(h):
    if not shutil.which("node"):
        raise unittest.SkipTest("Node missing; source contract still checked")
    d = {
        "upd": "2026-12-01T08:00",
        "editorialUpdated": "2026-12-01T08:00+09:00",
        "cen": {}, "hot": [], "sum": {"ko": "old", "en": "old"},
        "dis": [{"k": "quake"}], "epi": [{"k": "epidemic"}],
        "ast": [{"k": "asteroid"}], "pts": [], "ctry": []
    }
    js = ("var D=" + json.dumps(d) + ";var a=[null,null,"
          + json.dumps(h) + "];" + SCRIPT + "\n"
          + "console.log(JSON.stringify([D.dis.length,D.epi.length,D.ast.length]));")
    p = subprocess.run(["node", "-e", js], capture_output=True,
                       text=True, check=True, timeout=15)
    return json.loads(p.stdout)


class LiveEmptySnapshotTests(unittest.TestCase):
    def test_static_empty_array_is_not_mistaken_for_no_payload(self):
        body = SOURCE.read_text(encoding="utf-8")
        self.assertIn("var canDisaster=Array.isArray(H.disasters)", body)
        self.assertIn("D.dis=dis;D.epi=epi;D.ast=ast", body)
        self.assertNotIn("if(dis.length||epi.length)", body)
        got = evaluate({"disasters_checked": "2026-12-02T10:00",
                        "disasters": []})
        self.assertEqual(got, [0, 0, 0])

    def test_missing_payload_does_not_erase_static_backup(self):
        for h in (
            {"disasters_checked": "2026-12-02T10:00"},
            {"disasters_checked": "2026-12-02T10:00", "disasters": None},
            {"disasters_checked": "2026-12-02T10:00", "disasters": [None]},
            {"disasters_checked": "malformed", "disasters": []},
            {"disasters_checked": "2026-11-30T09:00", "disasters": []},
        ):
            with self.subTest(h=h):
                self.assertEqual(evaluate(h), [1, 1, 1])

    def test_failed_source_zero_live_events_are_not_declared_all_clear(self):
        body = SOURCE.read_text(encoding="utf-8")
        self.assertIn('sourceErrors?F0[9]+" · "+F0[7]:F0[5]', body)
        self.assertIn('var P0X={"ko"', body)
        for lang in ('"ar":[', '"vi":[', '"id":['):
            self.assertIn(lang, body)


if __name__ == "__main__":
    unittest.main()

"""Live radar must never re-label historic USGS oceanic flag as an active tsunami warning.

Checks generated static /live/data.json rows and raw-hazards overlay using
the actual in-repo JS snippet in Node when available. No live HTTP or writes.
"""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("live_page_legacy_usgs_qa", ROOT/"tools"/"live_page.py")
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)


class LivePageUSGSFlagTruth(unittest.TestCase):
    def test_prebuilt_data_normalizes_legacy_usgs(self):
        old = {"kind": "tsunami", "src": "USGS", "date": "12-02",
               "iso": "US", "ko": "USGS: 해일 경보 지진 — M5.2 Alaska",
               "en": "USGS: M5.2 Alaska",
               "url": "https://earthquake.usgs.gov/earthquakes/eventpage/test"}
        r = MOD.disaster_row(old)
        self.assertEqual(r["k"], "quake")
        self.assertNotIn("해일 경보 지진", r["ko"])
        self.assertIn("쓰나미 경보를 확인할 수 없음", r["ko"])
        self.assertIn("does not confirm a tsunami warning", r["en"])
        self.assertEqual(r["u"], old["url"])
        self.assertEqual(r["d"], old["date"])

    def test_gdacs_tsunami_remains_tsunami(self):
        row = MOD.disaster_row({"kind": "tsunami", "src": "GDACS",
                                "ko": "GDACS alert", "en": "GDACS alert"})
        self.assertEqual(row["k"], "tsunami")
        self.assertNotIn("USGS", row["en"])

    def test_current_usgs_quake_not_double_annotated(self):
        row = MOD.disaster_row({"kind": "quake", "src": "USGS",
                                "ko": "USGS: 지진 — M6.0", "en": "USGS: M6.0"})
        self.assertEqual(row["k"], "quake")
        self.assertNotIn("쓰나미 경보를 확인", row["ko"])

    def test_actual_dynamic_overlay_js_normalizes_only_legacy_usgs(self):
        js = MOD.JS
        begin = js.index("(function(H){")
        finish = js.index("})(a[2]);", begin) + len("})(a[2]);")
        snippet = js[begin:finish]
        self.assertIn('d.src==="USGS"&&d.kind==="tsunami"', snippet)
        self.assertIn("D.dis=dis;D.epi=epi;D.ast=ast", snippet)
        if not shutil.which("node"):
            self.skipTest("Node unavailable: source assertion complete")
        cases = [
            {
                "kind": "tsunami", "src": "USGS", "ko": "해일 경보 지진 — M5.2",
                "en": "M5.2 Alaska", "date": "12-02", "iso": "US"
            },
            {
                "kind": "tsunami", "src": "GDACS", "ko": "GDACS tsunami",
                "en": "GDACS tsunami", "date": "12-02", "iso": "JP"
            },
        ]
        d = {
            "upd": "2026-12-01T09:00", "editorialUpdated": "2026-12-01T09:00+09:00",
            "hot": [], "dis": [], "epi": [], "ast": [], "ctry": [],
            "cen": {}, "pts": [], "sum": {"ko": "prior", "en": "prior"}
        }
        h = {"disasters_checked": "2026-12-02T15:00", "disasters": cases}
        code = (
            "var D=" + json.dumps(d, ensure_ascii=False) + ";"
            "var a=[null,null," + json.dumps(h, ensure_ascii=False) + "];"
            + snippet +
            "console.log(JSON.stringify({dis:D.dis,epi:D.epi,ast:D.ast}));"
        )
        p = subprocess.run(["node", "-e", code], capture_output=True,
                           text=True, timeout=15, check=True)
        out = json.loads(p.stdout)
        self.assertEqual(len(out["dis"]), 2)
        self.assertEqual(out["dis"][0]["k"], "quake")
        self.assertNotIn("해일 경보 지진", out["dis"][0]["ko"])
        self.assertIn("check NOAA", out["dis"][0]["en"])
        self.assertEqual(out["dis"][1]["k"], "tsunami")
        self.assertEqual(out["epi"], [])


if __name__ == "__main__":
    unittest.main()

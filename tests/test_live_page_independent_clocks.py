"""P0: disaster source clock and editorial clock are independent.
Execute the exact live JS overlay in Node with offline fixtures.
No external API calls, downloads, deployment or production mutation.
"""
import datetime as dt
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("live_page_stream_clocks", ROOT / "tools" / "live_page.py")
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)
BEGIN = "(function(H){"
END = "})(a[2]);"
JS = M.JS[M.JS.index(BEGIN):M.JS.index(END, M.JS.index(BEGIN)) + len(END)]


def baseline():
    return {
        "upd": "2026-12-02T10:00",
        "editorialUpdated": "2026-12-02T12:00+09:00",
        "cupd": "2026-11-30T12:00+09:00",
        "sum": {"ko": "기존 근거 검증된 해설", "en": "Established editorial"},
        "hot": [
            {"iso": "KR", "ko": "previous editorial", "en": "previous editorial",
             "lv": "watch", "f": [], "origin": "editorial"},
            {"iso": "JP", "ko": "independent conflict", "en": "baseline conflict",
             "lv": "watch", "f": [], "origin": "conflict"},
        ],
        "dis": [{"k": "quake", "iso": "KR", "ko": "known source event",
                 "en": "known source event"}],
        "epi": [{"k": "epidemic", "iso": "JP", "ko": "old epidemic",
                 "en": "old epidemic"}],
        "ast": [{"k": "asteroid", "en": "old asteroid"}],
        "ctry": [],
        "cen": {"KR": [37, 127], "JP": [36, 139], "US": [38, -122]},
        "pts": [
            {"r": "hot-0"}, {"r": "hot-1"}, {"r": "dis-0"},
            {"r": "epi-0"}, {"r": "all-0"},
        ],
    }


def overlay(H, D=None):
    if not shutil.which("node"):
        raise unittest.SkipTest("Node unavailable; source gate still checked")
    script = ("var D=" + json.dumps(D or baseline(), ensure_ascii=False) + ";"
              + "var a=[null,null," + json.dumps(H, ensure_ascii=False) + "];"
              + JS + "\nconsole.log(JSON.stringify(D));")
    p = subprocess.run(["node", "-e", script], cwd=ROOT, timeout=15,
                       capture_output=True, text=True)
    if p.returncode:
        raise AssertionError("actual overlay JS failed: " + p.stderr[:1500])
    return json.loads(p.stdout.strip())


class IndependentSourceClocks(unittest.TestCase):
    def test_missing_hotspots_must_not_block_new_disaster_snapshot(self):
        h = {"disasters_checked": "2026-12-02T13:00",
             "disasters": [{"kind": "quake", "src": "USGS",
                            "iso": "US", "ko": "M6.1 new", "en": "M6.1 new"}]}
        d = overlay(h)
        self.assertEqual(d["dis"][0]["en"], "M6.1 new")
        self.assertEqual(d["upd"], "2026-12-02T13:00")
        self.assertEqual(d["editorialUpdated"], "2026-12-02T12:00+09:00")
        self.assertEqual(d["sum"]["en"], "Established editorial")
        self.assertIn("all-0", [p["r"] for p in d["pts"]])

    def test_stale_editorial_must_not_override_newer_summary(self):
        h = {"disasters_checked": "2026-12-02T15:00+09:00",
             "editorial_updated": "2026-12-01T09:00+09:00",
             "summary_ko": "오래된 해설을 최신으로 덮어쓰기 금지",
             "hotspots": [{"iso": "US", "ko": "old", "en": "old"}],
             "disasters": [{"kind": "tsunami", "src": "USGS",
                            "iso": "US", "ko": "USGS: 해일 경보 지진 — synthetic",
                            "en": "synthetic"}]}
        d = overlay(h)
        self.assertEqual(d["dis"][0]["k"], "quake")
        self.assertNotIn("해일 경보 지진", d["dis"][0]["ko"])
        self.assertEqual(d["hot"][0]["iso"], "KR")
        self.assertEqual(d["sum"]["ko"], "기존 근거 검증된 해설")
        self.assertEqual(d["editorialUpdated"], "2026-12-02T12:00+09:00")

    def test_fresh_editorial_can_update_with_older_disaster_snapshot(self):
        h = {"disasters_checked": "2026-12-02T09:59",
             "editorial_updated": "2026-12-02T13:15+09:00",
             "summary_ko": "새 근거 검증 해설", "summary_en": "New verified summary",
             "hotspots": [{"iso": "US", "ko": "New editorial", "en": "New editorial"}],
             "disasters": []}
        d = overlay(h)
        self.assertEqual(d["sum"]["ko"], "새 근거 검증 해설")
        self.assertEqual(d["dis"][0]["en"], "known source event")
        self.assertEqual(d["hot"][0]["iso"], "US")
        self.assertEqual([x["iso"] for x in d["hot"]], ["US", "JP"])
        self.assertEqual(d["upd"], "2026-12-02T10:00")

    def test_valid_empty_hotspots_drops_old_editorial_only(self):
        h = {"editorial_updated": "2026-12-02T14:30+09:00",
             "summary_ko": "해설 갱신 검증", "summary_en": "Verified new editorial",
             "hotspots": [], "disasters": None}
        d = overlay(h)
        self.assertEqual([x["iso"] for x in d["hot"]], ["JP"])
        self.assertEqual(d["dis"][0]["en"], "known source event")
        self.assertEqual(d["editorialUpdated"], "2026-12-02T14:30+09:00")

    def test_newer_valid_empty_disasters_clears_static_events(self):
        h = {"disasters_checked": "2026-12-02T13:30+09:00",
             "disasters": [], "hotspots": None}
        d = overlay(h)
        self.assertEqual(d["dis"], [])
        self.assertEqual(d["epi"], [])
        self.assertEqual(d["ast"], [])
        self.assertFalse(any(x["r"].startswith(("dis-", "epi-")) for x in d["pts"]))
        self.assertIn("all-0", [p["r"] for p in d["pts"]])

    def test_malformed_event_list_does_not_clear_or_break_editorial(self):
        h = {"disasters_checked": "2026-12-02T13:00",
             "disasters": [None],
             "editorial_updated": "2026-12-02T14:00+09:00",
             "summary_ko": "근거 검증 새 해설", "summary_en": "Verified editorial",
             "hotspots": [{"iso": "US", "ko": "verified", "en": "verified"}]}
        d = overlay(h)
        self.assertEqual(d["dis"][0]["en"], "known source event")
        self.assertEqual(d["hot"][0]["iso"], "US")
        self.assertEqual(d["sum"]["ko"], "근거 검증 새 해설")

    def test_untranslated_or_empty_summary_never_fakes_editorial_revision(self):
        h = {"editorial_updated": "2026-12-02T15:00+09:00",
             "summary_ko": "한국어만 바뀐 내용", "summary_en": "",
             "hotspots": [{"iso": "US", "ko": "Verified hotspot", "en": "Verified hotspot"}]}
        d = overlay(h)
        self.assertEqual(d["hot"][0]["iso"], "US")
        self.assertEqual(d["editorialUpdated"], "2026-12-02T12:00+09:00")
        self.assertEqual(d["sum"]["ko"], "기존 근거 검증된 해설")
        self.assertEqual(d["sum"]["en"], "Established editorial")

    def test_malformed_editorial_does_not_block_valid_events(self):
        h = {"disasters_checked": "2026-12-02T13:00",
             "disasters": [{"kind": "quake", "src": "USGS", "en": "valid", "ko": "정상"}],
             "editorial_updated": "2026-12-02T15:00+09:00",
             "hotspots": [None]}
        d = overlay(h)
        self.assertEqual(d["dis"][0]["en"], "valid")
        self.assertEqual(d["hot"][0]["iso"], "KR")

    def test_explicit_utc_clock_not_lexical_comparison(self):
        h = {"disasters_checked": "2026-12-02T00:30Z",  # 09:30 Seoul
             "disasters": []}
        d = overlay(h)
        self.assertEqual(d["dis"][0]["en"], "known source event")
        self.assertEqual(d["upd"], "2026-12-02T10:00")

    def test_future_dated_source_cannot_invent_completion(self):
        future = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=1)
                  ).isoformat().replace("+00:00", "Z")
        h = {"disasters_checked": future, "disasters": [],
             "editorial_updated": future, "hotspots": [],
             "summary_ko": "미래 확정 아님", "summary_en": "Unverified future"}
        d = overlay(h)
        self.assertEqual(d["dis"][0]["en"], "known source event")
        self.assertEqual(d["hot"][0]["iso"], "KR")
        self.assertEqual(d["sum"]["en"], "Established editorial")
        self.assertEqual(d["upd"], "2026-12-02T10:00")

    def test_bad_clock_cannot_freshen_either_stream(self):
        h = {"disasters_checked": "unverified", "disasters": [],
             "editorial_updated": "unverified",
             "hotspots": [], "summary_ko": "invalid"}
        d = overlay(h)
        self.assertEqual(d["dis"][0]["en"], "known source event")
        self.assertEqual(d["hot"][0]["iso"], "KR")
        self.assertEqual(d["sum"]["ko"], "기존 근거 검증된 해설")

    def test_generated_prebuilt_has_independent_clocks_and_origin_tags(self):
        script = (ROOT / "tools" / "live_page.py").read_text(encoding="utf-8")
        self.assertIn('"editorialUpdated": hz.get("editorial_updated")', script)
        self.assertIn('"origin": "editorial" if hot_index < len(editorial_hotspots)', script)
        self.assertIn("var canDisaster=Array.isArray(H.disasters)", script)
        self.assertIn("var canEditorial=Array.isArray(H.hotspots)", script)
        self.assertNotIn("if(!H||!H.hotspots)return", script)
        self.assertNotIn('if((H.checked||H.updated||"")<(D.upd||""))return;', script)


if __name__ == "__main__":
    unittest.main()

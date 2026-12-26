"""Recovery candidate (2026-12-19): a queue row that was published before the research-date rule existed
must not roll the public country back, and nothing else may slip through. Synthetic data only."""
import base64, datetime, json, os, pathlib, shutil, subprocess, sys, tempfile, unittest
from unittest.mock import patch
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import country_overlay as co
import public_country as pc
import check_country_release_parity as parity
from test_gpt_daily_split import sample
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

ENV = "2026-11-29"
FREE = "2026-11 (예산안 국회 통과)"


def row(**kw):
    c = sample()["country"]; v = dict(c["countries"]["KE"], asof=FREE); v["en"] = dict(v.get("en") or {}); v["en"].pop("asof", None); v.update(kw)
    return v, c["tr"]


def live_repo(tmp, obj, iso="KE"):
    r = pathlib.Path(tmp) / "govradar-live"; (r / "public/data/c").mkdir(parents=True)
    if obj is not None: (r / "public/data/c" / (iso + ".json")).write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
    (r / "keep.txt").write_text("x")
    g = lambda *a: subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *a], check=True, capture_output=True)
    g("init", "-q"); g("add", "-A"); g("commit", "-qm", "live"); g("update-ref", "refs/remotes/origin/live", "HEAD")
    return str(r)


def live_obj(v, tr=None, **kw):
    """The public file as build.py really writes it: business items marked isNew, five translations, then the build's own public_view().
    Until 2026-12-26 this helper skipped public_view() and kept member-only fields, so the tests passed while no real row could match."""
    tr = sample()["country"]["tr"] if tr is None else tr
    o = {k: x for k, x in v.items() if not k.startswith("_")}
    o["biz"] = [dict(b, isNew=True) for b in v["biz"]]
    o.update(iso="KE", updated=ENV, i18n={lang: co._expected_translation(tr[lang]["KE"]) for lang in co.LANGS})
    o = pc.public_view(json.loads(json.dumps(o)))
    o.update(kw)
    return o


class PublishedRow(unittest.TestCase):
    def setUp(self): self.t = tempfile.TemporaryDirectory(); self.addCleanup(self.t.cleanup)

    def check(self, obj, value=None, iso="KE", day=ENV, tr=None):
        v, _ = row(); value = v if value is None else value
        sub = tempfile.mkdtemp(dir=self.t.name)
        with patch.object(co, "LIVE_REPO", live_repo(sub, obj)): return co.already_published_row(iso, value, sample()["country"]["tr"] if tr is None else tr, day)

    def test_exact_published_row_is_recognised(self):
        v, _ = row(); self.assertTrue(self.check(live_obj(v)))

    def test_everything_else_stays_blocked(self):
        v, _ = row(); L = live_obj(v)
        self.assertFalse(self.check(dict(L, updated="2026-11-28")))                      # live shows another day
        self.assertFalse(self.check(dict(L, updated="2026-11-30")))
        self.assertFalse(self.check(dict(L, summary=L["summary"] + " ")))                # any text difference
        self.assertFalse(self.check(dict(L, asof="2026-11")))
        self.assertFalse(self.check(dict(L, leader="다른 사람")))
        self.assertFalse(self.check(dict(L, sources=L["sources"][:1])))
        self.assertFalse(self.check(dict(L, sources=list(reversed(L["sources"])))))
        self.assertFalse(self.check(dict(L, sources=[])))
        self.assertFalse(self.check(dict(L, iso="UG")))
        self.assertFalse(self.check(None))                                               # country not public at all
        self.assertFalse(self.check(L, iso="KE", day="2026-11-2"))
        self.assertFalse(self.check(L, iso="../x"))
        for bad in (None, "", "   ", 20261129, ["2026-11"]):
            self.assertFalse(self.check(L, value=dict(v, asof=bad)), bad)                # a missing research date is never recovered
        self.assertFalse(self.check(L, value=dict(v, summary="")))
        self.assertFalse(self.check(L, value=dict(v, sources=[])))
        self.assertFalse(self.check(L, value="not a dict"))
        noS = {k: x for k, x in v.items() if k != "sources"}
        self.assertFalse(self.check({k: x for k, x in L.items() if k != "sources"}, value=noS))        # no sources on either side is not a match
        self.assertFalse(self.check(dict(L, asof=20261129), value=dict(v, asof=20261129)))                # a non-text research date never matches, even if live has the same value
        self.assertFalse(self.check(dict(L, pad="x" * 2_100_000)))                                        # oversized live file is not trusted

    def test_control_r14_five_content_changes_stay_blocked(self):
        """통제실 R14 독립 반례: 공개본과 달라진 과제·수요·출처 제목·영문 조사일·번역 요약."""
        import copy
        v, tr = row(); L = live_obj(v)
        self.assertFalse(self.check(L, value=dict(v, agenda=v["agenda"] + ["새 과제"])))
        self.assertFalse(self.check(L, value=dict(v, needs=["바뀐 수요"])))
        self.assertFalse(self.check(L, value=dict(v, sources=[dict(v["sources"][0], title="바뀐 제목")] + v["sources"][1:])))
        self.assertFalse(self.check(L, value=dict(v, en=dict(v["en"], asof="2026-11-28"))))
        t2 = copy.deepcopy(tr); t2["es"]["KE"]["s"] = "resumen cambiado"
        self.assertFalse(self.check(L, tr=t2))

    def test_every_other_public_field_must_match_too(self):
        import copy
        v, tr = row(); L = live_obj(v)
        self.assertFalse(self.check(L, value=dict(v, watch=["다른 일정"])))
        self.assertFalse(self.check(L, value=dict(v, biz=[dict(v["biz"][0], title="다른 사업")])))
        self.assertFalse(self.check(L, value=dict(v, biz=v["biz"] + v["biz"])))
        self.assertFalse(self.check(L, value=dict(v, risk={"level": "high"})))
        self.assertFalse(self.check(L, value=dict(v, extra_public_field="new")))                    # a field live does not have at all
        self.assertFalse(self.check(L, value=dict(v, en=dict(v["en"], summary="changed"))))
        for lang in co.LANGS:
            for key in ("s", "l", "a", "n", "b"):
                t2 = copy.deepcopy(tr); t2[lang]["KE"][key] = (t2[lang]["KE"][key] + ["x"]) if isinstance(t2[lang]["KE"][key], list) else t2[lang]["KE"][key] + " x"
                self.assertFalse(self.check(L, tr=t2), (lang, key))
        self.assertFalse(self.check({k: x for k, x in L.items() if k != "i18n"}))                   # live without translations
        self.assertFalse(self.check(dict(L, i18n={k: x for k, x in L["i18n"].items() if k != "vi"})))
        t2 = copy.deepcopy(tr); del t2["id"]; self.assertFalse(self.check(L, tr=t2))
        self.assertFalse(self.check(L, tr="not a dict"))
        self.assertTrue(self.check(dict(L, history=[{"date": ENV}], projects=[], krwins=[])))       # fields only the site adds do not matter

    def test_public_file_never_carries_member_only_fields(self):
        """실제 공개본(2026-12-26 DZ·TR·VN·ZA)의 biz 에는 title 과 isNew 만 있다. 회원 전용 항목은 공개본과 비교할 수 없으므로,
        그 항목만 다른 줄은 같은 줄로 본다(암호화된 같은 봉투에서 온 값). 이 한계를 여기 적어 둔다."""
        v, _ = row(); L = live_obj(v)
        self.assertEqual([sorted(b) for b in L["biz"]], [["isNew", "title"]]); self.assertEqual([sorted(b) for b in L["i18n"]["es"]["biz"]], [["title"]])
        self.assertTrue({"why", "target", "basis", "fit"} <= set(v["biz"][0])); self.assertTrue(self.check(L)); self.assertTrue(self.check(L, value=dict(v, biz=[dict(v["biz"][0], why="다른 이유")])))

    def test_long_lists_and_public_tenders(self):
        t = [{"title": "가", "deadline": "2026-12-01"}, {"title": "나", "deadline": "2027-02-01"}, {"title": "다", "deadline": "2027-01-01"}]
        v, _ = row(agenda=["1", "2", "3", "4", "5"], projects=["a", "b", "c"], krsupport=["x", "y", "z"]); v["en"] = dict(v["en"], agenda=["1", "2", "3", "4"], tenders=t); L = live_obj(v)
        self.assertEqual((len(L["agenda"]), len(L["projects"]), len(L["en"]["agenda"]), len(L["en"]["tenders"])), (3, 2, 3, 2)); self.assertTrue(self.check(L, value=v))
        self.assertTrue(self.check(dict(L, en=dict(L["en"], tenders=[t[2], t[1]])), value=v))                        # which two are shown depends on the day
        for bad in ([t[0]], [t[0], {"title": "모르는 입찰"}], []): self.assertFalse(self.check(dict(L, en=dict(L["en"], tenders=bad)), value=v), bad)
        self.assertFalse(self.check(L, value=dict(v, agenda=["1", "2", "바뀜", "4", "5"]))); self.assertFalse(self.check(dict(L, agenda=["1", "2"]), value=v)); self.assertFalse(self.check(L, value=dict(v, krsupport=["x"])))

    def test_unreadable_live_repo_blocks(self):
        v, _ = row()
        with patch.object(co, "LIVE_REPO", os.path.join(self.t.name, "missing")): self.assertFalse(co.already_published_row("KE", v, sample()["country"]["tr"], ENV))
        r = live_repo(tempfile.mkdtemp(dir=self.t.name), None); pathlib.Path(r, "public/data/c/KE.json").write_text("{broken")
        subprocess.run(["git", "-C", r, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qam", "x", "--allow-empty"], check=True)
        with patch.object(co, "LIVE_REPO", r): self.assertFalse(co.already_published_row("KE", v, sample()["country"]["tr"], ENV))

    # ---- whole apply() path with an encrypted synthetic envelope ----
    def stage(self, rows, tr, live, base_updated="2026-10-30", envelope=ENV):
        root = pathlib.Path(tempfile.mkdtemp(dir=self.t.name)) / "site"; (root / "tools").mkdir(parents=True)
        for name in ("country_import.py", "tr_import.py"): shutil.copy(ROOT / "tools" / name, root / "tools" / name)
        for iso in rows:
            f = root / "export/countries" / (iso + ".json"); f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(json.dumps({"iso": iso, "updated": base_updated, "summary": "이전 요약", "risk": {"level": "low"}}, ensure_ascii=False), encoding="utf-8")
        key = AESGCM.generate_key(256); (root / "private").mkdir(); (root / "private/master.key").write_text(base64.b64encode(key).decode())
        q = root / "data_branch/m/country_ready"; q.mkdir(parents=True); iv = b"0" * 12
        payload = json.dumps({"date": envelope, "saved_at": envelope + "T21:14:05+09:00", "d1": rows, "tr": tr}, ensure_ascii=False).encode()
        (q / "20261129-211405.json").write_text(json.dumps({"iv": base64.b64encode(iv).decode(), "c": base64.b64encode(AESGCM(key).encrypt(iv, payload, None)).decode(), "n": len(rows)}))
        lr = live_repo(str(root.parent), live)
        return root, lr

    def run_apply(self, root, lr):
        import io, contextlib
        out = io.StringIO()
        with patch.object(co, "ROOT", str(root)), patch.object(co, "KEY", str(root / "private/master.key")), patch.object(co, "DIR", str(root / "data_branch/m/country_ready")), \
             patch.object(co, "LIVE_REPO", lr), contextlib.redirect_stdout(out):
            rc = co.apply()
        return rc, out.getvalue()

    def candidate_issues(self, root, lr):
        """Stand-in for the rendered site: public data/c/KE.json from the staged export through the build's public_view()."""
        cand = root.parent / "cand/data/c"; cand.mkdir(parents=True, exist_ok=True)
        d = json.loads((root / "export/countries/KE.json").read_text(encoding="utf-8")); d["iso"] = "KE"
        d["i18n"] = {lang: json.loads(p.read_text(encoding="utf-8")) for lang in co.LANGS if (p := root / "src/i18n_data" / lang / "KE.json").is_file()}
        (cand / "KE.json").write_text(json.dumps(pc.public_view(d), ensure_ascii=False), encoding="utf-8")
        return parity.audit(cand.parents[1], lr, "origin/live", minimum=1)["issues"]

    def test_published_row_is_restaged_with_its_public_date(self):
        v, tr = row(); root, lr = self.stage({"KE": v}, tr, live_obj(v))
        rc, out = self.run_apply(root, lr)
        self.assertEqual(rc, 0, out); self.assertIn("KE APPLIED_LOCAL_PUBLISHED_ROW_KEPT_DATE_UNVERIFIED", out); self.assertIn("PUBLISHED_ROWS_KEPT_DATE_UNVERIFIED 1", out)
        d = json.loads((root / "export/countries/KE.json").read_text(encoding="utf-8"))
        self.assertEqual((d["updated"], d["asof"], d["summary"]), (ENV, FREE, v["summary"]))                     # the public date, the original free text; nothing invented
        for lang in co.LANGS: self.assertTrue((root / "src/i18n_data" / lang / "KE.json").is_file(), lang)
        self.assertEqual(self.candidate_issues(root, lr), [])
        self.assertNotIn(FREE, out); self.assertNotIn(v["summary"], out)                                           # logs stay content-free

    def test_without_matching_live_row_the_gate_is_unchanged(self):
        v, tr = row()
        for live in (live_obj(v, updated="2026-11-28"), live_obj(v, summary="다른 요약"), live_obj(v, agenda=["다른 과제"]), None):
            root, lr = self.stage({"KE": v}, tr, live)
            rc, out = self.run_apply(root, lr)
            self.assertEqual(rc, co.PARTIAL_SAFE); self.assertIn("BLOCKED_ROW KE INVALID_RESEARCH_DATE", out); self.assertIn("PUBLISHED_ROWS_KEPT_DATE_UNVERIFIED 0", out)
            self.assertEqual(json.loads((root / "export/countries/KE.json").read_text(encoding="utf-8"))["updated"], "2026-10-30")

    def test_blocked_row_reproduces_the_real_rollback_finding(self):
        v, tr = row(); root, lr = self.stage({"KE": v}, tr, live_obj(v, updated="2026-11-28"))
        self.run_apply(root, lr)
        self.assertIn("COUNTRY_DATE_ROLLBACK:KE", self.candidate_issues(root, lr))

    def test_other_rejections_are_not_recovered(self):
        v, tr = row(); L = live_obj(v)
        cases = {"FUTURE_RESEARCH_DATE": dict(v, asof="2026-11-30"), "TRANSLATION_DATE_MISMATCH": dict(v, asof="2026-11-22", en=dict(v["en"], asof="2026-11-21"))}
        for reason, value in cases.items():
            root, lr = self.stage({"KE": value}, tr, dict(L, asof=value["asof"]))
            rc, out = self.run_apply(root, lr)
            self.assertEqual(rc, co.PARTIAL_SAFE, reason); self.assertIn("BLOCKED_ROW KE " + reason, out)
        root, lr = self.stage({"KE": v}, tr, L, envelope=(datetime.date.today() + datetime.timedelta(days=3)).isoformat())
        rc, out = self.run_apply(root, lr); self.assertIn("BLOCKED_ENVELOPE FUTURE_ENVELOPE", out)

    def test_valid_iso_date_rows_behave_exactly_as_before(self):
        v, tr = row(asof="2026-11-22"); root, lr = self.stage({"KE": v}, tr, None)
        rc, out = self.run_apply(root, lr)
        self.assertEqual(rc, 0); self.assertIn("country_overlay: KE APPLIED_LOCAL\n", out)
        self.assertEqual(json.loads((root / "export/countries/KE.json").read_text(encoding="utf-8"))["updated"], "2026-11-22")

    def test_kept_row_never_overwrites_newer_base(self):
        v, tr = row(); root, lr = self.stage({"KE": v}, tr, live_obj(v), base_updated="2026-12-05")
        rc, out = self.run_apply(root, lr)
        self.assertIn("KE SKIPPED_SAME_OR_NEWER", out); self.assertIn("PUBLISHED_ROWS_KEPT_DATE_UNVERIFIED 0", out)
        self.assertEqual(json.loads((root / "export/countries/KE.json").read_text(encoding="utf-8"))["updated"], "2026-12-05")


if __name__ == "__main__": unittest.main()

import datetime, json, sys, pathlib, tempfile, unittest
from unittest.mock import patch
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import inbox_check as ic

def good():
    v = {"asof":"2026-11-21","summary":"요약","leader":"대통령","agenda":["과제"],"needs":["필요"],
         "biz":[{"title":"사업","fit":"high","why":"이유","target":"기관","basis":"근거"}],"watch":["일정"],
         "risk":{"level":"low"},"sources":[{"title":"a","url":"https://a.example"},{"title":"b","url":"https://b.example"}],
         "_change":"변경","_change_en":"change",
         "en":{"asof":"2026-11-21","summary":"s","leader":"l","agenda":["a"],"needs":["n"],"biz":[{"title":"t","why":"w","target":"t","basis":"b"}],"watch":["w"]}}
    tr = {L:{"KE":{"s":"s","l":"l","a":["a"],"n":["n"],"b":["b"],"w":["w"],"t":["t"]}} for L in ic.LANGS}
    return v, tr

class T(unittest.TestCase):
    def test_pass(self):
        v, tr = good(); self.assertEqual(ic.check_country("KE", v, tr, net=False), [])
    def test_hangul_in_en(self):
        v, tr = good(); v["en"]["summary"] = "한글"; self.assertIn("en 안에 한글이 있음", ic.check_country("KE", v, tr, net=False))
    def test_counts_and_banned_phone(self):
        v, tr = good(); v["agenda"].append("둘"); v["summary"] = "수주 보장 010-1234-5678"
        w = ic.check_country("KE", v, tr, net=False)
        self.assertTrue(any("agenda 개수" in x for x in w)); self.assertIn("금지어: 수주 보장", w); self.assertIn("휴대폰 번호 형태", w)
    def test_run_split(self):
        v, tr = good(); bad = json.loads(json.dumps(v)); bad["sources"] = []
        d = tempfile.mkdtemp(); o = tempfile.mkdtemp()
        tr2 = {L:{**tr[L], "TZ": tr[L]["KE"]} for L in tr}
        json.dump({"countries":{"KE":v,"TZ":bad},"tr":tr2,"tenders":[["KE","t","b","2026-12-01","https://x","World Bank","제목","발주처"],["TZ","t","b","2026-12-01","https://x","World Bank","제목","발주처"]]},
                  open(f"{d}/GPT_COUNTRY_20261123.json","w",encoding="utf-8"), ensure_ascii=False)
        r = ic.run(d, o, net=False)[0]
        self.assertEqual((r["pass"], r["fail"]), (1, 1))
        ready = json.load(open(f"{o}/GPT_COUNTRY_20261123.ready.json", encoding="utf-8"))
        self.assertEqual(list(ready["d1"]), ["KE"]); self.assertEqual(len(ready["tenders"]), 1)
        self.assertEqual(ic.run(d, o, net=False), [])  # 이미 처리한 파일은 다시 안 봄
    def test_malformed_country_gets_a_verdict_and_does_not_stop_other_countries(self):
        valid, translations = good()
        malformed = {**valid, "biz": ["사업 메모"], "risk": ["위험 메모"]}
        translations = {lang: {**rows, "TZ": rows["KE"]} for lang, rows in translations.items()}
        with tempfile.TemporaryDirectory() as folder:
            base = pathlib.Path(folder)
            inbox, out = base / "inbox", base / "report"
            inbox.mkdir()
            name = "GPT_COUNTRY_20261122"
            (inbox / f"{name}.json").write_text(
                json.dumps({"countries": {"TZ": malformed, "KE": valid}, "tr": translations}), encoding="utf-8"
            )
            result = ic.run(inbox, out, net=False)[0]
            self.assertEqual((result["pass"], result["fail"]), (1, 1))
            self.assertEqual(result["countries"]["TZ"]["verdict"], "FAIL")
            self.assertIn("biz 항목은 객체여야 함", result["countries"]["TZ"]["why"])
            self.assertIn("risk 형식 오류", result["countries"]["TZ"]["why"])
            self.assertEqual(list(json.loads((out / f"{name}.ready.json").read_text(encoding="utf-8"))["d1"]), ["KE"])

    def test_changed_same_day_document_gets_rechecked_and_cannot_keep_old_approval(self):
        v, tr = good()
        with tempfile.TemporaryDirectory() as folder:
            base = pathlib.Path(folder)
            inbox, out = base / "inbox", base / "report"
            inbox.mkdir()
            source = inbox / "GPT_COUNTRY_20261123.json"
            d = {"countries": {"KE": v}, "tr": tr, "tenders": []}
            source.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
            first = ic.run(inbox, out, net=False)[0]
            ready = out / "GPT_COUNTRY_20261123.ready.json"
            self.assertEqual(first["pass"], 1)
            self.assertTrue(ready.exists())
            before = first["sha256"]
            # Corrected same-day content MUST be re-reviewed despite same filename.
            d["countries"]["KE"]["summary"] = "새로 검증한 요약"
            source.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
            second = ic.run(inbox, out, net=False)[0]
            self.assertEqual(second["pass"], 1)
            self.assertNotEqual(before, second["sha256"])
            self.assertEqual(json.loads(ready.read_text(encoding="utf-8"))["d1"]["KE"]["summary"], "새로 검증한 요약")
            # Revised content is now invalid: the old approved content must vanish.
            d["countries"]["KE"]["sources"] = []
            source.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
            third = ic.run(inbox, out, net=False)[0]
            self.assertEqual(third["fail"], 1)
            self.assertFalse(ready.exists())
            self.assertEqual(ic.run(inbox, out, net=False), [])  # unchanged SHA only
            # A malformed correction also cannot resurrect the earlier approval.
            source.write_text("{", encoding="utf-8")
            fourth = ic.run(inbox, out, net=False)[0]
            self.assertIn("JSON 읽기 실패", fourth["error"])
            self.assertFalse(ready.exists())

    def test_bad_json(self):
        d = tempfile.mkdtemp(); o = tempfile.mkdtemp(); open(f"{d}/GPT_COUNTRY_x.json","w").write("{")
        self.assertIn("JSON 읽기 실패", ic.run(d, o, net=False)[0]["error"])
    def test_transient_link_failure_retries_same_sha_after_cooldown(self):
        v, tr = good()
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder); inbox = root / "inbox"; inbox.mkdir()
            out = root / "out"
            (inbox / "GPT_COUNTRY_20261202.json").write_text(json.dumps({"countries":{"KE":v},"tr":tr}), encoding="utf-8")
            start = datetime.datetime(2026, 12, 2, tzinfo=datetime.timezone.utc)
            with patch.object(ic, "reach", return_value=None) as reach:
                first = ic.run(inbox, out, now=start)[0]
                self.assertEqual(first["fail"], 1)
                self.assertIsNotNone(first["retry_after"])
                self.assertEqual(ic.run(inbox, out, now=start + datetime.timedelta(minutes=30)), [])
                self.assertEqual(reach.call_count, 2)
            with patch.object(ic, "reach", return_value=True):
                again = ic.run(inbox, out, now=start + datetime.timedelta(hours=1))[0]
                self.assertEqual(again["pass"], 1)
                self.assertEqual(again["sha256"], first["sha256"])
                self.assertIsNone(again["retry_after"])

    def test_revised_submission_requires_all_sources_reachable(self):
        v,tr=good()
        v["asof"]="2026-12-16"
        with patch.object(ic,"reach",side_effect=[True,None]):
            self.assertIn("일부 출처 접근 미확인 — 신규 조사 보류",ic.check_country("KE",v,tr,net=True))
        v["asof"]="2026-11-21"
        with patch.object(ic,"reach",side_effect=[True,None]):
            self.assertEqual(ic.check_country("KE",v,tr,net=True),[])
    def test_review_hold_cannot_be_ingested_and_invalidates_old_ready(self):
        v,tr=good()
        with tempfile.TemporaryDirectory() as folder:
            root=pathlib.Path(folder); inbox=root/"inbox"; inbox.mkdir(); out=root/"out"
            source=inbox/"GPT_COUNTRY_20261123.json"
            ready=out/"GPT_COUNTRY_20261123.ready.json"
            d={"countries":{"KE":v},"tr":tr}
            source.write_text(json.dumps(d))
            self.assertEqual(ic.run(inbox,out,net=False)[0]["pass"],1)
            self.assertTrue(ready.exists())
            for flags in ({"status":"HOLD_SOURCE_READBACK_REQUIRED"},{"status":"REVIEW_ONLY_NOT_AUTHORIZED_FOR_IMPORT"},{"eligible_for_import":False},{"review":{"eligible_for_import":False}},{"review":{"direct_source_readback":False}},{"direct_source_readback":False}):
                source.write_text(json.dumps({**d,**flags}))
                result=ic.run(inbox,out,net=False)[0]
                self.assertIn("REVIEW_HOLD_NOT_ELIGIBLE_FOR_IMPORT",result["error"])
                self.assertFalse(ready.exists())
    def test_offline_verdict_does_not_skip_live_link_check(self):
        v, tr = good()
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder); inbox = root / "inbox"; inbox.mkdir()
            out = root / "out"
            (inbox / "GPT_COUNTRY_20261202.json").write_text(json.dumps({"countries":{"KE":v},"tr":tr}), encoding="utf-8")
            self.assertEqual(ic.run(inbox, out, net=False)[0]["pass"], 1)
            with patch.object(ic, "reach", return_value=None):
                self.assertEqual(ic.run(inbox, out, net=True)[0]["fail"], 1)
            self.assertFalse((out / "GPT_COUNTRY_20261202.ready.json").exists())

    def test_atomic_json_failure_preserves_previous_and_cleans_temp(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "ready.json"
            path.write_text('{"old":true}', encoding="utf-8")
            with patch.object(ic.os, "replace", side_effect=OSError("injected")):
                with self.assertRaises(OSError):
                    ic.atomic_json(path, {"new": True})
            self.assertEqual(json.loads(path.read_text()), {"old": True})
            self.assertEqual(list(path.parent.iterdir()), [path])
            ic.atomic_json(path, {"new": True})
            self.assertEqual(json.loads(path.read_text()), {"new": True})

    def test_mutated_input_never_emits_ready(self):
        v, tr = good()
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder); inbox = root / "inbox"; inbox.mkdir()
            out = root / "out"
            source = inbox / "GPT_COUNTRY_20261123.json"
            data = {"countries": {"KE": v}, "tr": tr}
            source.write_text(json.dumps(data), encoding="utf-8")
            original_check = ic.check_country
            def mutate(*args, **kwargs):
                result = original_check(*args, **kwargs)
                source.write_text('{"changed":true}', encoding="utf-8")
                return result
            with patch.object(ic, "check_country", side_effect=mutate):
                rep = ic.run(inbox, out, net=False)[0]
            self.assertEqual(rep["error"], "INPUT_CHANGED_DURING_CHECK")
            self.assertEqual(rep["pass"], 0)
            self.assertFalse((out / "GPT_COUNTRY_20261123.ready.json").exists())

    def test_invalid_report_object_is_rechecked(self):
        v, tr = good()
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder); inbox = root / "inbox"; inbox.mkdir()
            out = root / "out"; out.mkdir()
            (inbox / "GPT_COUNTRY_20261123.json").write_text(json.dumps({"countries":{"KE":v},"tr":tr}))
            (out / "GPT_COUNTRY_20261123.report.json").write_text("[]")
            self.assertEqual(ic.run(inbox, out, net=False)[0]["pass"], 1)

    def test_falsey_invalid_review_metadata_is_rejected(self):
        v, tr = good()
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder); inbox = root / "inbox"; inbox.mkdir()
            out = root / "out"
            source = inbox / "GPT_COUNTRY_20261123.json"
            for invalid in ([], False, "", None):
                source.write_text(json.dumps({"countries":{"KE":v},"tr":tr,"review":invalid}))
                rep = ic.run(inbox, out, net=False)[0]
                self.assertIn("invalid review metadata", rep["error"])
                self.assertFalse((out / "GPT_COUNTRY_20261123.ready.json").exists())

    def test_explicit_source_hold_cannot_pass_even_http_200(self):
        cases = [
            {"direct_readback": False}, {"evidence": "OFFICIAL_SEARCH_EXTRACT_ONLY"},
            {"evidence": "DIRECT_BODY_MARKERS_MATCHED_SEMANTIC_REVIEW_PENDING"},
            {"date_type": "EVENT_DATE_PUBLICATION_UNVERIFIED"},
            {"publication_date_unverified": True},
            {"direct_probe": {"semantic_review_required": True}},
            {"source_conflicts": [{"issue": "STALE_VERSION"}]},
        ]
        for flags in cases:
            with self.subTest(flags=flags):
                v, tr = good()
                v["sources"][0].update(flags)
                with patch.object(ic, "reach", return_value=True):
                    self.assertIn("SOURCE_EVIDENCE_HOLD_NOT_ELIGIBLE_FOR_IMPORT",
                                  ic.check_country("KE", v, tr, net=True))

    def test_nested_country_review_hold_blocks_only_held_country(self):
        valid, tr = good()
        bad = json.loads(json.dumps(valid))
        bad["review"] = {"status": "hold_source_version_conflict"}
        tr = {lang: {**rows, "TZ": rows["KE"]} for lang, rows in tr.items()}
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder); inbox = root / "inbox"; inbox.mkdir()
            out = root / "out"
            source = inbox / "GPT_COUNTRY_20261123.json"
            source.write_text(json.dumps({"countries":{"KE":valid,"TZ":bad},"tr":tr}))
            rep = ic.run(inbox,out,net=False)[0]
            self.assertEqual((rep["pass"],rep["fail"]),(1,1))
            self.assertIn("REVIEW_HOLD_NOT_ELIGIBLE_FOR_IMPORT",rep["countries"]["TZ"]["why"])
            self.assertEqual(list(json.loads((out/"GPT_COUNTRY_20261123.ready.json").read_text())["d1"]),["KE"])

    def test_nested_root_review_hold_invalidates_earlier_ready(self):
        v,tr=good()
        with tempfile.TemporaryDirectory() as folder:
            root=pathlib.Path(folder); inbox=root/"inbox"; inbox.mkdir(); out=root/"out"
            src=inbox/"GPT_COUNTRY_20261123.json"
            d={"countries":{"KE":v},"tr":tr}
            src.write_text(json.dumps(d))
            self.assertEqual(ic.run(inbox,out,net=False)[0]["pass"],1)
            for flags in ({"review":{"status":"HOLD_SOURCE_VERSION_CONFLICT"}},
                          {"review":{"independent_review":False}},
                          {"schema":"wmm.research_evidence.v1"},
                          {"source_conflicts":[{"issue":"old page"}]}):
                src.write_text(json.dumps({**d,**flags}))
                rep=ic.run(inbox,out,net=False)[0]
                self.assertIn("REVIEW_HOLD_NOT_ELIGIBLE_FOR_IMPORT",rep["error"])
                self.assertFalse((out/"GPT_COUNTRY_20261123.ready.json").exists())

if __name__ == "__main__": unittest.main()

"""No-date-only changes in country_import; isolated temp root, no production writes."""
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT/"tools/country_import.py"

class ImportNoFakeRefreshTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=pathlib.Path(self.tmp.name)
        (self.root/"tools").mkdir()
        shutil.copy(SRC,self.root/"tools/country_import.py")
        self.store=self.root/"export/countries"
        self.store.mkdir(parents=True)
        self.target=self.store/"KR.json"
        self.old={
            "iso":"KR","updated":"2026-10-30","asof":"2026-10-30",
            "summary":"2026년 10월 기존 국가자료",
            "agenda":["기존 실제 정책"],
            "biz":[{"title":"기존 사업","why":"기존 원문","isNew":True}],
            "risk":{"level":"medium","checked":"2026-10-30","conflict":[]},
            "en":{"asof":"2026-10-30","summary":"Prior official information"}
        }
        self.target.write_text(json.dumps(self.old,ensure_ascii=False))
    def tearDown(self):
        self.tmp.cleanup()
    def apply(self,part):
        src=self.root/"intake.json"
        src.write_text(json.dumps({"KR":part},ensure_ascii=False))
        return subprocess.run([sys.executable,str(self.root/"tools/country_import.py"),str(src)],
                              cwd=self.root,env={"CI_DATE":"2026-12-02"},
                              capture_output=True,text=True,timeout=15,check=True)
    def test_timestamp_and_history_only_dont_advance_date(self):
        original=self.target.read_bytes()
        r=self.apply({"asof":"2026-12-02","updated":"2026-12-02","_change":"2026년 12월 2일 정기 점검","_change_en":"routine refresh"})
        self.assertIn("SKIP_NO_SUBSTANTIVE_CHANGE",r.stdout)
        self.assertEqual(self.target.read_bytes(),original)
    def test_same_actual_content_with_biz_isnew_ui_marker_stays_unchanged(self):
        old=self.target.read_bytes()
        r=self.apply({"summary":self.old["summary"],"agenda":self.old["agenda"],
                      "biz":[{"title":"기존 사업","why":"기존 원문"}],
                      "en":{"summary":"Prior official information","asof":"2026-12-02"},
                      "asof":"2026-12-02","_change":"2026년 12월 2일 재확인"})
        self.assertIn("SKIP_NO_SUBSTANTIVE_CHANGE",r.stdout)
        self.assertEqual(self.target.read_bytes(),old)
    def test_partial_en_asof_does_not_fake_refresh_or_erase_english(self):
        original = self.target.read_bytes()
        r = self.apply({"en":{"asof":"2026-12-02"},"asof":"2026-12-02"})
        self.assertIn("SKIP_NO_SUBSTANTIVE_CHANGE", r.stdout)
        self.assertEqual(self.target.read_bytes(), original)

    def test_real_summary_with_partial_en_preserves_english_summary(self):
        self.apply({"summary":"2026년 11월 실제 새 지원사업","en":{"asof":"2026-12-02"},"asof":"2026-12-02"})
        current = json.loads(self.target.read_text())
        self.assertEqual(current["updated"], "2026-12-02")
        self.assertEqual(current["en"]["summary"], "Prior official information")

    def test_english_factual_change_is_substantive(self):
        self.apply({"en":{"summary":"New verified policy fact", "asof":"2026-12-02"}})
        current = json.loads(self.target.read_text())
        self.assertEqual(current["en"]["summary"], "New verified policy fact")
        self.assertEqual(current["updated"], "2026-12-02")

    def test_invalid_iso_path_cannot_escape_project_tree(self):
        source = self.root/"invalid.json"
        source.write_text(json.dumps({"../escape":{"summary":"unsafe"}}),encoding="utf-8")
        p = subprocess.run([sys.executable,str(self.root/"tools/country_import.py"),str(source)],
                           cwd=self.root,env={"CI_DATE":"2026-12-02"},
                           capture_output=True,text=True,timeout=15)
        self.assertNotEqual(p.returncode,0)
        self.assertIn("INVALID_COUNTRY_CODE",p.stderr)
        self.assertFalse((self.root/"export/escape.json").exists())

    def test_risk_checked_only_is_not_substantive_country_refresh(self):
        old=self.target.read_bytes()
        r=self.apply({"risk":{"checked":"2026-12-02"},"asof":"2026-12-02"})
        self.assertIn("SKIP_NO_SUBSTANTIVE_CHANGE",r.stdout)
        self.assertEqual(self.target.read_bytes(),old)
    def test_new_official_summary_fact_advances_and_keeps_risk(self):
        r=self.apply({"summary":"2026년 11월 27일 실제 신규 지원사업이 등록됨",
                      "asof":"2026-12-02",
                      "_change":"2026년 11월 27일 실제 신규 지원사업 공고 확인",
                      "_change_en":"Real 27 November official publication added"})
        new=json.loads(self.target.read_text())
        self.assertEqual(new["updated"],"2026-12-02")
        self.assertEqual(new["risk"]["checked"],"2026-10-30")
        self.assertEqual(new["agenda"],self.old["agenda"])
        self.assertEqual(len(new.get("history",[])),1)
    def test_actual_leader_change_is_substantive(self):
        self.apply({"leader":"2026년 11월 30일 신규 지도자 공식 임명",
                    "asof":"2026-12-02"})
        self.assertEqual(json.loads(self.target.read_text())["updated"],"2026-12-02")
    def test_region_parent_metadata_preserved_and_no_change_skipped(self):
        region=self.root/"export/regions/PH-BARMM.json"
        region.parent.mkdir(parents=True)
        original={"iso":"PH-BARMM","parent":"PH","type":"autonomous","summary":"기존 내용","updated":"2026-10-31"}
        region.write_text(json.dumps(original,ensure_ascii=False))
        src=self.root/"region.json"
        src.write_text(json.dumps({"PH-BARMM":{"asof":"2026-12-02","summary":"기존 내용","_change":"정기 확인"}},ensure_ascii=False))
        p=subprocess.run([sys.executable,str(self.root/"tools/country_import.py"),str(src)],cwd=self.root,
                         env={"CI_DATE":"2026-12-02"},capture_output=True,text=True,check=True)
        self.assertIn("SKIP_NO_SUBSTANTIVE_CHANGE",p.stdout)
        self.assertEqual(json.loads(region.read_text()),original)

if __name__=="__main__":unittest.main()

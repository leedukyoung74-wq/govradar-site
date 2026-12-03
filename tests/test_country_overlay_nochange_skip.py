"""No-change country overlay should be a success skip, never a BLOCKED_ROW."""
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
import country_overlay as co

class OverlayUnchangedSkipTests(unittest.TestCase):
    def test_importer_nochange_skips_translations_and_does_not_touch_source(self):
        iso="KE"
        with tempfile.TemporaryDirectory() as t:
            root=pathlib.Path(t)
            dest=root/"export/countries"/(iso+".json")
            dest.parent.mkdir(parents=True)
            original={"iso":iso,"updated":"2026-10-30","summary":"기존 국가정보"}
            dest.write_text(json.dumps(original,ensure_ascii=False),encoding="utf-8")
            before=dest.read_bytes()
            row={"s":"Original facts","l":"Prime minister","a":["Policy"],
                 "n":["Eligibility"],"b":["Business"],
                 "w":["Dated reason"],"t":["Eligible buyer"]}
            langs={lang:{iso:row.copy()} for lang in co.LANGS}
            for lang in co.LANGS:
                target=root/"src/i18n_data"/lang/(iso+".json")
                target.parent.mkdir(parents=True,exist_ok=True)
                target.write_text(json.dumps(co.translated_record(row),ensure_ascii=False))
            incoming={"summary":"기존 국가정보","asof":"2026-12-02","en":{"asof":"2026-12-02"}}
            ran=[]
            def nochange(args,**kwargs):
                ran.append(args)
                return subprocess.CompletedProcess(args,0,stdout="KE SKIP_NO_SUBSTANTIVE_CHANGE\n")
            with patch.object(co,"ROOT",str(root)),patch.object(co,"check_country",return_value=[]),patch.object(co.subprocess,"run",side_effect=nochange):
                verdict=co.apply_row(iso,incoming,langs,"2026-12-02")
            self.assertEqual(verdict,"SKIPPED_NO_SUBSTANTIVE_CHANGE")
            self.assertEqual(len(ran),1,"No per-locale translation writers after importer no-change")
            self.assertEqual(dest.read_bytes(),before)

    def test_translation_only_update_is_allowed_without_freshening_country_date(self):
        iso="KE"
        with tempfile.TemporaryDirectory() as t:
            root=pathlib.Path(t)
            dest=root/"export/countries"/(iso+".json")
            dest.parent.mkdir(parents=True)
            previous={"iso":iso,"updated":"2026-10-30","summary":"기존 국가정보"}
            dest.write_text(json.dumps(previous,ensure_ascii=False))
            before=dest.read_bytes()
            row={"s":"Corrected regional translation","l":"Prime minister",
                 "a":["Policy"],"n":["Eligibility"],"b":["Business"],
                 "w":["Corrected dated business reason"],"t":["Eligible buyer"]}
            langs={lang:{iso:row.copy()} for lang in co.LANGS}
            # All five old translations exist, but one business why is wrong.
            for lang in co.LANGS:
                dst=root/"src/i18n_data"/lang/(iso+".json")
                dst.parent.mkdir(parents=True,exist_ok=True)
                previous_row={**row,"w":["Outdated business reason"]}
                dst.write_text(json.dumps(co.translated_record(previous_row)))
            ran=[]
            def mock_subproc(args,**kwargs):
                ran.append(args)
                if "country_import.py" in args[1]:
                    return subprocess.CompletedProcess(args,0,stdout="KE SKIP_NO_SUBSTANTIVE_CHANGE\n")
                lang=args[2]
                srcfile=pathlib.Path(args[3])
                value=json.loads(srcfile.read_text(encoding="utf-8"))[iso]
                dst=root/"src/i18n_data"/lang/(iso+".json")
                dst.write_text(json.dumps(co.translated_record(value),ensure_ascii=False))
                return subprocess.CompletedProcess(args,0,stdout="")
            with patch.object(co,"ROOT",str(root)),patch.object(co,"check_country",return_value=[]),patch.object(co.subprocess,"run",side_effect=mock_subproc):
                result=co.apply_row(iso,{"summary":"기존 국가정보","asof":"2026-12-02","en":{"asof":"2026-12-02"}},langs,"2026-12-02")
            self.assertEqual(result,"TRANSLATION_ONLY_APPLIED")
            self.assertEqual(dest.read_bytes(),before,"Translation should not change country updated date")
            self.assertEqual(len(ran),6,"One no-change country + five actual translations")
            for lang in co.LANGS:
                x=json.loads((root/"src/i18n_data"/lang/(iso+".json")).read_text(encoding="utf-8"))
                self.assertEqual(x["biz"][0]["why"],"Corrected dated business reason")

    def test_same_day_second_cycle_accepts_a_genuine_new_fact(self):
        # 07:00 and 13:30 country updates can share a date. Do not discard
        # the later evidence just because a first update was already applied.
        iso="KE"
        day="2026-12-02"
        fresh="2026-12-02 신규 공식 사업 공고 확인"
        with tempfile.TemporaryDirectory() as t:
            root=pathlib.Path(t)
            target=root/"export/countries"/(iso+".json")
            target.parent.mkdir(parents=True)
            target.write_text(json.dumps({"iso":iso,"updated":day,
                                          "summary":"이전 확인 내용"},ensure_ascii=False),encoding="utf-8")
            row={"s":"New verified opportunity","l":"Prime minister",
                 "a":["New policy"],"n":["Eligibility"],"b":["Opportunity"],
                 "w":["Dated official evidence"],"t":["Buyer"]}
            tr={lang:{iso:row.copy()} for lang in co.LANGS}
            calls=[]
            def fake_subproc(args,**kwargs):
                calls.append(args)
                if "country_import.py" in args[1]:
                    d=json.loads(target.read_text(encoding="utf-8"))
                    d["summary"]=fresh
                    target.write_text(json.dumps(d,ensure_ascii=False),encoding="utf-8")
                    return subprocess.CompletedProcess(args,0,stdout="KE ok 1\\n")
                lang=args[2]
                dst=root/"src/i18n_data"/lang/(iso+".json")
                dst.parent.mkdir(parents=True,exist_ok=True)
                dst.write_text(json.dumps(co.translated_record(row),ensure_ascii=False),encoding="utf-8")
                return subprocess.CompletedProcess(args,0,stdout="")
            with patch.object(co,"ROOT",str(root)),patch.object(co,"check_country",return_value=[]),patch.object(co.subprocess,"run",side_effect=fake_subproc):
                verdict=co.apply_row(iso,{"summary":fresh,"asof":day},tr,day)
            self.assertEqual(verdict,"APPLIED_LOCAL")
            self.assertEqual(json.loads(target.read_text(encoding="utf-8"))["summary"],fresh)
            self.assertEqual(len(calls),1+len(co.LANGS))

    def test_strictly_newer_country_date_still_blocks_old_revision(self):
        iso="KE"
        with tempfile.TemporaryDirectory() as t:
            root=pathlib.Path(t)
            target=root/"export/countries"/(iso+".json")
            target.parent.mkdir(parents=True)
            original={"iso":iso,"updated":"2026-12-03","summary":"최신 공식자료"}
            target.write_text(json.dumps(original,ensure_ascii=False),encoding="utf-8")
            with patch.object(co,"ROOT",str(root)),patch.object(co,"check_country",return_value=[]),patch.object(co.subprocess,"run") as runner:
                result=co.apply_row(iso,{"summary":"구형 자료","asof":"2026-12-02"},
                                    {lang:{iso:{"s":"old","l":"old"}} for lang in co.LANGS},
                                    "2026-12-02")
            self.assertEqual(result,"SKIPPED_SAME_OR_NEWER")
            runner.assert_not_called()
            self.assertEqual(json.loads(target.read_text(encoding="utf-8")),original)

if __name__=="__main__":
    unittest.main()

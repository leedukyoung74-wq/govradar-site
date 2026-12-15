"""Offline fixture regression for published country inventory rollback prevention."""
import importlib.util
import datetime as dt
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

SRC=Path(__file__).resolve().parents[1]/"tools"/"check_country_release_parity.py"
S=importlib.util.spec_from_file_location("country_guard",SRC)
M=importlib.util.module_from_spec(S)
S.loader.exec_module(M)

def sh(cwd,*args):
    return subprocess.run(["git","-C",str(cwd),*args],check=True,capture_output=True)

def country(iso,updated="2026-12-01",summary="Verified history",agenda=None):
    return {"iso":iso,"updated":updated,"summary":summary,"agenda":agenda if agenda is not None else ["one"]}

class CountryReleaseParityTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        root=Path(self.tmp.name)
        self.git=root/"repo";self.git.mkdir()
        self.cand=root/"candidate"
        (self.git/"public/data/c").mkdir(parents=True)
        (self.cand/"data/c").mkdir(parents=True)
        sh(self.git,"init","-q")
        sh(self.git,"config","user.email","offline@example.org")
        sh(self.git,"config","user.name","Offline fixture")
        self.put("BE",country("BE"))
        self.put("BN",country("BN"))
        sh(self.git,"add",".")
        sh(self.git,"commit","-qm","baseline")
        sh(self.git,"branch","-f","readback")
    def tearDown(self):
        self.tmp.cleanup()
    def put(self,iso,obj):
        (self.git/"public/data/c"/(iso+".json")).write_text(json.dumps(obj),encoding="utf-8")
        (self.cand/"data/c"/(iso+".json")).write_text(json.dumps(obj),encoding="utf-8")
    def audit(self,minimum=2):
        return M.audit(self.cand,self.git,"readback",minimum)
    def test_no_change_passes(self):
        r=self.audit()
        self.assertEqual(r["status"],"PASS")
        self.assertEqual(r["baselineCountryFiles"],2)
    def test_missing_existing_country_blocks(self):
        (self.cand/"data/c/BN.json").unlink()
        self.assertIn("REMOVED_COUNTRY_FILES:BN",self.audit()["issues"])
    def test_rollback_date_blocks(self):
        doc=country("BE",updated="2026-10-30")
        (self.cand/"data/c/BE.json").write_text(json.dumps(doc))
        self.assertIn("COUNTRY_DATE_ROLLBACK:BE",self.audit()["issues"])
    def test_existing_agenda_wipe_blocks(self):
        doc=country("BE",agenda=[])
        (self.cand/"data/c/BE.json").write_text(json.dumps(doc))
        self.assertIn("COUNTRY_CONTENT_REMOVED:BE:agenda",self.audit()["issues"])
    def test_missing_summary_blocks(self):
        doc=country("BE",summary="")
        (self.cand/"data/c/BE.json").write_text(json.dumps(doc))
        self.assertIn("COUNTRY_CONTENT_REMOVED:BE:summary",self.audit()["issues"])
    def test_invalid_json_blocks(self):
        (self.cand/"data/c/BE.json").write_text("{")
        self.assertIn("INVALID_OR_MISSING_COUNTRY_JSON:BE",self.audit()["issues"])
    def test_too_small_baseline_blocks(self):
        self.assertIn("BASELINE_TOO_SMALL_OR_NOT_FETCHED",self.audit(193)["issues"])
    def test_nonexistent_ref_blocks(self):
        r=M.audit(self.cand,self.git,"nonexistent",2)
        self.assertIn("CANNOT_READ_FETCHED_LIVE_BASELINE",r["issues"])
    def test_extra_valid_country_allowed(self):
        (self.cand/"data/c/CY.json").write_text(json.dumps(country("CY")))
        self.assertEqual(self.audit()["status"],"PASS")
    def test_region_inventory_is_included_and_missing_region_blocks(self):
        self.put("PH-BARMM",country("PH-BARMM"))
        self.put("PT-20",country("PT-20"))
        sh(self.git,"add",".")
        sh(self.git,"commit","-qm","regions")
        sh(self.git,"branch","-f","readback")
        self.assertEqual(self.audit(4)["baselineCountryFiles"],4)
        self.assertEqual(self.audit(4)["status"],"PASS")
        (self.cand/"data/c/PH-BARMM.json").unlink()
        self.assertIn("REMOVED_COUNTRY_FILES:PH-BARMM",self.audit(4)["issues"])
    def test_actual_future_date_blocks(self):
        future=(dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date()+dt.timedelta(days=1)).isoformat()
        (self.cand/"data/c/BE.json").write_text(json.dumps(country("BE",updated=future)))
        self.assertIn("COUNTRY_FUTURE_DATE:BE",self.audit()["issues"])
    def test_date_suffix_is_invalid(self):
        (self.cand/"data/c/BE.json").write_text(json.dumps(country("BE",updated="2026-12-01garbage")))
        self.assertIn("COUNTRY_INVALID_DATE:BE",self.audit()["issues"])
    def test_invalid_candidate_date_even_if_baseline_invalid(self):
        self.put("BE",country("BE",updated="invalid"))
        sh(self.git,"add",".")
        sh(self.git,"commit","-qm","invalid baseline")
        sh(self.git,"branch","-f","readback")
        self.assertIn("COUNTRY_INVALID_DATE:BE",self.audit()["issues"])
    def test_partial_locale_loss_and_field_loss_block(self):
        doc=country("BE")
        doc["i18n"]={"es":{"summary":"Spanish","agenda":["one"]},"fr":{"summary":"French"}}
        self.put("BE",doc)
        sh(self.git,"add",".")
        sh(self.git,"commit","-qm","locale baseline")
        sh(self.git,"branch","-f","readback")
        doc["i18n"]={"es":{"summary":"Spanish"}}
        (self.cand/"data/c/BE.json").write_text(json.dumps(doc))
        issues=self.audit()["issues"]
        self.assertIn("COUNTRY_LOCALE_REMOVED:BE:fr",issues)
        self.assertIn("COUNTRY_LOCALE_FIELD_REMOVED:BE:es:agenda",issues)
    def test_locale_addition_preserves_existing_and_passes(self):
        doc=country("BE")
        doc["i18n"]={"es":{"summary":"Spanish"}}
        self.put("BE",doc)
        sh(self.git,"add",".")
        sh(self.git,"commit","-qm","locale baseline")
        sh(self.git,"branch","-f","readback")
        doc["i18n"]["fr"]={"summary":"French"}
        (self.cand/"data/c/BE.json").write_text(json.dumps(doc))
        self.assertEqual(self.audit()["status"],"PASS")

    def test_future_date_cannot_replace_valid_date(self):
        (self.cand/"data/c/BE.json").write_text(json.dumps(country("BE",updated="garbage")))
        self.assertIn("COUNTRY_DATE_ROLLBACK:BE",self.audit()["issues"])

if __name__=="__main__":
    unittest.main()

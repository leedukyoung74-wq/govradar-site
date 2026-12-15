import datetime, json, pathlib, shutil, subprocess, sys, tempfile, unittest
from unittest.mock import patch
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import country_overlay as co
from test_gpt_daily_split import sample

class OverlayRecoveryTests(unittest.TestCase):
    def test_dates_not_storage_time(self):
        v = sample()["country"]["countries"]["KE"]
        self.assertEqual(co.research_day(v, "2026-12-02"), "2026-11-22")
        for invalid in ("", "2026-02-30", "2026-12-03"):
            with self.assertRaises(ValueError):
                co.research_day({**v, "asof":invalid}, "2026-12-02")

    def test_apply_preserves_risk_date_and_does_not_roll_back_newer_country(self):
        c = sample()["country"]; v = c["countries"]["KE"]; tr = c["tr"]
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp); (root/"tools").mkdir()
            for name in ("country_import.py","tr_import.py"):
                shutil.copy(ROOT/"tools"/name, root/"tools"/name)
            target = root/"export/countries/KE.json"; target.parent.mkdir(parents=True)
            target.write_text(json.dumps({"updated":"2026-10-30","risk":{"checked":"2026-10-20","level":"low"},
                                          "i18n":{"es":{"summary":"previous Spanish"}}}))
            with patch.object(co, "ROOT", str(root)):
                self.assertEqual(co.apply_row("KE",v,tr,"2026-11-22"),"APPLIED_LOCAL")
                data = json.loads(target.read_text())
                self.assertEqual(data["updated"],"2026-11-22")
                self.assertEqual(data["risk"]["checked"],"2026-10-20")
                from pinned_translation import approved_translation
                for lang in co.LANGS:
                    wrapper=json.loads((root/"src/i18n_data"/lang/"KE.json").read_text())
                    self.assertEqual(approved_translation({**data,"iso":"KE"},wrapper,locale=lang),wrapper["translation"])
                    self.assertIsNone(approved_translation({**data,"iso":"KE","updated":"2026-11-23"},wrapper,locale=lang))
                self.assertEqual(co.apply_row("KE",v,tr,"2026-11-21"),"SKIPPED_SAME_OR_NEWER")

    def test_translation_failure_rolls_back_local_country(self):
        c = sample()["country"]
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp); target=root/"export/countries/KE.json"; target.parent.mkdir(parents=True)
            old=b'{"updated":"2026-10-30"}'; target.write_bytes(old)
            def fail_after_country(args, **kwargs):
                if "country_import.py" in args[1]:
                    target.write_text('{"updated":"2026-11-22"}')
                else:
                    raise subprocess.CalledProcessError(1,args)
            with patch.object(co,"ROOT",str(root)), patch.object(co.subprocess,"run",side_effect=fail_after_country):
                with self.assertRaises(subprocess.CalledProcessError):
                    co.apply_row("KE",c["countries"]["KE"],c["tr"],"2026-11-22")
            self.assertEqual(target.read_bytes(),old)

    def test_uncovered_changed_locale_field_rolls_back(self):
        c=sample()["country"]
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp); (root/"tools").mkdir()
            for name in ("country_import.py","tr_import.py"):
                shutil.copy(ROOT/"tools"/name,root/"tools"/name)
            target=root/"export/countries/KE.json";target.parent.mkdir(parents=True)
            old=json.dumps({"updated":"2026-10-30","en":{"watch":["old"]},"i18n":{"es":{"watch":["old Spanish"]}}}).encode()
            target.write_bytes(old)
            with patch.object(co,"ROOT",str(root)):
                with self.assertRaisesRegex(ValueError,"CHANGED_TRANSLATION_FIELD_UNCOVERED"):
                    co.apply_row("KE",c["countries"]["KE"],c["tr"],"2026-11-22")
            self.assertEqual(target.read_bytes(),old)
            self.assertFalse((root/"src/i18n_data/es/KE.json").exists())

    def test_new_contract_checked_again_at_overlay(self):
        c=sample()["country"]
        v={**c["countries"]["KE"],"asof":"2026-12-16"}
        with self.assertRaisesRegex(ValueError,"STRUCTURAL_QA_FAIL|SUBMISSION_QUALITY_FAIL"):
            co.apply_row("KE",v,c["tr"],"2026-12-16")

    def test_queue_with_no_key_is_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp); (p/"pending.json").write_text("{}")
            with patch.object(co,"DIR",str(p)), patch.object(co,"KEY",str(p/"missing.key")):
                self.assertEqual(co.apply(),1)

if __name__ == "__main__": unittest.main()

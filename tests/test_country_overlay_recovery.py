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
            target.write_text(json.dumps({"updated":"2026-10-30","risk":{"checked":"2026-10-20","level":"low"}}))
            with patch.object(co, "ROOT", str(root)):
                self.assertEqual(co.apply_row("KE",v,tr,"2026-11-22"),"APPLIED_LOCAL")
                data = json.loads(target.read_text())
                self.assertEqual(data["updated"],"2026-11-22")
                self.assertEqual(data["risk"]["checked"],"2026-10-20")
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

    def test_queue_with_no_key_is_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp); (p/"pending.json").write_text("{}")
            with patch.object(co,"DIR",str(p)), patch.object(co,"KEY",str(p/"missing.key")):
                self.assertEqual(co.apply(),1)


    def test_failed_row_restore_is_fatal_not_partial(self):
        c=sample()["country"]
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp); target=root/"export/countries/KE.json"
            target.parent.mkdir(parents=True)
            old=b'{"updated":"2026-10-30"}'
            target.write_bytes(old)
            real_write=pathlib.Path.write_bytes
            def fail_restore(p,data):
                if p==target and data==old:
                    raise OSError("fixture restore failure")
                return real_write(p,data)
            def fail_translation(args, **kwargs):
                if "country_import.py" in args[1]:
                    target.write_text('{"updated":"2026-11-22"}')
                else:
                    raise subprocess.CalledProcessError(1,args)
            with patch.object(co,"ROOT",str(root)), patch.object(co.subprocess,"run",side_effect=fail_translation), patch.object(pathlib.Path,"write_bytes",fail_restore):
                with self.assertRaises(co.RollbackFailed):
                    co.apply_row("KE",c["countries"]["KE"],c["tr"],"2026-11-22")


    def test_failure_diagnostics_are_allowlisted(self):
        self.assertEqual(co.failure_reason(ValueError("STRUCTURAL_QA_FAIL")),"STRUCTURAL_QA_FAIL")
        self.assertEqual(co.failure_reason(ValueError("secret raw text")),"UNCLASSIFIED_FAILURE")
        self.assertEqual(co.failure_reason(subprocess.CalledProcessError(1,["secret"])),"IMPORT_COMMAND_FAILED")
        self.assertEqual(co.safe_iso("CN-HK"),"CN-HK")
        self.assertEqual(co.safe_iso("untrusted decrypted text"),"INVALID_ISO")

if __name__ == "__main__": unittest.main()

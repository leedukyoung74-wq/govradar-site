"""Offline regression for independent staging retention and fatal rollback."""
import pathlib
import subprocess
import tempfile
import unittest
import shutil

ROOT=pathlib.Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"tools"/"apply_country_overlay.sh"

class CountryOverlayStagingTests(unittest.TestCase):
    def fixture(self,code):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=pathlib.Path(tmp.name)
        for p in ("export/countries","src/i18n_data/es","tools","private"):
            (root/p).mkdir(parents=True)
        (root/"export/countries/AR.json").write_text("original AR")
        (root/"export/countries/AT.json").write_text("original AT")
        (root/"src/i18n_data/es/AR.json").write_text("original ES")
        (root/"tools/country_overlay.py").write_text(
            "from pathlib import Path\n"
            "Path('export/countries/AR.json').write_text('updated AR')\n"
            "Path('src/i18n_data/es/AR.json').write_text('updated ES')\n"
            + ("Path('export/countries/AT.json').write_text('damaged AT')\n"
               "Path('src/i18n_data/es/new.json').write_text('partial file')\n" if code not in (0,3) else "")
            + "raise SystemExit("+str(code)+")\n")
        return root

    def run_overlay(self,root):
        return subprocess.run(["bash",str(SCRIPT),str(root)],capture_output=True,text=True)

    def test_partial_keeps_good_and_rejected_unchanged(self):
        root=self.fixture(3)
        p=self.run_overlay(root)
        self.assertEqual(p.returncode,0,p.stderr)
        self.assertEqual((root/"export/countries/AR.json").read_text(),"updated AR")
        self.assertEqual((root/"export/countries/AT.json").read_text(),"original AT")
        self.assertEqual((root/"src/i18n_data/es/AR.json").read_text(),"updated ES")
        self.assertIn("PARTIAL",(root/"private/setup_status.txt").read_text())

    def test_fatal_restores_both_trees_and_blocks_build(self):
        root=self.fixture(1)
        p=self.run_overlay(root)
        self.assertNotEqual(p.returncode,0)
        self.assertEqual((root/"export/countries/AR.json").read_text(),"original AR")
        self.assertEqual((root/"export/countries/AT.json").read_text(),"original AT")
        self.assertEqual((root/"src/i18n_data/es/AR.json").read_text(),"original ES")
        self.assertFalse((root/"src/i18n_data/es/new.json").exists())
        self.assertIn("FAILED",(root/"private/setup_status.txt").read_text())

    def test_success_keeps_updates(self):
        root=self.fixture(0)
        self.assertEqual(self.run_overlay(root).returncode,0)
        self.assertEqual((root/"export/countries/AR.json").read_text(),"updated AR")

    def test_no_original_translation_tree_on_fatal(self):
        root=self.fixture(1)
        shutil.rmtree(root/"src/i18n_data")
        f=root/"tools/country_overlay.py"
        f.write_text("from pathlib import Path\nPath('src/i18n_data/es').mkdir(parents=True)\n"+f.read_text())
        self.assertNotEqual(self.run_overlay(root).returncode,0)
        self.assertFalse((root/"src/i18n_data").exists())

    def test_publish_safety_order_and_dry_run(self):
        s=(ROOT/"tools/publish_cf.sh").read_text()
        for required in ("vault_guard.sh","check_country_release_parity.py","leak_check.sh","PUBLISH_DRY_RUN","git push -q origin live"):
            self.assertIn(required,s)
        self.assertLess(s.index("vault_guard.sh"),s.index("check_country_release_parity.py"))
        self.assertLess(s.index("check_country_release_parity.py"),s.index("leak_check.sh"))
        self.assertLess(s.index("leak_check.sh"),s.index("PUBLISH_DRY_RUN"))
        self.assertLess(s.index("PUBLISH_DRY_RUN"),s.index("git push -q origin live"))
        w=(ROOT/".github/workflows/publish.yml").read_text()
        for item in ("src_ref","dry_run","WMM_LEAK_KEY","PUBLISH_DRY_RUN","environment: govradar-publish"):
            self.assertIn(item,w)
        self.assertIn("bash tools/apply_country_overlay.sh .",(ROOT/"tools/daily_setup.sh").read_text())

if __name__=="__main__":
    unittest.main()

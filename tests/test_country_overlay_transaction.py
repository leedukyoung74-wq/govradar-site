"""Offline checks for the exact country transaction helper and publish shell boundaries."""
import pathlib
import subprocess
import tempfile
import unittest
import os
ROOT=pathlib.Path(__file__).resolve().parents[1]
HELPER=ROOT/'tools/country_overlay_transaction.sh'

class TransactionTests(unittest.TestCase):
    def setup_root(self, path, translations=True, fail=False):
        p=pathlib.Path(path)
        (p/'export/countries').mkdir(parents=True)
        (p/'export/countries/KR.json').write_text('OLD')
        (p/'src').mkdir()
        if translations:
            (p/'src/i18n_data/en').mkdir(parents=True)
            (p/'src/i18n_data/en/KR.json').write_text('OLD_TRANSLATION')
        (p/'tools').mkdir()
        (p/'tools/country_overlay.py').write_text(
            "from pathlib import Path\n"
            "Path('export/countries/KR.json').write_text('NEW')\n"
            "Path('src/i18n_data/en').mkdir(parents=True,exist_ok=True)\n"
            "Path('src/i18n_data/en/KR.json').write_text('NEW_TRANSLATION')\n"
            + ("raise SystemExit(1)\n" if fail else "raise SystemExit(0)\n"))
        return p
    def run_helper(self,p,env=None):
        return subprocess.run(['bash',str(HELPER),str(p)],capture_output=True,text=True,env=env)
    def test_success_keeps_changes(self):
        with tempfile.TemporaryDirectory() as d:
            p=self.setup_root(d)
            r=self.run_helper(p)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            self.assertEqual((p/'export/countries/KR.json').read_text(),'NEW')
            self.assertEqual((p/'src/i18n_data/en/KR.json').read_text(),'NEW_TRANSLATION')
            self.assertFalse(list((p/'private').glob('overlay-backup.*')))
    def test_failure_restores_both_and_blocks(self):
        with tempfile.TemporaryDirectory() as d:
            p=self.setup_root(d,fail=True)
            r=self.run_helper(p)
            self.assertNotEqual(r.returncode,0)
            self.assertEqual((p/'export/countries/KR.json').read_text(),'OLD')
            self.assertEqual((p/'src/i18n_data/en/KR.json').read_text(),'OLD_TRANSLATION')
            self.assertIn('FAILED_RESTORED_STOP_PUBLISH',(p/'private/setup_status.txt').read_text())
    def test_absent_translation_tree_restored_as_absent(self):
        with tempfile.TemporaryDirectory() as d:
            p=self.setup_root(d,translations=False,fail=True)
            self.assertNotEqual(self.run_helper(p).returncode,0)
            self.assertFalse((p/'src/i18n_data').exists())
    def test_backup_failure_prevents_overlay(self):
        with tempfile.TemporaryDirectory() as d:
            p=self.setup_root(d)
            bin=p/'bin'; bin.mkdir()
            cp=bin/'cp'; cp.write_text('#!/bin/sh\nexit 1\n');cp.chmod(0o755)
            env=dict(os.environ,PATH=str(bin)+os.pathsep+os.environ['PATH'])
            self.assertNotEqual(self.run_helper(p,env).returncode,0)
            self.assertEqual((p/'export/countries/KR.json').read_text(),'OLD')
            self.assertIn('BLOCKED_EXPORT_BACKUP',(p/'private/setup_status.txt').read_text())
    def test_symlink_baseline_blocks(self):
        with tempfile.TemporaryDirectory() as d:
            p=self.setup_root(d)
            (p/'export').rename(p/'other_export')
            (p/'export').symlink_to(p/'other_export',target_is_directory=True)
            self.assertNotEqual(self.run_helper(p).returncode,0)
            self.assertEqual((p/'other_export/countries/KR.json').read_text(),'OLD')
    def test_exact_caller_has_fail_closed_boundaries(self):
        d=(ROOT/'tools/daily_setup.sh').read_text()
        w=(ROOT/'.github/workflows/publish.yml').read_text()
        self.assertIn('python3 tools/vault.py unpack\n',d)
        self.assertIn('bash tools/country_overlay_transaction.sh .\n',d)
        self.assertNotIn('country overlay skipped',d)
        for name in ('Restore data','Build','Publish to live'):
            step=w.split('      - name: '+name,1)[1].split('      - name:',1)[0]
            self.assertIn('set -Eeuo pipefail',step)
        self.assertIn('if ! bash site/tools/daily_setup.sh',w)
        self.assertIn('exit 1',w.split('if ! bash site/tools/daily_setup.sh',1)[1].split('fi',1)[0])
    def test_shell_syntax_and_pipeline_failure(self):
        for path in (HELPER,ROOT/'tools/daily_setup.sh'):
            r=subprocess.run(['bash','-n',str(path)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)
        r=subprocess.run(['bash','-c','set -Eeuo pipefail; (exit 7) | tail -3; echo SHOULD_NOT_RUN'],capture_output=True,text=True)
        self.assertEqual(r.returncode,7)
        self.assertNotIn('SHOULD_NOT_RUN',r.stdout)

if __name__=='__main__': unittest.main()

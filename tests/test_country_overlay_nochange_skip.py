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
            langs={lang:{iso:{"s":"Original facts","l":"Prime minister"}} for lang in co.LANGS}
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

if __name__=="__main__":
    unittest.main()

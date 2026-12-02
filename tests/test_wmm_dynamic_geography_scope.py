import json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from wmm_geography_scope import scope,counts
from wmm_industry_routes import make,read,render
from wmm_acquisition_ledger import ledger

class DynamicScopeTests(unittest.TestCase):
    def test_dynamic_expansion_from_reviewed_registry(self):
        national,regions=scope(ROOT)
        # Synthetic test-only region; never a real territorial designation.
        fixture={"iso":"KR-QAONLY","parent":"KR","type":"auto","ko":"테스트 전용","en":"Synthetic QA only","f":""}
        with tempfile.TemporaryDirectory() as t:
            folder=Path(t)/"src";folder.mkdir()
            (folder/"countries_meta.json").write_text(json.dumps(national),encoding="utf8")
            (folder/"regions.json").write_text(json.dumps(regions+[fixture]),encoding="utf8")
            new_scope=scope(Path(t))
            self.assertEqual(counts(*new_scope)["target_routes"],8680)
            self.assertEqual(counts(*new_scope)["target_fields"],217000)
            with patch("wmm_industry_routes.scope",return_value=new_scope),patch("news_reference_directory.scope",return_value=new_scope):
                c=make(ROOT)
            self.assertEqual(c["coverage"]["regions"],24)
            self.assertEqual(c["coverage"]["target_routes"],8680)
            self.assertEqual(c["countries"]["KR-QAONLY"]["local_references"],[])
            for lang in ("ko","en","es","fr","ar","vi","id"):
                self.assertEqual(render(c,"KR-QAONLY",lang).count("<li>"),40)
            out=ledger(c,read(ROOT,"src/wmm_acquisition_dimensions.json"))
            self.assertEqual(out["coverage"]["target_fields"],217000)
            self.assertEqual(out["coverage"]["missing_fields"],217000)
            self.assertEqual(out["coverage"]["verified_fields"],0)
            (folder/"regions.json").write_text(json.dumps(regions+[fixture,fixture]),encoding="utf8")
            with self.assertRaises(ValueError): scope(Path(t))
    def test_current_registry(self):
        self.assertEqual(counts(*scope(ROOT))["target_fields"],216000)

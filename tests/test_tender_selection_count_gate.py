"""Tender selection metadata must agree with stored items before publish."""
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import quality_gate as QG

class SelectionCountGateTests(unittest.TestCase):
    def test_metadata_missing_or_invalid_is_rejected(self):
        for extra in ({"eligible_count":3,"omitted_by_publish_cap":0},
                      {"eligible_count":0,"omitted_by_publish_cap":-1},
                      {"eligible_count":0},
                      {"eligible_count":False,"omitted_by_publish_cap":0}):
            with self.subTest(extra=extra):
                result=QG.check({"tenders.json":{"count":0,"items":[],**extra}}, {})
                self.assertIn("tender selection counts inconsistent", result)
    def test_consistent_or_legacy_metadata_has_no_new_failure(self):
        for extra in ({},{"eligible_count":5,"omitted_by_publish_cap":5}):
            result=QG.check({"tenders.json":{"count":0,"items":[],**extra}}, {})
            self.assertNotIn("tender selection counts inconsistent",result)

if __name__ == "__main__":
    unittest.main()

"""Read-only regression checks for daily FORESIGHT ingestion status."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "foresight_apply.py"
spec = importlib.util.spec_from_file_location("foresight_apply", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class ForesightStatusTest(unittest.TestCase):
    def invoke(self, payload):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            source = folder / "daily.txt"
            target = folder / "existing.json"
            report = folder / "report.json"
            source.write_text(
                "===JSON START===\n" + json.dumps(payload, ensure_ascii=False)
                + "\n===JSON END===\n", encoding="utf-8"
            )
            rc = module.main([str(SCRIPT), str(source), str(target),
                              "--report", str(report), "--today", "2026-12-01"])
            return rc, json.loads(report.read_text(encoding="utf-8")), target.exists()

    def test_empty_daily_document_does_not_publish(self):
        rc, report, modified = self.invoke({
            "date": "2026-12-01", "records": [], "updates": [],
            "scenarios": [], "latest_ko": [], "latest_en": []
        })
        self.assertEqual(rc, 3)
        self.assertEqual(report["result"], "EMPTY_FILE")
        self.assertEqual(report["submitted"], 0)
        self.assertEqual(report["applied"], 0)
        self.assertFalse(modified)

    def test_empty_structural_json_not_misreported_as_success(self):
        rc, report, modified = self.invoke({})
        self.assertEqual((rc, report["result"], modified), (3, "EMPTY_FILE", False))

    def test_top_level_list_is_schema_failure(self):
        rc, report, modified = self.invoke([])
        self.assertEqual((rc, report["result"], modified), (2, "SCHEMA_FAIL", False))

    def test_bad_scenarios_type_is_schema_failure(self):
        rc, report, modified = self.invoke({"scenarios": {"kp": {"now_ko": "x"}}})
        self.assertEqual((rc, report["result"], modified), (2, "SCHEMA_FAIL", False))

    def test_rejected_item_is_reported_separately(self):
        rc, report, modified = self.invoke({"records": [{"i": "BAD"}]})
        self.assertEqual(rc, 3)
        self.assertEqual(report["result"], "REJECTED_ITEMS")
        self.assertEqual(report["submitted"], 1)
        self.assertEqual(len(report["records"]), 1)
        self.assertFalse(modified)


if __name__ == "__main__":
    unittest.main()

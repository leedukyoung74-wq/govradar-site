"""Regression test: the public todo queue must not silently truncate the backlog."""
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "todo_list.py"


class TodoFullQueueTests(unittest.TestCase):
    def test_all_countries_in_queue_and_oldest_first(self):
        with tempfile.TemporaryDirectory() as tmp:
            pub = pathlib.Path(tmp)
            (pub / "data" / "c").mkdir(parents=True)
            countries = []
            for idx in range(16):
                iso = "A" + chr(ord("A") + idx)
                countries.append({"iso": iso, "slug": f"example-{idx}", "names": {"ko": f"시험 {idx}", "en": f"Test {idx}"}})
                (pub / "data" / "c" / f"{iso}.json").write_text(
                    json.dumps({"iso": iso, "updated": f"2026-10-{idx + 1:02d}", "leader": "unverified"}),
                    encoding="utf-8",
                )
            (pub / "data" / "countries.json").write_text(json.dumps(countries), encoding="utf-8")
            subprocess.run([sys.executable, str(SCRIPT), str(pub)], check=True, capture_output=True, text=True)
            result = json.loads((pub / "data" / "todo.json").read_text(encoding="utf-8"))
            self.assertEqual(result["total_countries"], 16)
            self.assertFalse(result["queue_complete"])
            self.assertEqual(len(result["countries"]), 16)
            self.assertEqual(result["countries"][0]["iso"], "AA")
            self.assertEqual(result["countries"][-1]["iso"], "AP")
            self.assertTrue(all("auto_facts" in row and "leader_now" in row for row in result["countries"]))
            self.assertEqual(len({row["iso"] for row in result["countries"]}), 16)

    def test_bad_data_never_invents_country_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            pub = pathlib.Path(tmp)
            (pub / "data" / "c").mkdir(parents=True)
            (pub / "data" / "countries.json").write_text(json.dumps([{"iso": "KR", "slug": "korea", "names": {}}]))
            (pub / "data" / "c" / "KR.json").write_text("{bad json")
            subprocess.run([sys.executable, str(SCRIPT), str(pub)], check=True, capture_output=True)
            result = json.loads((pub / "data" / "todo.json").read_text())
            self.assertEqual(result["total_countries"], 0)
            self.assertFalse(result["queue_complete"])
            self.assertEqual(result["countries"], [])


if __name__ == "__main__":
    unittest.main()

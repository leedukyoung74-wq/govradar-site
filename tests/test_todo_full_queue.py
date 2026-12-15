"""Regression test: the public todo queue must not silently truncate the backlog."""
import datetime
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
            self.assertEqual(result["total_countries"], 1)
            self.assertEqual(result["missing_country_records"], 1)
            self.assertFalse(result["queue_complete"])
            self.assertEqual(result["countries"][0]["updated"], "")
            self.assertTrue(result["countries"][0]["missing_record"])


    def test_193_countries_and_23_regions_are_separate(self):
        with tempfile.TemporaryDirectory() as tmp:
            pub = pathlib.Path(tmp)
            (pub / "data" / "c").mkdir(parents=True)
            codes = [chr(65 + a) + chr(65 + b) for a in range(8) for b in range(26)][:193]
            countries = [{"iso": iso, "slug": f"country-{iso.lower()}",
                          "names": {"ko": iso, "en": iso}} for iso in codes]
            regions = [{"code": f"{codes[0]}-R{i:02d}", "parent": codes[0],
                        "type": "auto", "slug": f"region-{i}", "ko": f"지역{i}",
                        "en": f"Region {i}"} for i in range(23)]
            (pub / "data" / "countries.json").write_text(json.dumps(countries), encoding="utf-8")
            (pub / "data" / "regions.json").write_text(json.dumps(regions), encoding="utf-8")
            for iso in codes:
                (pub / "data" / "c" / f"{iso}.json").write_text(
                    json.dumps({"iso": iso, "updated": "2026-10-30", "leader": "unverified"}))
            for row in regions:
                (pub / "data" / "c" / (row["code"] + ".json")).write_text(
                    json.dumps({"iso": row["code"], "updated": "2026-10-30", "leader": "regional"}))
            subprocess.run([sys.executable, str(SCRIPT), str(pub)],
                           check=True, capture_output=True, text=True)
            out = json.loads((pub / "data" / "todo.json").read_text(encoding="utf-8"))
            self.assertEqual((out["total_countries"], out["total_regions"]), (193, 23))
            self.assertTrue(out["queue_complete"])
            self.assertEqual((out["missing_country_records"], out["missing_region_records"]), (0, 0))
            self.assertEqual(len(out["countries"]), 193)
            self.assertEqual(len(out["regions"]), 23)
            self.assertEqual(out["regions"][0]["parent"], codes[0])
            self.assertFalse(any("auto_facts" in r for r in out["regions"]))
            self.assertTrue(all("auto_facts" in c for c in out["countries"]))
            (pub / "data" / "c" / (regions[0]["code"] + ".json")).unlink()
            subprocess.run([sys.executable, str(SCRIPT), str(pub)],
                           check=True, capture_output=True, text=True)
            out = json.loads((pub / "data" / "todo.json").read_text(encoding="utf-8"))
            self.assertFalse(out["queue_complete"])
            self.assertEqual(out["missing_region_records"], 1)
            self.assertEqual(out["regions"][0]["updated"], "")


    def test_translation_presence_and_strict_queue_gate(self):
        sys.path.insert(0, str(ROOT / "tools"))
        from todo_list import _row
        with tempfile.TemporaryDirectory() as tmp:
            pub = pathlib.Path(tmp)
            (pub / "data" / "c").mkdir(parents=True)
            (pub / "data" / "countries.json").write_text(json.dumps([{"iso": "KR", "slug": "korea"}]))
            (pub / "data" / "c" / "KR.json").write_text(json.dumps({
                "iso":"KR", "updated":"2026-10-30", "en":{"summary":"x"},
                "i18n":{"es":{"s":"x"}, "fr":{}, "ar":[], "vi":None}
            }))
            r = _row("KR","Korea","Korea","korea",tmp)
            self.assertTrue(r["record_identity_matches"])
            self.assertEqual(r["missing_translation_payloads"], ["fr","ar","vi","id"])
            proc = subprocess.run([sys.executable,str(SCRIPT),tmp,"--require-complete"],capture_output=True,text=True)
            self.assertNotEqual(proc.returncode,0)
            output=json.loads((pub/"data"/"todo.json").read_text())
            self.assertFalse(output["translation_quality_verified"])
            self.assertEqual(output["missing_translation_payloads_by_language"]["fr"],1)
            self.assertEqual(output["missing_translation_payloads_by_language"]["es"],0)

    def test_missing_invalid_and_future_dates_never_count_as_current(self):
        sys.path.insert(0, str(ROOT / "tools"))
        from todo_list import freshness
        day = datetime.date(2026, 12, 2)
        for value in ("", "not-a-date", "2026-02-30", "2026-12-03"):
            self.assertEqual(freshness({"updated": value}, day), "INVALID_DATE")
        self.assertEqual(freshness({"missing_record": True}, day), "MISSING")
        self.assertEqual(freshness({"updated": "2026-11-17"}, day), "STALE")
        self.assertEqual(freshness({"updated": "2026-11-18"}, day), "CURRENT")


if __name__ == "__main__":
    unittest.main()

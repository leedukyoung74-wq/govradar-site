"""Exact geography x sector WDI evidence mapping, with no fabricated industry facts.

Offline fixtures; neither paid APIs nor actual production publication.
"""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from wmm_industry_routes import make
from wmm_industry_evidence import assemble, write_atomic, SOURCE_STATUS


def row(code, values, state="SOURCE_RESPONSE_OK", label=""):
    from wmm_industry_wdi import INDICATORS
    return {"status": state, "related_industries": INDICATORS[code][2],
            "source_url": "https://api.worldbank.org/irrelevant-untrusted-label",
            "last_success": "2026-12-02T09:00Z",
            "observations": values}


def inputs(rows):
    return {"source": "World Bank WDI", "status": SOURCE_STATUS,
            "checked_at": "2026-12-02T14:00+09:00",
            "indicators": rows}


def sector(result, geo, sid):
    return next(x for x in result["countries"][geo]["industries"]
                if x["sector"] == sid)


class ExactSectorEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = make(ROOT)
        cls.code = "NV.AGR.TOTL.ZS"

    def test_full_geography_and_40_sector_matrix_with_zero_verified(self):
        r = assemble(self.catalog, inputs({}), year=2026)
        c = r["coverage"]
        self.assertEqual((c["countries"], c["regions"], c["industry_count"]), (193, 23, 40))
        self.assertEqual(c["country_sector_pairs"], 8640)
        self.assertEqual(c["pairs_with_official_wdi_context"], 0)
        self.assertEqual(c["pairs_without_wdi_context"], 8640)
        self.assertEqual(c["independent_verified_sector_pairs"], 0)
        self.assertEqual(len(r["countries"]["KR"]["industries"]), 40)
        self.assertEqual(len(r["countries"]["CN-HK"]["industries"]), 40)

    def test_zero_is_real_value_and_original_year_is_preserved(self):
        r = assemble(self.catalog, inputs({
            self.code: row(self.code, {"KR": {"value": 0, "year": 2023}})
        }), year=2026)
        k = sector(r, "KR", "01")
        self.assertEqual(k["official_statistics_context"][0]["value"], 0)
        self.assertEqual(k["official_statistics_context"][0]["year"], 2023)
        self.assertEqual(k["official_statistics_context"][0]["indicator"], self.code)
        self.assertIn("api.worldbank.org/v2/", k["official_statistics_context"][0]["source_url"])
        self.assertFalse(k["independent_fact_check_passed"])
        self.assertFalse(k["sector_market_size_verified"])
        self.assertEqual(sector(r, "KR", "03")["official_statistics_context"], [])

    def test_parent_china_never_fills_hong_kong_region(self):
        r = assemble(self.catalog, inputs({
            self.code: row(self.code, {"CN": {"value": 31.2, "year": 2024}})
        }), year=2026)
        self.assertTrue(sector(r, "CN", "01")["official_statistics_context"])
        self.assertEqual(sector(r, "CN-HK", "01")["official_statistics_context"], [])
        self.assertEqual(r["countries"]["CN-HK"]["parent"], "CN")

    def test_exact_hong_kong_observation_does_not_fill_china(self):
        r = assemble(self.catalog, inputs({
            self.code: row(self.code, {"CN-HK": {"value": 12, "year": 2024}})
        }), year=2026)
        self.assertEqual(sector(r, "CN", "01")["official_statistics_context"], [])
        self.assertEqual(sector(r, "CN-HK", "01")["official_statistics_context"][0]["value"], 12)

    def test_failed_source_never_revives_prior_observations_as_fresh(self):
        stale = row(self.code, {"KR": {"value": 11.3, "year": 2022}}, state="DELAYED")
        delayed = assemble(self.catalog, inputs({self.code: stale}), year=2026)
        item = sector(delayed, "KR", "01")["official_statistics_context"][0]
        self.assertEqual(item["source_state"], "DELAYED")
        self.assertEqual(item["provenance"], "LAST_GOOD_SOURCE_DELAYED_NOT_FRESH")
        self.assertTrue(delayed["coverage"]["pairs_with_only_delayed_context"] > 0)
        failed = row(self.code, {"KR": {"value": 11.3, "year": 2022}}, state="FAILED")
        obj = assemble(self.catalog, inputs({self.code: failed}), year=2026)
        self.assertEqual(sector(obj, "KR", "01")["official_statistics_context"], [])
        self.assertEqual(obj["coverage"]["pairs_with_official_wdi_context"], 0)

    def test_bad_mapping_schema_and_invalid_year_fail_closed(self):
        item = row(self.code, {"KR": {"value": 4.2, "year": 2099}})
        with self.assertRaises(ValueError):
            assemble(self.catalog, inputs({self.code: item}), year=2026)
        item = row(self.code, {"KR": {"value": True, "year": 2024}})
        with self.assertRaises(ValueError):
            assemble(self.catalog, inputs({self.code: item}), year=2026)
        item = row(self.code, {"KR": {"value": 4.2, "year": 2024}})
        item["related_industries"] = ["40"]
        with self.assertRaises(ValueError):
            assemble(self.catalog, inputs({self.code: item}), year=2026)
        with self.assertRaises(ValueError):
            assemble(self.catalog, inputs({"UNKNOWN": item}), year=2026)

    def test_atomic_write_only_creates_requested_offline_artifact(self):
        obj = assemble(self.catalog, inputs({}), year=2026)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "review-only.json"
            write_atomic(path, obj)
            restored = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(restored["status"], "OFFLINE_REVIEW_NOT_PUBLISHED")
            self.assertEqual(restored["coverage"]["independent_verified_sector_pairs"], 0)


if __name__ == "__main__":
    unittest.main()

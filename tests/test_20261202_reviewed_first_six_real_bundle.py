"""Validate real first-six 2026-12-02 review file; purely offline, no deploy.
A PASS means structural and semantic static rules only, NOT source acceptance.
"""
import json
import pathlib
import sys
import unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
import inbox_check as countryQA

DOC=ROOT/"review_only"/"GPT_DAILY_20261202_2_CORRECTED_CLAUDE_REVIEW_ONLY.txt"
ISO=("BE","BN","CO","CY","DK","EG")
LANGS=("es","fr","ar","vi","id")
MOH="https://moh.gov.bn/tender/dss-aq-proc-b50k-2026-2027-054-qc/"

class ReviewedFirstSix(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=json.loads(DOC.read_text(encoding="utf-8"))
        cls.c=cls.d["country"]["countries"]
        cls.tr=cls.d["country"]["tr"]

    def test_exact_first_six_and_review_only(self):
        self.assertEqual(tuple(self.c),ISO)
        self.assertIn("NOT_EXECUTED",self.d["notes"]["publication"])

    def test_country_structural_quality(self):
        for iso in ISO:
            with self.subTest(iso=iso):
                err=countryQA.submission_quality(iso,self.c[iso],self.tr)
                self.assertEqual(err,[],"; ".join(err))

    def test_country_nonnetwork_content_quality(self):
        for iso in ISO:
            with self.subTest(iso=iso):
                self.assertEqual(countryQA.check_country(iso,self.c[iso],self.tr,net=False),[])

    def test_country_distinct_original_facts(self):
        self.assertEqual(countryQA.sentence_repeats(self.c),set())

    def test_business_why_translations_are_index_matched(self):
        for iso in ISO:
            count=len(self.c[iso]["biz"])
            for lang in LANGS:
                with self.subTest(iso=iso,lang=lang):
                    self.assertEqual(len(self.tr[lang][iso]["w"]),count)
                    self.assertEqual(len(self.tr[lang][iso]["b"]),count)
                    self.assertEqual(len(self.tr[lang][iso]["t"]),count)

    def test_moh_brunei_notice_is_individual_and_current(self):
        self.assertEqual(self.c["BN"]["biz"][2]["basis"],MOH)
        self.assertIn(MOH,[x["url"] for x in self.c["BN"]["sources"]])
        self.assertIn("2027-01-09",self.c["BN"]["watch"][1])

    def test_cyprus_contradiction_explicit_hold_in_seven_locales(self):
        x=self.c["CY"]
        self.assertIn("실제 체결 여부",x["summary"])
        self.assertIn("cannot be independently confirmed",x["en"]["summary"])
        self.assertIn("PUBLISH_HOLD",self.d["notes"]["primary_source_corrections"][1]["status"])
        for lang in LANGS:
            self.assertIn("AMIF",self.tr[lang]["CY"]["s"])

if __name__=="__main__":
    unittest.main()

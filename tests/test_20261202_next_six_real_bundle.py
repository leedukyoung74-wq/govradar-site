"""No-network real next-six country QA, combined with earlier corrected first six.
Pass proves mechanical policy conformance only, never fresh live publication or factual source review.
"""
import json
import pathlib
import sys
import unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
import inbox_check as QA

D1=ROOT/"review_only/GPT_DAILY_20261202_2_CORRECTED_CLAUDE_REVIEW_ONLY.txt"
D2=ROOT/"review_only/GPT_DAILY_20261202_NEXT6_7LANG_CLAUDE_REVIEW_ONLY.txt"
ISO=("FI","IE","IL","IQ","JM","KR")
FIRST6=("BE","BN","CO","CY","DK","EG")
LANGS=("es","fr","ar","vi","id")

class ReviewNextSix(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old=json.loads(D1.read_text(encoding="utf-8"))
        cls.doc=json.loads(D2.read_text(encoding="utf-8"))
        cls.c=cls.doc["country"]["countries"]
        cls.tr=cls.doc["country"]["tr"]

    def test_exact_next_six_in_queue_order_and_never_published(self):
        self.assertEqual(tuple(self.c.keys()),ISO)
        self.assertEqual(self.doc["notes"]["publication"],"NOT_EXECUTED")
        self.assertEqual(self.doc["country"]["tenders"],[])
        self.assertIn("IQ_LEADERS_REQUIRE_OFFICIAL_CONFIRMATION",self.doc["notes"]["publication_holds"])

    def test_real_six_country_submission_quality(self):
        for iso in ISO:
            with self.subTest(iso=iso):
                issues=QA.submission_quality(iso,self.c[iso],self.tr)
                self.assertEqual(issues,[],"; ".join(issues))

    def test_real_six_country_full_offline_policy(self):
        for iso in ISO:
            with self.subTest(iso=iso):
                issues=QA.check_country(iso,self.c[iso],self.tr,net=False)
                self.assertEqual(issues,[],"; ".join(issues))
                self.assertEqual(QA.quality(self.c[iso]),[])

    def test_no_repeated_country_specific_korean_sentences_across_all_twelve(self):
        combined={**self.old["country"]["countries"],**self.c}
        self.assertEqual(len(combined),12)
        self.assertEqual(QA.sentence_repeats(combined),set())
        self.assertEqual(QA.template_repeats(combined),set())

    def test_every_translation_why_maps_exactly_to_business_count_not_watch(self):
        for iso in ISO:
            v=self.c[iso]
            for lang in LANGS:
                with self.subTest(iso=iso,lang=lang):
                    t=self.tr[lang][iso]
                    self.assertEqual(len(t["w"]),len(v["biz"]))
                    self.assertEqual(len(t["a"]),len(v["agenda"]))
                    self.assertEqual(len(t["n"]),len(v["needs"]))
                    self.assertEqual(len(t["b"]),len(v["biz"]))
                    self.assertEqual(len(t["t"]),len(v["biz"]))
                    self.assertNotEqual(t["w"],t["a"])
                    self.assertEqual(len(set(t["w"])),len(t["w"]))

    def test_israel_grant_deadlines_expired_and_government_caveat(self):
        x=self.c["IL"]
        self.assertIn("11월 18일",x["summary"])
        self.assertIn("11월 25일",x["summary"])
        self.assertIn("가디 아이젠코트",x["leader"])
        self.assertTrue(any("마감" in y for y in x["watch"]))

    def test_iraq_current_leaders_on_hold(self):
        self.assertIn("보류",self.c["IQ"]["leader"])
        self.assertIn("held",self.c["IQ"]["en"]["leader"])

    def test_korea_both_notices_correctly_classified_as_support(self):
        x=self.c["KR"]
        ids={s["url"].split("pblancId=")[1] for s in x["sources"] if "pblancId=" in s["url"]}
        self.assertEqual(ids,{"PBLN_000000000128167","PBLN_000000000128124"})
        self.assertIn("12월 7일",x["watch"][0])
        self.assertIn("12월 31일",x["watch"][1])
        self.assertIn("입찰",x["risk"]["text"])

if __name__=="__main__":unittest.main()

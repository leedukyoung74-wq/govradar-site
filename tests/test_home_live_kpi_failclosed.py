"""Ensure initial GOV RADAR home HTML never asserts stale tender counts or dates."""
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]

class HomepageSafeFallbackTests(unittest.TestCase):
    def setUp(self):
        self.source=(ROOT/"build.py").read_text(encoding="utf-8")

    def test_live_tender_and_update_start_unknown_not_old_values(self):
        self.assertIn('<b id="kp-t">—</b>',self.source)
        self.assertIn('<b id="kp-u">—</b>',self.source)
        self.assertNotIn('<b id="kp-t">{n_t}</b>',self.source)

    def test_only_recent_valid_feed_can_set_metric(self):
        pages=(ROOT/"pages3.py").read_text(encoding="utf8")
        self.assertIn('data/feeds/tenders.json',pages)
        self.assertIn('age>108000000',pages)
        self.assertIn('j.count!==j.items.length',pages)
        self.assertIn('GRDL.info(j.updated,"",now)',pages)
        self.assertIn('put("kp-t",s?fmt.format(s.total):"–")',pages)
        self.assertNotIn('Number.isInteger(d.n.open)&&d.n.open>=0',self.source)

    def test_member_price_consistent_with_published_krw(self):
        self.assertIn('분석 회원 월 20,000원',self.source)
        self.assertIn('analysis member US$20/mo',self.source)
        self.assertNotIn('분석 회원 월 19,800원',self.source)

if __name__=="__main__":
    unittest.main()

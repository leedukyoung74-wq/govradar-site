"""Public today counters fail closed when fetched data is stale or future-dated."""
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]


class PublicTodayTimestampGateTests(unittest.TestCase):
    def test_home_dynamic_zero_is_not_ignored(self):
        source=(ROOT/"pages3.py").read_text(encoding="utf-8")
        self.assertIn('put("kp-t",s?fmt.format(s.total):"–")',source)
        self.assertIn('put("td-open",s?fmt.format(s.total):"–")',source)
        self.assertIn("total:rows.length",source)

    def test_home_requires_current_source_before_overwriting_static_fallback(self):
        source=(ROOT/"pages3.py").read_text(encoding="utf-8")
        self.assertIn("age>108000000) return null",source)
        self.assertIn("age< -300000",source)
        self.assertIn('GRDL.info(j.updated,"",now)',source)
        self.assertIn("if(rows===null){unavailable()",source)

    def test_today_band_never_marks_old_feed_as_today(self):
        source=(ROOT/"pages3.py").read_text(encoding="utf-8")
        self.assertIn("age>108000000)throw 0",source)
        self.assertIn("age< -300000",source)


if __name__=="__main__":
    unittest.main()

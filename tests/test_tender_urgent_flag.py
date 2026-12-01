import datetime, os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import feed_tenders as FT  # noqa: E402


class UrgentFlag(unittest.TestCase):
    R = datetime.date(2026, 12, 1)

    def test_expired_by_korean_date_is_never_urgent(self):
        self.assertFalse(FT.urgent_flag("2026-11-30", self.R))
        self.assertFalse(FT.urgent_flag("2026-11-29", self.R))

    def test_d0_to_d2_urgent(self):
        for d in ("2026-12-01", "2026-12-02", "2026-12-03"):
            self.assertTrue(FT.urgent_flag(d, self.R), d)

    def test_later_or_bad_not_urgent(self):
        self.assertFalse(FT.urgent_flag("2026-12-04", self.R))
        self.assertFalse(FT.urgent_flag("", self.R))
        self.assertFalse(FT.urgent_flag("soon", self.R))

    def test_current_feed_has_no_expired_urgent_after_fix(self):
        p = os.path.join(os.path.dirname(__file__), "..", "data_branch", "feeds", "tenders.json")
        if not os.path.exists(p):
            self.skipTest("data branch not checked out")
        import json
        items = json.load(open(p, encoding="utf-8")).get("items", [])
        bad = [x for x in items if FT.urgent_flag(x.get("deadline", ""), self.R) and x["deadline"][:10] < "2026-12-01"]
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()

import datetime as dt
import unittest
from ops.wmm_public_briefing_freshness import check_html, run

class Tests(unittest.TestCase):
    def test_korean_stale(self):
        r=check_html("<h2>해설 갱신 2026-11-09</h2>",dt.date(2026,11,30),"ko")
        self.assertEqual(r["result"],"STALE_EDITORIAL_BRIEFING")
        self.assertEqual(r["age_days"],21)
    def test_recent(self):
        self.assertEqual(check_html("Briefing updated 2026-11-29",dt.date(2026,11,30),"en")["result"],"RECENT_EDITORIAL_DATE")
    def test_unknown(self):
        self.assertTrue(check_html("datos del gobierno",dt.date(2026,11,30),"es")["needs_human_review"])
    def test_future(self):
        self.assertEqual(check_html("Briefing updated 2026-12-05",dt.date(2026,11,30),"en")["result"],"INVALID_FUTURE_DATE")
    def test_all_seven(self):
        result=run(dt.date(2026,11,30),lambda loc:"Briefing updated 2026-11-29")
        self.assertEqual(len(result["locales"]),7)
        self.assertEqual(result["result"],"PASS_EDITORIAL_DATES")
    def test_stale_fails_review(self):
        result=run(dt.date(2026,11,30),lambda loc:"해설 갱신 2026-11-09" if loc=="ko" else "Briefing updated 2026-11-29")
        self.assertEqual(result["result"],"REVIEW_REQUIRED")
    def test_fetch_errors(self):
        def fails(locale):
            raise TimeoutError()
        self.assertTrue(all(r["result"]=="FETCH_FAILED" for r in run(dt.date(2026,11,30),fails)["locales"]))

if __name__=="__main__":
    unittest.main()

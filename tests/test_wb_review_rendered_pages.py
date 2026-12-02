"""Generated seven-language tender review panel proof, no credentials or network."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LOCALES = ("ko", "en", "es", "fr", "ar", "vi", "id")


class GeneratedWorldBankReviewPanel(unittest.TestCase):
    def test_each_tender_board_loads_local_script_and_review_renderer(self):
        for lang in LOCALES:
            with self.subTest(lang=lang):
                p = ROOT / "dist" / lang / "mdb" / "index.html"
                self.assertTrue(p.is_file(), str(p) + " generated page missing")
                html = p.read_text(encoding="utf-8")
                self.assertIn("/assets/tender_deadline_review.js", html)
                self.assertIn("GovRadarTenderDeadlineReview.render(ul,j,L)", html)
                self.assertIn('data-feed="1"', html)

    def test_homepage_does_not_show_review_only_tender_actions(self):
        for lang in LOCALES:
            with self.subTest(lang=lang):
                p = ROOT / "dist" / lang / "index.html"
                self.assertTrue(p.is_file())
                html = p.read_text(encoding="utf-8")
                self.assertNotIn('<script src="/assets/tender_deadline_review.js"></script>', html)


if __name__ == "__main__":
    unittest.main()

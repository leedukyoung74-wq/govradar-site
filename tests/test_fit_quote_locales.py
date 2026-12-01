"""Guard the quote-based tender fit copy without changing unrelated services."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]

class FitQuoteLocales(unittest.TestCase):
    def test_all_country_ctas_and_pricing_copy(self):
        source = (ROOT / "pages3.py").read_text(encoding="utf8")
        tree = ast.parse(source)
        ci = next(ast.literal_eval(node.value) for node in tree.body
                  if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "CI" for t in node.targets))
        expected = {"ko": "상담 후 견적", "en": "by quote", "es": "previo presupuesto",
                    "fr": "sur devis", "ar": "حسب عرض السعر", "vi": "theo báo giá",
                    "id": "berdasarkan penawaran harga"}
        for locale, phrase in expected.items():
            with self.subTest(locale=locale):
                self.assertIn(phrase, ci[locale][11])
                self.assertNotRegex(ci[locale][11], r"100[,. ]000")
        self.assertNotIn("per-tender fit assessment (KRW 100,000)", source)
        self.assertIn("per-tender fit assessment (by quote)", source)

if __name__ == "__main__":
    unittest.main()

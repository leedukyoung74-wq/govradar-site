"""WMM brand typography source contract, offline. No font redistribution or network calls."""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CSS = ROOT / "web" / "site.css"

class BrandTypographyContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.css = CSS.read_text(encoding="utf-8")

    def test_nexon_three_declared_weights(self):
        for weight in (300, 400, 700):
            self.assertRegex(
                self.css,
                r'@font-face\{font-family:"WMM Nexon";font-weight:' + str(weight) + r'\b'
            )

    def test_body_uses_brand_stack(self):
        self.assertIn('--f:"WMM Nexon"', self.css)
        self.assertIn("font:400 15px/1.65 var(--f)", self.css)

    def test_brand_heading_weights_not_synthesized(self):
        self.assertNotIn("font-weight:800", self.css)
        self.assertIn("h1,h2,h3,h4,h5,h6,b,strong,th,.btn", self.css)

    def test_arabic_preferred_before_nexon_fallback(self):
        match = re.search(r'html\[lang=ar\] body[^\n]+font-family:([^}]+)', self.css)
        self.assertIsNotNone(match, "Arabic font stack missing")
        stack = match.group(1)
        self.assertLess(stack.index('"IBM Plex Sans Arabic"'), stack.index('"WMM Nexon"'))

    def test_retain_native_user_inputs(self):
        for name in ("button", "input", "select", "textarea"):
            self.assertIn(name, self.css)

if __name__ == "__main__":
    unittest.main()

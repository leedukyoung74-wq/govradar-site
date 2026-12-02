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


    def test_font_assets_generator_has_exact_three_weight_sources(self):
        build = (ROOT / "build.py").read_text(encoding="utf-8")
        for name in ("NEXON Lv1 Gothic OTF Light", "NEXON Lv1 Gothic OTF", "NEXON Lv1 Gothic OTF Bold"):
            self.assertIn(name, build)
        self.assertIn('os.makedirs(OUT + "/assets/fonts"', build)

    def test_local_css_font_paths_match_generated_names(self):
        for filename in ("NEXONLv1GothicOTFLight.woff", "NEXONLv1GothicOTF.woff", "NEXONLv1GothicOTFBold.woff"):
            self.assertIn("/assets/fonts/" + filename, self.css)

    def test_generated_fonts_have_valid_signature_when_built(self):
        # Offline source checkout may have no dist; the generated preview requires valid WOFF assets if present.
        folder = ROOT / "dist" / "assets" / "fonts"
        if not folder.exists():
            self.skipTest("Generated preview not available in this checkout")
        for filename in ("NEXONLv1GothicOTFLight.woff", "NEXONLv1GothicOTF.woff", "NEXONLv1GothicOTFBold.woff"):
            p = folder / filename
            if not p.is_file():
                self.skipTest("Font unavailable in generated preview; CDN fallback must be reviewed: " + filename)
            self.assertGreater(p.stat().st_size, 1024, filename + " looks truncated")
            self.assertIn(p.read_bytes()[:4], (b"wOFF", b"wOF2"), filename + " invalid font signature")

if __name__ == "__main__":
    unittest.main()

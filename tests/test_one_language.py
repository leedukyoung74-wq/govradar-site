"""Every page stays in the visitor's language after a full publish (live #562, #563). Offline."""
import contextlib, io, os, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, "tools"))
import one_language as O

PAGE = '<!doctype html><html lang="%s" dir="ltr"><head><meta charset="utf-8"><title>T</title></head><body>%s</body></html>'
FORWARD = '<!doctype html><html lang="es"><meta charset="utf-8"><meta name="robots" content="noindex"><meta http-equiv="refresh" content="0;url=/en/kenya/"><a href="/en/kenya/">English</a></html>'


class OneLanguage(unittest.TestCase):
    def site(self, pages):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        for rel, s in pages.items():
            p = os.path.join(d.name, rel); os.makedirs(os.path.dirname(p), exist_ok=True); O.write(p, s)
        return d.name

    def run_on(self, pages):
        d = self.site(pages)
        with contextlib.redirect_stdout(io.StringIO()): self.count = O.run(d)
        return d, lambda rel: O.read(os.path.join(d, rel))

    def test_every_public_page_loads_the_language_part_once_even_when_run_twice(self):
        d, get = self.run_on({"index.html": PAGE % ("ko", "x"), "en/index.html": PAGE % ("en", "x"), "en/open.html": "<html><head></head>no end tag"}); once = {r: get(r) for r in ("index.html", "en/index.html", "en/open.html")}
        for s in once.values(): self.assertEqual(s.count("/assets/wmm-lang.js?v="), 1)
        self.assertTrue(os.path.isfile(os.path.join(d, "assets", "wmm-lang.js")))
        with contextlib.redirect_stdout(io.StringIO()): O.run(d)
        self.assertEqual(once, {r: get(r) for r in once})

    def test_staff_payment_and_page_pieces_are_left_alone(self):
        same = {"owner/index.html": PAGE % ("ko", "x"), "pay/index.html": PAGE % ("ko", "x"), "404.html": PAGE % ("en", "x"), "signals/part.html": "<section>x</section>"}; _, get = self.run_on(same)
        for rel, s in same.items(): self.assertEqual(get(rel), s)

    def test_links_that_fell_back_to_english_go_to_the_same_page_in_the_visitors_language(self):
        body = '<a href="/signals/en/#act">1</a><a href="/alerts/en/#a-1">2</a><a href="/alerts/en/#a-2">3</a><a href="/hazards/?l=en">4</a><a href="/en/legal/privacy/">5</a><a href="/en/kenya/" hreflang="en">English</a>'
        _, get = self.run_on({"es/kenya/index.html": PAGE % ("es", body), "en/kenya/index.html": PAGE % ("en", body), "signals/es/index.html": PAGE % ("es", '<i id="act"></i>'), "alerts/es/index.html": PAGE % ("es", '<i id="a-1"></i>'), "hazards/index.html": PAGE % ("ko", "")})
        s = get("es/kenya/index.html")
        for good in ("/signals/es/#act", "/alerts/es/#a-1", "/alerts/en/#a-2", "/hazards/?l=es", "/en/legal/privacy/", '/en/kenya/" hreflang'): self.assertIn('href="' + good, s, good)      # a place or page that does not exist keeps its English link
        self.assertIn('href="/signals/en/#act"', get("en/kenya/index.html"))

    def test_a_page_that_only_forwarded_to_english_is_shown_at_its_own_address(self):
        en = PAGE % ("en", '<a href="/en/about/">A</a><a href="/en/none/">N</a><a href="/feeds/en/all.xml">F</a><span class="lcode">EN</span><select><option value="/en/kenya/" data-l="en" selected>English</option><option value="/es/kenya/" data-l="es" >E</option></select>')
        _, get = self.run_on({"es/kenya/index.html": FORWARD, "en/kenya/index.html": en, "es/about/index.html": PAGE % ("es", "")}); s = get("es/kenya/index.html")
        self.assertNotIn("http-equiv", s); self.assertIn('<html lang="es" dir="ltr">', s); self.assertEqual(s.count('content="noindex"'), 1); self.assertIn('href="/es/about/"', s); self.assertIn('href="/en/none/"', s); self.assertIn('href="/feeds/en/all.xml"', s)
        self.assertIn('data-l="es" selected>', s); self.assertNotIn('data-l="en" selected', s); self.assertIn('<span class="lcode">ES</span>', s)
        _, get = self.run_on({"ar/kenya/index.html": FORWARD, "en/kenya/index.html": en}); self.assertIn('<html lang="ar" dir="rtl">', get("ar/kenya/index.html"))

    def test_a_language_choice_and_a_place_only_the_english_page_has_keep_their_link(self):
        en = PAGE % ("en", '<a href="/en/kenya/" hreflang="en">English</a><a href="/en/about/#fees">F</a><a href="/en/about/#top">T</a><a href="/en/about/#made-by-script">S</a>')
        _, get = self.run_on({"es/kenya/index.html": FORWARD, "en/kenya/index.html": en, "en/about/index.html": PAGE % ("en", '<i id="fees"></i><i id="top"></i>'), "es/about/index.html": PAGE % ("es", '<i id="top"></i>')}); s = get("es/kenya/index.html")
        for want in ('"/en/kenya/" hreflang="en"', '"/en/about/#fees"', '"/es/about/#top"', '"/es/about/#made-by-script"'): self.assertIn("href=" + want, s)

    def test_a_language_choice_among_the_fallback_links_keeps_english(self):
        body = '<a href="/signals/en/" hreflang="en">English</a><a hreflang="en" href="/alerts/en/">English</a><link rel="alternate" hreflang="en" href="/signals/en/"><a href="/signals/en/">signals</a>'
        _, get = self.run_on({"es/kenya/index.html": PAGE % ("es", body), "signals/es/index.html": PAGE % ("es", ""), "alerts/es/index.html": PAGE % ("es", "")}); s = get("es/kenya/index.html")
        for want in ('<a href="/signals/en/" hreflang="en">', '<a hreflang="en" href="/alerts/en/">', '<link rel="alternate" hreflang="en" href="/signals/en/">', '<a href="/signals/es/">signals</a>'): self.assertIn(want, s)

    def test_an_edition_made_from_the_english_page_is_never_indexed(self):
        for robots in ('<meta name="robots" content="index,follow">', '<meta name="robots" content="index, follow, max-image-preview:large">', '<META NAME="robots" content="all">', ""):
            en = '<!doctype html><html lang="en" dir="ltr"><head>%s<title>T</title></head><body></body></html>' % robots; _, get = self.run_on({"es/kenya/index.html": FORWARD, "en/kenya/index.html": en}); s = get("es/kenya/index.html")
            self.assertEqual((s.lower().count('name="robots"'), s.count('<meta name="robots" content="noindex">')), (1, 1), robots); self.assertIn(robots or "<title>", get("en/kenya/index.html"))

    def test_forwarding_to_a_missing_page_stops_the_publish(self):
        with self.assertRaises(SystemExit): self.run_on({"es/kenya/index.html": FORWARD})

    def test_the_language_script_itself(self):
        """tests/wmm-lang.test.cjs, run here so the required check really runs it."""
        import re, subprocess
        r = subprocess.run(["node", "--test", "--test-force-exit", os.path.join(ROOT, "tests", "wmm-lang.test.cjs")], capture_output=True, text=True, timeout=120); said = r.stdout + r.stderr
        self.assertEqual(r.returncode, 0, said[-2000:]); self.assertRegex(said, r"pass 5\b"); self.assertRegex(said, r"fail 0\b")

    def test_publish_uses_it_after_the_pages_are_finished(self):
        s = open(os.path.join(ROOT, "tools", "publish_cf.sh"), encoding="utf-8").read(); at = [s.index(x) for x in ("tools/cf_beacon.py cf/public", "tools/one_language.py cf/public || exit 1", "tools/repair_sitemap.py")]; self.assertEqual(at, sorted(at))


if __name__ == "__main__": unittest.main()

"""Read-only contract checks for the main generated GOV RADAR live board.

Companion to test_hz_disasters_source_delay.py and test_livesum_source_delay_notice.py.
Tests don't require network or a live deployment.
"""
import pathlib
import shutil
import subprocess
import unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
SITE=ROOT/"web"/"site.js"

class LiveBoardDegradedProviderTests(unittest.TestCase):
    def test_main_liveboard_includes_failed_agency_warning(self):
        s=SITE.read_text(encoding="utf-8")
        self.assertIn('AGENCY_DELAY_LABEL',s)
        self.assertIn('disasters_degraded_sources',s)
        self.assertIn('role="status" data-agency-delay="true"',s)
        self.assertIn('delayedAgencies.join(", ")',s)
        self.assertIn('Object.prototype.hasOwnProperty.call(AGENCY_NAMES, s)',s)
        self.assertIn('AGENCY_DELAY_LABEL[L] || AGENCY_DELAY_LABEL.en',s)
    def test_all_supported_languages_have_delay_notice(self):
        s=SITE.read_text(encoding="utf-8")
        phrases={
            "ko":"일부 공식기관 자료 갱신 지연",
            "en":"Some official-source updates delayed",
            "es":"Actualización retrasada de algunas fuentes oficiales",
            "fr":"Mise à jour retardée de certaines sources officielles",
            "ar":"تأخر تحديث بعض المصادر الرسمية",
            "vi":"Một số nguồn chính thức cập nhật chậm",
            "id":"Pembaruan beberapa sumber resmi tertunda",
        }
        for lang,txt in phrases.items():
            with self.subTest(lang=lang):
                self.assertIn(lang+": \""+txt+"\"",s)
    def test_generated_seven_locale_html_loads_the_patched_site_js(self):
        dist=ROOT/"dist"
        out=dist/"assets"/"site.js"
        self.assertTrue(out.is_file(),"build.py must copy web/site.js into dist/assets/site.js")
        self.assertIn("disasters_degraded_sources",out.read_text(encoding="utf-8"))
        for lang in ("ko","en","es","fr","ar","vi","id"):
            for route in ("index.html","conflict/index.html"):
                with self.subTest(lang=lang,route=route):
                    file=dist/lang/route
                    self.assertTrue(file.is_file(),"missing generated "+str(file))
                    html=file.read_text(encoding="utf-8")
                    self.assertIn('class="liveboard"',html)
                    self.assertRegex(html,r'/assets/site\\.js\\?v=[a-f0-9]{8}')

    def test_javascript_parser_accepts_main_site_and_widget(self):
        node=shutil.which("node")
        if not node:self.skipTest("Node.js not installed in runner")
        for file in (SITE,ROOT/"cf"/"extra"/"assets"/"livesum.js"):
            with self.subTest(file=str(file)):
                result=subprocess.run([node,"--check",str(file)],capture_output=True,
                                      text=True,timeout=15)
                self.assertEqual(result.returncode,0,result.stderr[:500])

if __name__=="__main__":unittest.main()

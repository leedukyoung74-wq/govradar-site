"""Contract tests for seven-locale official agency delay label in livesum UI.

No network. Full browser/translation acceptance remains a separate release gate.
"""
import pathlib
import unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
JS=ROOT/"cf"/"extra"/"assets"/"livesum.js"

class SituationHealthNoticeTests(unittest.TestCase):
    def test_livesum_reports_per_agency_degraded_status_not_just_global_checked(self):
        s=JS.read_text(encoding="utf-8")
        self.assertIn("disasters_degraded_sources",s)
        self.assertIn("SRC_LABEL",s)
        self.assertIn("agencyNote",s)
        self.assertIn(" KST\" + agencyNote + \"</p>",s)
        self.assertIn("Object.prototype.hasOwnProperty.call(SRC_LABEL, s)",s)

    def test_seven_locale_delay_labels_available(self):
        s=JS.read_text(encoding="utf-8")
        values={
            'ko':"일부 공식기관 자료 갱신 지연",
            'en':"Some official-source updates delayed",
            'es':"Actualización retrasada de algunas fuentes oficiales",
            'fr':"Mise à jour retardée de certaines sources officielles",
            'ar':"تأخر تحديث بعض المصادر الرسمية",
            'vi':"Một số nguồn chính thức cập nhật chậm",
            'id':"Pembaruan beberapa sumber resmi tertunda"
        }
        for lang,value in values.items():
            with self.subTest(lang=lang):
                self.assertIn(lang+": \""+value+"\"",s)

if __name__=="__main__":
    unittest.main()

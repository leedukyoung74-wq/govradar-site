"""All seven localized tender counts are labeled as last collected snapshots, not verified live counts."""
import ast
from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parents[1]
EXPECTED={
 "ko":("최근 수집 입찰 후보","최근 수집 입찰 후보"),
 "en":("Tender candidates at last update","recently collected tender candidates"),
 "es":("Licitaciones del último registro","licitaciones del último registro"),
 "fr":("Avis recensés à la dernière collecte","avis recensés lors de la dernière collecte"),
 "ar":("مناقصات رُصدت في آخر تحديث","مناقصات رُصدت في آخر تحديث"),
 "vi":("Gói thầu ghi nhận ở lần cập nhật gần nhất","gói thầu ghi nhận ở lần cập nhật gần nhất"),
 "id":("Tender tercatat pada pembaruan terakhir","tender tercatat pada pembaruan terakhir")
}
class HomeTenderTruth(unittest.TestCase):
    def test_all_seven_daily_labels_and_disclosures(self):
        src=(ROOT/"pages3.py").read_text(encoding="utf8")
        tree=ast.parse(src)
        record=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign)
                    and any(isinstance(t,ast.Name) and t.id=="TD" for t in n.targets))
        self.assertEqual(set(record),set(EXPECTED))
        for locale,(label,_) in EXPECTED.items():
            with self.subTest(locale=locale):
                self.assertEqual(record[locale][4],label)
                self.assertEqual(len(record[locale]),19)
                self.assertGreater(len(record[locale][1]),40)
        self.assertIn("String(d.updated)",src)
        self.assertIn('id="td-open"',src)
        self.assertIn('data/feeds/today.json',src)
    def test_hero_kpi_labels_and_updated_timestamp_preserved(self):
        text=(ROOT/"src/i18n.py").read_text(encoding="utf8")
        self.assertEqual(text.count("k_tend="),7)
        for locale,(_,value) in EXPECTED.items():
            with self.subTest(locale=locale):
                self.assertEqual(text.count('k_tend="'+value+'"'),1)
        build=(ROOT/"build.py").read_text(encoding="utf8")
        pages=(ROOT/"pages3.py").read_text(encoding="utf8")
        self.assertIn('P3.DEADLINE_COUNT_LABELS.get(L,P3.DEADLINE_COUNT_LABELS["en"])[0]',build)
        self.assertIn('kp-u',build)
        self.assertIn('put("kp-u",s?j.updated:"–")',pages)
        self.assertIn("data/feeds/tenders.json",pages)
        self.assertIn("globalTenderSnapshot(j,now,cfg.limit)",pages)
    def test_no_javascript_still_shows_collection_timestamp(self):
        src=(ROOT/"pages3.py").read_text(encoding="utf8")
        self.assertIn('initial_update = (s[13]',src)
        self.assertIn('_html.escape(',src)
        self.assertIn('id="td-up">{initial_update}',src)
        self.assertIn('$(\"td-up\").textContent=',src)

    def test_no_unapproved_customer_action_or_new_api(self):
        src=(ROOT/"pages3.py").read_text(encoding="utf8")
        tree=ast.parse(src)
        record=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign)
                    and any(isinstance(t,ast.Name) and t.id=="TD" for t in n.targets))
        for locale,strings in record.items():
            self.assertTrue(all("API_KEY" not in x and "<script" not in x for x in strings))
if __name__=="__main__":unittest.main()

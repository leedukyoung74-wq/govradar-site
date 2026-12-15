import copy, json, pathlib, sys, unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from pinned_translation import approved_translation
class PinnedTranslationTests(unittest.TestCase):
    def test_five_translations_match_original_and_reject_changed_record(self):
        for lang in ('es','fr','ar','vi','id'):
            t=json.loads((ROOT/'src/i18n_data'/lang/'CN-MO.json').read_text())
            pin=t['_wmm_pin']; record={k:pin[k] for k in ('iso','updated','en')}
            self.assertEqual(approved_translation(record,t),t['translation'])
            self.assertEqual(set(t['translation']),set(record['en']))
            stale=copy.deepcopy(record);stale['updated']='2026-12-01'
            self.assertIsNone(approved_translation(stale,t))
            stale=copy.deepcopy(record);stale['en']['summary']='different'
            self.assertIsNone(approved_translation(stale,t))
            self.assertIsNone(approved_translation(dict(record,iso='CN-HK'),t))
    def test_legacy_cannot_overwrite_existing_locale(self):
        existing={'i18n':{'es':{'summary':'new source translation'},'fr':{}}}
        legacy={'summary':'old source translation','agenda':['old']}
        self.assertIsNone(approved_translation(existing,legacy,locale='es'))
        self.assertEqual(approved_translation(existing,legacy,locale='fr'),legacy)
        self.assertEqual(approved_translation(existing,legacy,locale='id'),legacy)
        self.assertEqual(existing['i18n']['es'],{'summary':'new source translation'})

    def test_legacy_and_invalid_pin(self):
        self.assertEqual(approved_translation({}, {'summary':'legacy'}),{'summary':'legacy'})
        self.assertIsNone(approved_translation({}, {'_wmm_pin':None}))
if __name__=='__main__':unittest.main()

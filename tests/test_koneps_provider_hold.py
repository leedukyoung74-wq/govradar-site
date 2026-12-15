import unittest
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'tools'))
from koneps_provider_hold import provider_hold, previous_hold, SOURCE


class HoldTests(unittest.TestCase):
    def test_provider_codes(self):
        for c in ('20','22','23','29','30','31'):
            self.assertEqual(provider_hold(code=c), 'provider_code_'+c)
    def test_http_codes(self):
        for c in (401,403,429):
            self.assertEqual(provider_hold(http=c), 'http_'+str(c))
    def test_other_errors_not_persistent(self):
        for c in ('00','01','05','10','missing'):
            self.assertEqual(provider_hold(code=c), '')
        self.assertEqual(provider_hold(http=503), '')
    def test_no_prior_source(self):
        self.assertEqual(previous_hold({'Other':{}}, True), '')
    def test_hold_survives_next_run(self):
        for c in ('20','22','23','29','30','31'):
            self.assertEqual(previous_hold({SOURCE:{'provider_hold':provider_hold(code=c)}}, True), 'provider_code_'+c)
    def test_does_not_guess_reset_from_date(self):
        self.assertEqual(previous_hold({SOURCE:{'provider_hold':'http_429','checked':'2000-01-01'}}, True),'http_429')
    def test_unreadable_status(self):
        self.assertEqual(previous_hold({}, False),'status_unreadable')
    def test_invalid_status(self):
        self.assertEqual(previous_hold([],True),'status_unreadable')
        self.assertEqual(previous_hold({SOURCE:[]},True),'status_invalid')
        self.assertEqual(previous_hold({SOURCE:None},True),'status_invalid')
    def test_unknown_hold_fail_closed(self):
        for x in (None,False,[], 'anything'):
            self.assertEqual(previous_hold({SOURCE:{'provider_hold':x}},True),'status_invalid')
    def test_explicit_clear(self):
        self.assertEqual(previous_hold({SOURCE:{'provider_hold':''}},True),'')
    def test_legacy_status(self):
        self.assertEqual(previous_hold({SOURCE:{'state':'PARTIAL'}},True),'')

if __name__=='__main__':unittest.main()

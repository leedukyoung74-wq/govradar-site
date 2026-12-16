"""Reject FTS terminal hold loss and reappearance at pre-publication gate."""
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import quality_gate as QG

def status(ids):
    return {"UK Find a Tender":{"terminal_hold_ids":ids}}

class UKTerminalPublicationGateTests(unittest.TestCase):
    def test_concurrent_lost_id_blocks_publication(self):
        self.assertTrue(QG.check_uk_terminal_history(status(["A"]),status(["A","B"]),[]))
    def test_new_holds_and_existing_holds_preserved(self):
        self.assertEqual(QG.check_uk_terminal_history(status(["A","B"]),status(["A"]),[]),[])
    def test_held_notice_reappears(self):
        self.assertTrue(QG.check_uk_terminal_history(status(["A"]),status(["A"]),[{"source":"UK Find a Tender","sid":"A"}]))
    def test_unrelated_source_not_blocked(self):
        self.assertEqual(QG.check_uk_terminal_history(status(["A"]),status(["A"]),[{"source":"World Bank","sid":"A"}]),[])
    def test_corrupt_or_missing_new_status_with_prior_holds_blocks(self):
        for new in (None,[],status("A")):
            self.assertTrue(QG.check_uk_terminal_history(new,status(["A"]),[]))
    def test_legacy_state_without_holds(self):
        self.assertEqual(QG.check_uk_terminal_history({},None,[]),[])
    def test_migrate_observed_ids(self):
        self.assertTrue(QG.check_uk_terminal_history(status([]),{"UK Find a Tender":{"observed_terminal_ids":["A"]}},[]))

if __name__=="__main__":
    unittest.main()

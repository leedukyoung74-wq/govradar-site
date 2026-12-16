"""Cross-run FTS terminal state: no silent reset or automatic reopening."""
import json
import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import feed_tenders as FT

class UKTerminalHistoryTests(unittest.TestCase):
    def test_round_trip_two_runs_and_no_new_terminal_events(self):
        first = FT.uk_terminal_history({}, ["A", "B", "A"])
        saved = json.loads(json.dumps({"terminal_hold_ids":first}))
        self.assertEqual(FT.uk_terminal_history(saved, []), ["A","B"])
        self.assertEqual(FT.uk_terminal_history(saved, ["C"]), ["A","B","C"])

    def test_migration_preserves_last_run_evidence(self):
        self.assertEqual(FT.uk_terminal_history({"observed_terminal_ids":["old"],
            "terminal_hold_ids":["older"]}, ["new"]), ["new","old","older"])

    def test_invalid_present_state_is_not_empty(self):
        for invalid in (None, {}, "A", ["A",None], [" "], [" A"]):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    FT.uk_terminal_history({"terminal_hold_ids":invalid}, [])
        with self.assertRaises(ValueError):
            FT.uk_terminal_history(None, [])

    def test_old_snapshot_has_no_history(self):
        self.assertEqual(FT.uk_terminal_history({"state":"PARTIAL"}, []), [])

    def test_prior_hold_still_excludes_carry_in_next_run(self):
        history = set(FT.uk_terminal_history({"terminal_hold_ids":["A"]}, []))
        prev = {"a":{"source":"UK Find a Tender","sid":"A"},
                "b":{"source":"World Bank","sid":"A"},
                "c":{"source":"UK Find a Tender","sid":"C"}}
        self.assertEqual(set(FT.exclude_uk_terminal_carry(prev, history)), {"b","c"})

if __name__ == "__main__":
    unittest.main()

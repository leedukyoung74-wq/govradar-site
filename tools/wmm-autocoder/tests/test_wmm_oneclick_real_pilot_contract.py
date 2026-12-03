"""Contract tests only: never run Windows .cmd, Ollama or pilot in CI."""
from pathlib import Path
import unittest

CMD = Path(__file__).resolve().parents[1] / "ONE_CLICK_REAL_PILOT_AND_EVIDENCE.cmd"


class OneClickPilotContract(unittest.TestCase):
    def test_package_is_checked_before_model_pull_and_pilot(self):
        s = CMD.read_text(encoding="utf-8").casefold()
        self.assertLess(s.index("verify_package_integrity.py"),
                        s.index("-installfreemodels"))
        self.assertIn("if errorlevel 1", s)
        self.assertIn("integrity_hold", s)

    def test_pilot_then_local_receipt_with_hold_gates(self):
        s = CMD.read_text(encoding="utf-8").casefold()
        self.assertLess(s.index("-pilotonce"),
                        s.index("export_first_pilot_evidence.cmd"))
        self.assertIn("live_pilot_hold", s)
        self.assertIn("receipt_hold", s)
        self.assertIn("wmm_first_pilot_receipt.json", s)

    def test_no_unattended_deploy_or_autostart(self):
        s = CMD.read_text(encoding="utf-8").casefold()
        for forbidden in ("schtasks /create", "git push", "git merge",
                          "npm publish", "-allowunittest"):
            self.assertNotIn(forbidden, s)

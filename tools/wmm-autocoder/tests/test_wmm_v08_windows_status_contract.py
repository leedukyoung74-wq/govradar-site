"""Portable source-contract checks for the Windows-only status helper.

This is NOT an actual PowerShell execution test: Windows has yet to run it.
"""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class WindowsStatusContract(unittest.TestCase):
    def test_powershell_checks_remote_intake_not_just_pid(self):
        content = (ROOT / 'scripts' / 'STATUS_WMM_AUTOCODER.ps1').read_text(encoding='utf-8')
        self.assertIn("$Record.github_source -and $Record.remote_poll_status -ne 'OK'", content)
        self.assertIn('remote_next_poll_seconds', content)
        self.assertIn('exit 2', content)

    def test_python_health_checks_remote_intake(self):
        content = (ROOT / 'tools' / 'wmm_local_autocoder.py').read_text(encoding='utf-8')
        self.assertIn('worker_and_github_ingest_healthy', content)
        self.assertIn('data.get("remote_poll_status") == "OK"', content)


if __name__ == '__main__':
    unittest.main()

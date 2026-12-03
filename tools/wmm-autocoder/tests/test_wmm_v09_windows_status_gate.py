"""Portable source-contract for Windows status: not an actual PowerShell run."""
from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parents[1]

class WindowsStateV09(unittest.TestCase):
    def test_status_uses_python_os_lease_verification(self):
        src=(ROOT/'scripts'/'STATUS_WMM_AUTOCODER.ps1').read_text(encoding='utf-8')
        for fragment in ('wmm_local_autocoder.py', 'worker_lock_held',
                         'worker_and_github_ingest_healthy',
                         'PYTHON_WORKER_LOCK_CHECK_FAILED',
                         'if ($LASTEXITCODE -ne 0)', 'exit 2'):
            with self.subTest(fragment=fragment):
                self.assertIn(fragment,src)

    def test_windows_status_never_green_if_python_unavailable(self):
        src=(ROOT/'scripts'/'STATUS_WMM_AUTOCODER.ps1').read_text(encoding='utf-8')
        self.assertIn("throw 'PYTHON_NOT_INSTALLED'",src)
        self.assertIn("$Verdict = 'PYTHON_WORKER_LOCK_CHECK_FAILED'",src)

if __name__ == '__main__':
    unittest.main()

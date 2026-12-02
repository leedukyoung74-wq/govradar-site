"""Live page must not retain old static disasters after an authoritative empty list.
This checks generated JS source and optionally executes the exact guard in Node.
No network, browser, or production publish.
"""
from pathlib import Path
import re
import shutil
import subprocess
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "tools" / "live_page.py"
GUARD = r'if\(Array\.isArray\(H\.disasters\)\)\{D\.dis=dis;D\.epi=epi;D\.ast=ast\}'


class LiveEmptySnapshotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = SOURCE.read_text(encoding="utf-8")
        cls.match = re.search(GUARD, cls.text)

    def test_static_empty_array_is_not_mistaken_for_no_payload(self):
        self.assertIsNotNone(self.match)
        self.assertNotIn("if(dis.length||epi.length){D.dis=dis;D.epi=epi;D.ast=ast}", self.text)

    def test_missing_payload_does_not_erase_static_backup(self):
        self.assertIsNotNone(self.match)
        if not shutil.which("node"):
            self.skipTest("Node unavailable: source-level check passed")
        cases = (
            ("{disasters:[]}", [0, 0, 0]),
            ("{}", [1, 1, 1]),
            ("{disasters:null}", [1, 1, 1]),
        )
        for expression, expected in cases:
            script = (
                "var H=" + expression + ";"
                "var D={dis:[1],epi:[1],ast:[1]};"
                "var dis=[],epi=[],ast=[];"
                + self.match.group() + ";"
                "console.log(JSON.stringify([D.dis.length,D.epi.length,D.ast.length]));"
            )
            result = subprocess.run(
                ["node", "-e", script], check=True,
                capture_output=True, text=True, timeout=10
            )
            self.assertEqual(result.stdout.strip(), str(expected).replace(" ", ""))

    def test_failed_source_zero_live_events_are_not_declared_all_clear(self):
        self.assertIn('sourceErrors?F0[9]+" · "+F0[7]:F0[5]', self.text)
        self.assertIn('var P0X={"ko"', self.text)
        self.assertIn('"ar":[', self.text)
        self.assertIn('"vi":[', self.text)
        self.assertIn('"id":[', self.text)


if __name__ == "__main__":
    unittest.main()

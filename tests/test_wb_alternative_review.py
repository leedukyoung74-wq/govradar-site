"""Run the existing WB alternative comparison prototype in repository CI."""
import json
from pathlib import Path
import shutil
import subprocess
import unittest
ROOT=Path(__file__).resolve().parents[1]

class WbAlternativeReviewTest(unittest.TestCase):
    def test_native_js_review_contract(self):
        node=shutil.which("node")
        self.assertIsNotNone(node,"Existing collector CI must install Node")
        result=subprocess.run([node,"--input-type=module","-e",
            "import {selfTest} from './tools/wb_alt_review.mjs'; console.log(JSON.stringify(selfTest()))"],
            cwd=ROOT,capture_output=True,text=True,timeout=15,check=True)
        self.assertEqual(json.loads(result.stdout),{"passed":18,"failed":0})

if __name__=="__main__":unittest.main()

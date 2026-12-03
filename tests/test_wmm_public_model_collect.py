import datetime as dt
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from wmm_public_model_collect import collect, NoRedirect
NOW=dt.datetime(2026,12,3,tzinfo=dt.timezone.utc)
TASK="text-generation"
def item():
    return {"id":"fixture/model","private":False,"gated":False,"pipeline_tag":TASK}
class CollectorTests(unittest.TestCase):
    def test_discovery(self):
        r=collect(TASK,NOW,fetch=lambda url:[item()])
        self.assertEqual(r["ledger"]["discovered_count"],1)
        self.assertEqual(r["ledger"]["verified_count"],0)
        self.assertFalse(r["execution_requested"])
    def test_fixed_endpoint(self):
        urls=[]
        collect(TASK,NOW,fetch=lambda url:urls.append(url) or [item()])
        self.assertTrue(urls[0].startswith("https://huggingface.co/api/models?"))
        self.assertIn("limit=50",urls[0])
    def test_invalid_task_limit(self):
        for task,limit in (("https://evil.test",50),(TASK,True),(TASK,101),(TASK,0)):
            with self.assertRaises(ValueError):
                collect(task,NOW,limit=limit,fetch=lambda _:self.fail("unexpected fetch"))
    def test_empty_or_malformed(self):
        for data in ([],{},None,[item(),item()]):
            with self.assertRaises(ValueError):
                collect(TASK,NOW,limit=1,fetch=lambda _:data)
    def test_skip_private_gated_wrong_task(self):
        for key,val in (("private",True),("gated","auto"),("disabled",True),("pipeline_tag","other"),("id","../bad")):
            row=item();row[key]=val
            r=collect(TASK,NOW,fetch=lambda _:[row])
            self.assertEqual(r["status"],"HOLD_NO_ELIGIBLE_METADATA")
    def test_duplicate(self):
        r=collect(TASK,NOW,fetch=lambda _:[item(),item()])
        self.assertEqual(r["ledger"]["discovered_count"],1)
    def test_network_failure(self):
        def fail(_): raise OSError("offline")
        with self.assertRaises(OSError): collect(TASK,NOW,fetch=fail)
    def test_redirect_blocked(self):
        self.assertIsNone(NoRedirect().redirect_request(None,None,302,"",{},"https://elsewhere.test"))

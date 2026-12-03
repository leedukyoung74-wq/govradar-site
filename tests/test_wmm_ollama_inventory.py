import datetime as dt
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from wmm_ollama_inventory import inventory, NoRedirect, URL
NOW=dt.datetime(2026,12,3,tzinfo=dt.timezone.utc)
def item():
    return {"name":"fixture:3b","digest":"a"*64,"size":123}
class InventoryTests(unittest.TestCase):
    def test_listed_not_verified(self):
        r=inventory(NOW,fetch=lambda:{"models":[item()]})
        self.assertEqual(r["listed_count"],1)
        self.assertEqual(r["execution_verified_count"],0)
        self.assertFalse(r["models"][0]["available"])
    def test_empty(self):
        self.assertEqual(inventory(NOW,fetch=lambda:{"models":[]})["status"],"HOLD_NO_LOCAL_MODELS")
    def test_malformed(self):
        for x in (None,{},{"models":{}},{"models":[None]}):
            with self.assertRaises(ValueError): inventory(NOW,fetch=lambda:x)
    def test_fields(self):
        for k,v in (("name",""),("digest","fake"),("size",True),("size",0)):
            x=item();x[k]=v
            with self.assertRaises(ValueError): inventory(NOW,fetch=lambda:{"models":[x]})
    def test_duplicate(self):
        self.assertEqual(inventory(NOW,fetch=lambda:{"models":[item(),item()]})["listed_count"],1)
    def test_conflict(self):
        a=item();b=item();b["digest"]="b"*64
        with self.assertRaises(ValueError): inventory(NOW,fetch=lambda:{"models":[a,b]})
    def test_network_failure(self):
        def fail(): raise OSError("offline")
        with self.assertRaises(OSError): inventory(NOW,fetch=fail)
    def test_fixed_local_endpoint(self):
        self.assertEqual(URL,"http://127.0.0.1:11434/api/tags")
        self.assertIsNone(NoRedirect().redirect_request(None,None,302,"",{},"http://elsewhere.test"))

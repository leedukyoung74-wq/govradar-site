import datetime as dt
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from wmm_ollama_inventory import inventory, NoRedirect, URL, require_metadata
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

    def test_metadata_screen(self):
        tag="qwen2.5-coder:1.5b"
        def reader(_): return {"models":[{"id":tag,"model_digest":"a"*64,"remote_indicated":False}]}
        def show(_): return {"details":{"family":"qwen2","format":"gguf"},"license":"Apache License Version 2.0, January 2004 TERMS AND CONDITIONS FOR USE "+("fixture "*200)}
        out=require_metadata(tag,reader=reader,show=show)
        self.assertEqual(out["status"],"METADATA_SCREENED_ONLY")
        self.assertFalse(out["provenance_verified"])
        self.assertFalse(out["offline_verified"])
        self.assertFalse(out["commercial_approved"])
        for change in ({"remote_host":"https://example.invalid"},{"details":{"family":"other","format":"gguf"}},{"license":"Qwen Research License"},{"license":None}):
            with self.subTest(change=change),self.assertRaises(ValueError):
                require_metadata(tag,reader=reader,show=lambda _:{**show(None),**change})
        def changed(_): return {"models":[{"id":tag,"model_digest":"b"*64,"remote_indicated":False}]}
        rows=iter([reader(None),changed(None)])
        with self.assertRaises(ValueError): require_metadata(tag,reader=lambda _:next(rows),show=show)
    def test_remote_inventory(self):
        x=item();x["remote_model"]="remote"
        r=inventory(NOW,fetch=lambda:{"models":[x]})
        self.assertTrue(r["models"][0]["remote_indicated"])
        tag="granite3.3:2b"
        with self.assertRaises(ValueError):
            require_metadata(tag,reader=lambda _:{"models":[{"id":tag,"model_digest":"a"*64,"remote_indicated":True}]},show=lambda _:self.fail("remote show"))

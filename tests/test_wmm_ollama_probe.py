import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from wmm_ollama_probe import probe, generate_local, URL
from wmm_local_repair_trial import MODEL
def listed(_):
    return {"models":[{"id":MODEL,"model_digest":"a"*64}]}
def reply(_):
    return {"model":MODEL,"done":True,"response":"WMM_LOCAL_READY"}
class ProbeTests(unittest.TestCase):
    def test_smoke_not_benchmark(self):
        r=probe(MODEL,inventory_reader=listed,generator=reply)
        self.assertEqual(r["status"],"LOCAL_SMOKE_PASS")
        self.assertFalse(r["benchmark_verified"])
        self.assertFalse(r["work_order_executed"])
    def test_unlisted_never_called(self):
        r=probe(MODEL,inventory_reader=lambda _:{"models":[]},generator=lambda _:self.fail("unexpected call"))
        self.assertEqual(r["status"],"HOLD_MODEL_NOT_LISTED")
        self.assertFalse(r["actual_call"])
    def test_unapproved(self):
        for model in ("cloud:latest","unknown","https://example.org","qwen2.5:3b","qwen2.5-coder:3b",None):
            with self.assertRaises(ValueError):
                probe(model,inventory_reader=lambda _:self.fail("unexpected inventory"))
    def test_generation_allowlist(self):
        with self.assertRaises(ValueError): generate_local("cloud:latest")
        self.assertEqual(URL,"http://127.0.0.1:11434/api/generate")
    def test_incorrect_answer(self):
        r=probe(MODEL,inventory_reader=listed,generator=lambda _:{**reply(None),"response":"not ready"})
        self.assertEqual(r["status"],"HOLD_LOCAL_SMOKE_MISMATCH")
    def test_invalid_response(self):
        for changes in ({"done":False},{"done":1},{"model":"other"},{"response":None},{"error":"failure"}):
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                probe(MODEL,inventory_reader=listed,generator=lambda _:{**reply(None),**changes})
    def test_digest_change(self):
        calls=iter([{"models":[{"id":MODEL,"model_digest":"a"*64}]},
                    {"models":[{"id":MODEL,"model_digest":"b"*64}]}])
        r=probe(MODEL,inventory_reader=lambda _:next(calls),generator=reply)
        self.assertEqual(r["status"],"HOLD_LOCAL_SMOKE_MISMATCH")
    def test_connection_failure(self):
        def fail(_): raise OSError("offline")
        with self.assertRaises(OSError): probe(MODEL,inventory_reader=listed,generator=fail)

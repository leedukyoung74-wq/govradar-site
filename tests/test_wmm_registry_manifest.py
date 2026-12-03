import hashlib
import json
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from wmm_registry_manifest import compare, parse_manifest, MEDIA, TAGS

MODEL="qwen2.5-coder:1.5b"
def fixture():
    return {"schemaVersion":2,"mediaType":MEDIA,
            "config":{"mediaType":"application/vnd.docker.container.image.v1+json","digest":"sha256:"+"a"*64,"size":100},
            "layers":[{"mediaType":"application/vnd.ollama.image.model","digest":"sha256:"+"b"*64,"size":200}]}
RAW=json.dumps(fixture()).encode()
DIGEST=hashlib.sha256(RAW).hexdigest()
def reader(digest=DIGEST,remote=False):
    return lambda _:{"models":[{"id":MODEL,"model_digest":digest,"remote_indicated":remote}]}
def fetch(_): return RAW,"sha256:"+DIGEST
class RegistryTests(unittest.TestCase):
    def test_match_not_approval(self):
        r=compare(MODEL,reader=reader(),fetch=fetch)
        self.assertEqual(r["status"],"REGISTRY_MANIFEST_MATCH_ONLY")
        for k in ("publisher_signature_verified","model_blobs_verified","commercial_approved","execution_requested"):
            self.assertFalse(r[k])
    def test_mismatch(self):
        self.assertEqual(compare(MODEL,reader=reader("c"*64),fetch=fetch)["status"],"HOLD_REGISTRY_MANIFEST_MISMATCH")
    def test_header_mismatch(self):
        with self.assertRaises(ValueError): parse_manifest(RAW,"sha256:"+"c"*64)
    def test_remote(self):
        with self.assertRaises(ValueError): compare(MODEL,reader=reader(remote=True),fetch=lambda _:self.fail("network call"))
    def test_changed(self):
        calls=iter([reader()(None),reader("c"*64)(None)])
        self.assertEqual(compare(MODEL,reader=lambda _:next(calls),fetch=fetch)["status"],"HOLD_LOCAL_MODEL_CHANGED")
    def test_malformed(self):
        for raw in (b"",b"x"*262145,b'{"schemaVersion":2,"schemaVersion":2}',b"[]"):
            with self.subTest(raw=raw[:40]),self.assertRaises(ValueError): parse_manifest(raw)
        for patch in ({"schemaVersion":True},{"mediaType":"other"},{"layers":[]},{"manifests":[]},
                      {"config":{"mediaType":"x","digest":"bad","size":1}}):
            with self.subTest(patch=patch),self.assertRaises(ValueError): parse_manifest(json.dumps({**fixture(),**patch}).encode())
    def test_unapproved(self):
        with self.assertRaises(ValueError): compare("qwen2.5-coder:3b",reader=lambda _:self.fail("inventory"))

"""Offline binding tests for official sample evidence, no network or data writes."""
import datetime as dt
import hashlib
import json
import pathlib
import tempfile
import unittest
import sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
import publish_site_check as P

class SampleEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p=pathlib.Path(self.tmp.name)
        self.now=dt.datetime(2026,12,17,1,56,tzinfo=dt.timezone.utc)
        self.feed=b'{"updated":"2026-12-17T01:46Z","items":[]}'
        self.rows=b'[{"verdict":"PASS"},{"verdict":"UNKNOWN"}]'
        (self.p/"tenders.json").write_bytes(self.feed)
        (self.p/"verify_samples.json").write_bytes(self.rows)
        self.meta={"schema":"wmm.sample_check.v1","checked":"2026-12-17T01:55Z","run_id":"123",
                   "feed_updated":"2026-12-17T01:46Z",
                   "feed_sha256":hashlib.sha256(self.feed).hexdigest(),
                   "samples_sha256":hashlib.sha256(self.rows).hexdigest(),
                   "checked_count":2,"pass":1,"fail":0,"unknown":1,"result":"PASS"}
        self.write_meta()
    def write_meta(self):
        (self.p/"verify_samples_meta.json").write_text(json.dumps(self.meta))
    def validate(self,run="123"):
        return P.sample_bundle(self.p,run,self.now)
    def test_current_bundle(self):
        self.assertEqual(self.validate()[0]["result"],"PASS")
    def test_wrong_run_and_old_timestamp(self):
        with self.assertRaises(ValueError):self.validate("124")
        self.meta["checked"]="2026-12-16T01:55Z";self.write_meta()
        with self.assertRaises(ValueError):self.validate()
    def test_feed_digest_mismatch(self):
        (self.p/"tenders.json").write_bytes(self.feed+b" ")
        with self.assertRaises(ValueError):self.validate()
    def test_sample_digest_mismatch(self):
        (self.p/"verify_samples.json").write_bytes(self.rows+b" ")
        with self.assertRaises(ValueError):self.validate()
    def test_false_pass_or_counts_rejected(self):
        self.meta["pass"]=2;self.write_meta()
        with self.assertRaises(ValueError):self.validate()
    def test_fail_is_preserved(self):
        rows=b'[{"verdict":"FAIL"}]'
        (self.p/"verify_samples.json").write_bytes(rows)
        self.meta.update(samples_sha256=hashlib.sha256(rows).hexdigest(),checked_count=1,
                         **{"pass":0,"fail":1,"unknown":0,"result":"FAIL"})
        self.write_meta()
        self.assertEqual(self.validate()[0]["result"],"FAIL")
if __name__=="__main__": unittest.main()

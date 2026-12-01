import datetime as dt
import json
import pathlib
import sys
import tempfile
import unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
import country_leader_review as lr
import country_release_proof as rp

DAY=dt.date(2026,12,2)
REG={"AA":{"a.example":"institution-a","b.example":"institution-b","a2.example":"institution-a"}}
def evidence(host,name="New Holder",institution="institution-a",**kw):
    return {"iso":"AA","role":"head_of_government","name":name,"institution":institution,
            "url":"https://"+host+"/official","checked":"2026-12-01",
            "review_status":"SOURCE_CONTENT_VERIFIED","current_holder":True,**kw}
def classify(rows,auto=()):
    return lr.classify("AA","head_of_government","Old Holder",rows,REG,DAY,auto)

class LeaderTests(unittest.TestCase):
    def test_two_institutions_confirm_change_but_never_write(self):
        r=classify([evidence("a.example"),evidence("b.example",institution="institution-b")])
        self.assertEqual(r["status"],"CONFIRMED_CHANGE");self.assertFalse(r["automatic_write"])
    def test_no_change_requires_corroboration(self):
        self.assertEqual(classify([evidence("a.example","Old Holder"),evidence("b.example","Old Holder","institution-b")])["status"],"NO_CHANGE")
        self.assertEqual(classify([evidence("a.example","Old Holder")])["status"],"UNKNOWN")
    def test_auto_disagreement_and_duplicate_institution(self):
        self.assertEqual(classify([],["New Holder"])["status"],"SUSPECT")
        self.assertEqual(classify([evidence("a.example"),evidence("a2.example")])["status"],"SUSPECT")
    def test_untrusted_or_wrong_role_never_confirms(self):
        a=evidence("evil.example")
        b=evidence("b.example",institution="institution-b");b["role"]="head_of_state"
        self.assertEqual(classify([a,b])["status"],"UNKNOWN")
        self.assertEqual(lr.classify("AA-R01","regional_head","Old Holder",[],REG,DAY,["New Holder"])["status"],"UNKNOWN")
    def test_conflict_and_stale_source(self):
        self.assertEqual(classify([evidence("a.example"),evidence("b.example","Other","institution-b")])["status"],"SUSPECT")
        a=evidence("a.example");a["checked"]="2026-10-01"
        self.assertEqual(classify([a])["status"],"UNKNOWN")

def setup(root):
    codes=[chr(65+a)+chr(65+b) for a in range(8) for b in range(26)][:193]
    data=root/"data";data.mkdir()
    (data/"countries.json").write_text(json.dumps([{"iso":c,"slug":c.lower()} for c in codes]))
    (data/"regions.json").write_text(json.dumps([{"code":"AA-R%02d"%i,"slug":"aa/r%02d"%i} for i in range(23)]))
    for path in rp.files_for("AA","aa"):
        p=root/path;p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(json.dumps({"iso":"AA","updated":"2026-12-01"}) if path.endswith(".json") else "<html>fixture</html>")

class ReleaseTests(unittest.TestCase):
    def test_same_snapshot_not_live_proof(self):
        with tempfile.TemporaryDirectory() as t:
            root=pathlib.Path(t);setup(root)
            m=rp.manifest(root,["AA"],"a"*40)
            r=rp.compare(m,root)
            self.assertTrue(r["passed"]);self.assertFalse(r["live_http_verified"])
            self.assertEqual(r["countries"]["AA"]["matched_files"],8)
    def test_same_date_different_content_and_missing_language_fail(self):
        with tempfile.TemporaryDirectory() as t:
            root=pathlib.Path(t);setup(root)
            m=rp.manifest(root,["AA"],"a"*40)
            (root/"ar/aa/index.html").unlink()
            (root/"data/c/AA.json").write_text('{"iso":"AA","updated":"2026-12-01","changed":true}')
            r=rp.compare(m,root);self.assertFalse(r["passed"])
            self.assertEqual(r["countries"]["AA"]["matched_files"],6)
    def test_manifest_refuses_missing_language_and_bad_ids(self):
        with tempfile.TemporaryDirectory() as t:
            root=pathlib.Path(t);setup(root)
            (root/"vi/aa/index.html").unlink()
            with self.assertRaises(ValueError):rp.manifest(root,["AA"],"a"*40)
            with self.assertRaises(ValueError):rp.files_for("AA","../outside")
if __name__=="__main__":unittest.main()

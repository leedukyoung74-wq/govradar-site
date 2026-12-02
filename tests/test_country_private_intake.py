import base64, datetime as dt, json, pathlib, sys, tempfile, unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
import country_private_intake as intake
from test_gpt_daily_split import sample,doc

DAY=dt.date(2026,11,22)

class PrivateIntakeTests(unittest.TestCase):
    def test_audit_hold_no_key_or_bundle(self):
        with tempfile.TemporaryDirectory() as t:
            r,p=intake.assess(doc(sample()),pathlib.Path(t),DAY)
            self.assertEqual(r["status"],"HOLD_REVIEW")
            self.assertFalse(r["encrypted_bundle_created"])
            self.assertFalse(r["live_verified"])
            self.assertEqual(list(p["d1"]),["KE"])
            self.assertEqual(list(pathlib.Path(t).iterdir()),[])

    def test_exact_hash_and_review_fields_required(self):
        with tempfile.TemporaryDirectory() as t:
            r,p=intake.assess(doc(sample()),pathlib.Path(t),DAY)
            review={"input_sha256":"wrong","reviewer":"fixture","reviewed_date":DAY.isoformat(),"countries":{"KE":{}}}
            with self.assertRaises(ValueError):intake.select_review(r,p,review,DAY)
            review["input_sha256"]=r["input_sha256"]
            with self.assertRaises(ValueError):intake.select_review(r,p,review,DAY)
            review["countries"]["KE"]={k:"PASS" for k in ("source_content","translation_content","leader","release_authorization")}
            approved=intake.select_review(r,p,review,DAY)
            self.assertEqual(list(approved["d1"]),["KE"])
            self.assertEqual(len(approved["tr"]),5)

    def test_synthetic_aes_roundtrip_existing_format(self):
        try:
            from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        except ImportError:
            self.skipTest("existing optional cryptography dependency unavailable")
        key=AESGCM.generate_key(bit_length=256)
        p={"date":DAY.isoformat(),"d1":{"KE":{"asof":DAY.isoformat()}},"tr":{}}
        e=intake.encrypt_bundle(p,key)
        self.assertEqual(set(e),{"iv","c","n"})
        out=AESGCM(key).decrypt(base64.b64decode(e["iv"]),base64.b64decode(e["c"]),None)
        self.assertEqual(json.loads(out),p)

    def test_public_worktree_rejected(self):
        with self.assertRaises(ValueError):intake.private_root(intake.ROOT/"data_branch")

    def test_private_named_directory_inside_checkout_is_rejected(self):
        # A repository-local private/ directory must never hold raw data/keys:
        # ignored files can still be force-added with git add -f.
        with self.assertRaises(ValueError):intake.private_root(intake.ROOT/"private")
        with self.assertRaises(ValueError):intake.private_root(intake.ROOT/"private"/"nested")

if __name__=="__main__":unittest.main()

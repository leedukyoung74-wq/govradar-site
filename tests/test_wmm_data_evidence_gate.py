import datetime as dt
import unittest
from tools.wmm_data_evidence_gate import gate
D="a"*64
NOW=dt.datetime(2026,12,2,7,tzinfo=dt.timezone.utc)
def ev(**kw):
    return dict({"claim_sha256":D,"document_sha256":"b"*64,"url":"https://example.org/data","checked_at":NOW.isoformat(),"source_identity_verified":True,"lineage_verified":True,"scope_and_period_match":True,"authorized_reuse":True,"trusted_review":True,"origin_id":"original","verdict":"MATCH","authoritative_primary":True},**kw)
class EvidenceTests(unittest.TestCase):
    def test_republished_source_not_independent(self):
        self.assertEqual(gate(D,[ev(),ev(url="https://mirror.example/data")],NOW,72)["state"],"HOLD_INDEPENDENT")
    def test_independent(self):
        r=gate(D,[ev(),ev(origin_id="other",authoritative_primary=False)],NOW,72)
        self.assertEqual(r["state"],"EVIDENCE_CANDIDATE_PASS")
        self.assertFalse(r["publish_allowed"])
    def test_conflict(self):
        self.assertEqual(gate(D,[ev(),ev(origin_id="other",verdict="CONFLICT")],NOW,72)["state"],"HOLD_CONFLICT")
    def test_wrong_period_or_hash(self):
        self.assertEqual(gate(D,[ev(scope_and_period_match=False),ev(claim_sha256="c"*64)],NOW,72)["state"],"HOLD_PRIMARY")
    def test_stale(self):
        self.assertEqual(gate(D,[ev(checked_at="2026-11-01T00:00:00Z")],NOW,72)["state"],"HOLD_PRIMARY")
    def test_single_authority_explicit_policy(self):
        self.assertEqual(gate(D,[ev()],NOW,72,False)["state"],"EVIDENCE_CANDIDATE_PASS")

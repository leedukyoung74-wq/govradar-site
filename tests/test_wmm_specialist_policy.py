import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
import wmm_specialist_policy as p
D="a"*64
E="b"*64
def record(id,**kw):
    return dict({"id":id,"digest":D,"approved_stages":["facts"],"available":True,
                 "license_verified":True,"security_verified":True,"quality_verified":True,
                 "cost_verified_zero_incremental":True,"runtime":"local",
                 "cloud_disabled_verified":True},**kw)
def report(stage,**kw):
    return dict({"artifact_sha256":D,"evidence_sha256":E,"independent_review":True,
                 "critical_error":False,"checks":{k:"PASS" for k in p.STAGES[stage]["checks"]}},**kw)
class SpecialistTests(unittest.TestCase):
    def test_eight_stages(self):
        self.assertEqual(len(p.STAGES),8)
    def test_preference_fallback_return(self):
        a=record("gemma4",available=False);b=record("qwen3.5",digest=E)
        self.assertEqual(p.choose("facts","gemma4",[a,b])["model"],"qwen3.5")
        a["available"]=True
        self.assertEqual(p.choose("facts","gemma4",[a,b])["state"],"PREFERRED")
        self.assertEqual(p.choose("facts","gemma4",[a,b],tried=[D])["model"],"qwen3.5")
    def test_preference_never_bypasses_gates(self):
        for key,value in [("license_verified",False),("quality_verified",False),("security_verified",False),("cost_verified_zero_incremental",False),("cloud_disabled_verified",False),("runtime","cloud")]:
            self.assertEqual(p.choose("facts","gemma4",[record("gemma4",**{key:value})])["state"],"WAIT_AVAILABLE_REVIEWER")
    def test_no_score_can_hide_missing_fact(self):
        r={"facts":report("facts",checks={}),"security":report("security")}
        self.assertEqual(p.release_gate(D,r,["facts","security"])["holds"]["facts"],"HOLD_REQUIRED_CHECK")
    def test_mandatory_security(self):
        with self.assertRaises(ValueError):p.release_gate(D,{},["facts"])
    def test_exact_output_and_review(self):
        r={"security":report("security",artifact_sha256=E)}
        self.assertEqual(p.release_gate(D,r,["security"])["state"],"HOLD")
    def test_pass_is_not_deployment_or_paid_call(self):
        r={s:report(s) for s in p.STAGES}
        out=p.release_gate(D,r,list(p.STAGES))
        self.assertEqual(out["state"],"SPECIALIST_CANDIDATE_PASS")
        self.assertFalse(out["publish_allowed"])
        self.assertFalse(out["paid_call_allowed"])
if __name__=="__main__":unittest.main()

import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
import wmm_quality_router as r
D="a"*64
E="b"*64
F="c"*64
def model(**kw):
    return dict({"name":"fixture","digest":D,"runtime":"ollama_local","installed":True,
        "cloud_disabled_verified":True,"license_reviewed":True,"enabled":True,"peak_ram_mib":4096},**kw)
def bench(**kw):
    return dict({"digest":D,"task":"translation","language":"ar","reviewed":True,
        "benchmark_sha256":E,"sample_count":30,"critical_errors":0,"score":96,"p95_ms":100},**kw)
def report(task="translation",**kw):
    return dict({"artifact_sha256":F,"evidence_sha256":E,"critical_error":False,
        "checks":{k:"PASS" for k in r.TASKS[task]},"score":98,"independent_qa":True},**kw)
class RouterTests(unittest.TestCase):
    def route(self,m=None,b=None,ram=8192,tried=()):
        return r.route("translation","ar",[model()] if m is None else m,[bench()] if b is None else b,ram,tried)
    def test_verified_local_candidate(self):
        x=self.route()
        self.assertEqual(x["state"],"LOCAL_CANDIDATE")
        self.assertFalse(x["paid_call_allowed"])
        self.assertFalse(x["publish_allowed"])
    def test_cloud_unknown_license_and_uninstalled_blocked(self):
        for m in (model(runtime="cloud"),model(cloud_disabled_verified=False),model(license_reviewed=False),model(installed=False)):
            self.assertEqual(self.route([m])["state"],"WAIT_AVAILABLE_REVIEWER")
    def test_memory_and_already_tried(self):
        self.assertEqual(self.route(ram=2048)["state"],"WAIT_AVAILABLE_REVIEWER")
        self.assertEqual(self.route(tried=[D])["state"],"WAIT_AVAILABLE_REVIEWER")
    def test_wrong_digest_language_low_quality_and_small_sample(self):
        for b in (bench(digest=E),bench(language="ko"),bench(score=94),bench(sample_count=29),bench(critical_errors=1)):
            self.assertEqual(self.route(b=[b])["state"],"WAIT_AVAILABLE_REVIEWER")
    def test_pick_higher_quality_first(self):
        x=self.route([model(),model(digest=E,name="better")],[bench(),bench(digest=E,score=99,p95_ms=900)])
        self.assertEqual(x["digest"],E)
    def test_output_binding(self):
        self.assertEqual(r.gate("translation",D,report(),1)["state"],"HOLD_EVIDENCE")
    def test_critical_error_never_passes(self):
        self.assertEqual(r.gate("translation",F,report(critical_error=True),1)["state"],"HOLD_CRITICAL_ERROR")
    def test_retry_bounded(self):
        x=report(score=94)
        self.assertEqual(r.gate("translation",F,x,1)["state"],"RETRY_LOCAL")
        self.assertEqual(r.gate("translation",F,x,2)["state"],"WAIT_AVAILABLE_REVIEWER")
    def test_required_language_and_meaning_checks(self):
        x=report();del x["checks"]["meaning"]
        self.assertEqual(r.gate("translation",F,x,1)["state"],"HOLD_EVIDENCE")
    def test_research_code_business_never_auto_approve(self):
        for task in r.HIGH_RISK:
            self.assertEqual(r.gate(task,F,report(task),1)["state"],"WAIT_INDEPENDENT_REVIEW")
    def test_qa_candidate_is_not_publish(self):
        x=r.gate("translation",F,report(),1)
        self.assertEqual(x["state"],"CANDIDATE_QA_PASS")
        self.assertFalse(x["publish_allowed"])
        self.assertFalse(x["paid_call_allowed"])
        self.assertEqual(r.gate("translation",F,report(independent_qa=False),1)["state"],"WAIT_INDEPENDENT_REVIEW")
if __name__=="__main__":unittest.main()

"""Merged P0 source contract: review only, no secrets, external requests or deploy."""
from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parents[1]
def read(path): return (ROOT/path).read_text(encoding="utf-8")
class P0IntegratedContracts(unittest.TestCase):
    def test_publisher_stages_remain_ordered(self):
        s=read("tools/publish_cf.sh")
        order=["vault_guard.sh","check_country_release_parity.py","leak_check.sh","PUBLISH_DRY_RUN","git push -q origin live"]
        self.assertEqual([s.index(x) for x in order],sorted(s.index(x) for x in order))
        w=read(".github/workflows/publish.yml")
        self.assertIn('PUBLISH_DRY_RUN="$DRY"',w)
        self.assertIn("environment: govradar-publish",w)
        self.assertIn("apply_country_overlay.sh",read("tools/daily_setup.sh"))
    def test_sample_evidence_and_failure_gate_coexist(self):
        w=read(".github/workflows/feeds.yml")
        for needle in ("python tools/verify_samples.py 4","publish_site_check.py data_branch --samples","data_branch/feeds/verify_samples_meta.json","Fail closed if optional collectors failed or did not run"):
            self.assertIn(needle,w)
        self.assertLess(w.index("python tools/verify_samples.py 4"),w.index("publish_site_check.py data_branch --samples"))
        self.assertIn("feed_sha256",read("tools/publish_site_check.py"))
    def test_dapa_official_dates_preserved(self):
        s=read("tools/feed_more.py").split("def dapa():",1)[1].split("\ndef sam():",1)[0]
        self.assertIn('"bidFrom":',s)
        self.assertIn('"bidTo":',s)
        self.assertIn('["coverage_partial"] = True',s)
        self.assertNotIn('"inqryBgnDt":',s)
if __name__=="__main__": unittest.main()

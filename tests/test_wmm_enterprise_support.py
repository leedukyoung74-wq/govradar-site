import sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from wmm_enterprise_support import make,render
class EnterpriseSupportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.c=make(ROOT)
    def test_full_scope_and_status_partition(self):
        c=self.c["coverage"]
        self.assertEqual(c["countries"],193)
        self.assertEqual(c["role_slots"],(193+c["regions"])*15)
        self.assertEqual(c["role_slots"],c["reviewed_slots"]+c["candidate_only_slots"]+c["missing_slots"])
        self.assertEqual(c["live_verified_slots"],0)
    def test_roles_do_not_inherit_parent(self):
        for iso,g in self.c["countries"].items():
            self.assertEqual(len(g["roles"]),15)
            for role,cell in g["roles"].items():
                for i in cell["reviewed"]:
                    s=g["sources"][i]
                    self.assertIn(s["authority_scope"],("national","local"))
                    self.assertEqual(s["role_evidence"][role],"ROLE_REVIEWED")
                    self.assertEqual(s["collector_status"],"NOT_LIVE_TESTED")
    def test_known_sources(self):
        for iso,role in (("KR","procurement"),("KR","policy_finance"),("US","innovation"),("CN-HK","venture"),("JP","startup")):
            self.assertTrue(self.c["countries"][iso]["roles"][role]["reviewed"],(iso,role))
    def test_queue_and_render(self):
        c=self.c["coverage"]
        self.assertEqual(len(self.c["review_queue"]),c["candidate_only_slots"]+c["missing_slots"])
        for iso in ("KR","CN-HK","KP","ER"):
            for lang in ("ko","en","es","fr","ar","vi","id"):
                self.assertEqual(render(self.c,iso,lang).count("<li>"),15)

import sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from wmm_diplomatic_network import make,render
class DiplomaticNetworkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.c=make(ROOT)
    def test_dynamic_scope(self):
        c=self.c["coverage"]
        self.assertEqual(c["countries"],193)
        self.assertEqual(c["role_slots"],(193+c["regions"])*4)
        self.assertEqual(c["role_slots"],c["reviewed_slots"]+c["not_yet_reviewed_slots"]+c["domestic_scope_slots"])
        self.assertEqual(c["partnerships_established"],0)
        self.assertEqual(len(self.c["review_queue"]),c["not_yet_reviewed_slots"])
    def test_trade_office_not_embassy(self):
        self.assertEqual(self.c["countries"]["US"]["roles"]["inbound"]["status"],"NOT_YET_REVIEWED")
        self.assertEqual(self.c["countries"]["US"]["roles"]["trade"]["status"],"OFFICIAL_REFERENCE_REVIEWED")
    def test_no_parent_copy_or_inferred_relationship(self):
        self.assertEqual(self.c["countries"]["GB-SCT"]["roles"]["outbound"]["status"],"NOT_YET_REVIEWED")
        for row in self.c["countries"].values(): self.assertEqual(row["partnership"],"NOT_ESTABLISHED")
    def test_directory_links_and_disclosure(self):
        self.assertIn("주한공관주소록",render(self.c,"GB","ko"))
        self.assertIn("no WMM affiliation",render(self.c,"GB","en"))
        self.assertIn("NOT_YET_REVIEWED",self.c["countries"]["KP"]["roles"]["inbound"]["status"])

import copy
import datetime as dt
import json
import pathlib
import sys
import unittest
import urllib.error
from unittest.mock import Mock, patch

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
import source_health as sh
import source_fallback as fb
from test_source_health_state import report
from test_source_health import NOW


def load(path):
    return json.loads((fb.ROOT/path).read_text(encoding="utf-8"))


class FallbackTest(unittest.TestCase):
    def setUp(self):
        self.config=load("tools/sources/fallback_routes.json")
        self.registry=load("tools/sources/registry.json")
        self.health=report()

    def plan(self,health=None,now=NOW):
        with patch.object(sh,"fetch",side_effect=AssertionError("offline")) as network:
            result=fb.plan(self.config,self.registry,health or self.health,now)
            network.assert_not_called()
        self.assertFalse(result["publication_approved"])
        self.assertEqual(result["network_requests"],0)
        self.assertEqual(result["automatic_substitutions"],0)
        return result["routes"]

    def test_healthy_keeps_primary(self):
        for row in self.plan():
            self.assertEqual(row["primary_action"],"KEEP_PRIMARY_SHAPE_CHECK_ONLY")
            self.assertEqual(row["alternates"],[])

    def test_stale_success_is_not_current(self):
        for row in self.plan(now=NOW+dt.timedelta(days=9)):
            self.assertEqual(row["primary_action"],"REVIEW_STALE_PRIMARY")
            self.assertEqual(len(row["alternates"]),2)

    def test_rate_limit_routes_are_review_only(self):
        def limited(url):
            raise urllib.error.HTTPError(url,429,"",{"Retry-After":"172800"},None)
        rows=self.plan(report(transport=limited))
        for row in rows:
            self.assertEqual(row["primary_action"],"WAIT_FOR_ORIGINAL_HOST_COOLDOWN")
            self.assertTrue(row["retain_last_good"])
            for alt in row["alternates"]:
                self.assertFalse(alt["network_allowed"])
                self.assertFalse(alt["automatic_substitution_allowed"])
                self.assertFalse(alt["publication_approved"])

    def test_access_denied_no_bypass(self):
        def denied(url):
            raise urllib.error.HTTPError(url,403,"",{},None)
        for row in self.plan(report(transport=denied)):
            self.assertEqual(row["primary_action"],"ACCESS_POLICY_REVIEW")
            self.assertTrue(all(not a["network_allowed"] for a in row["alternates"]))

    def test_policy_revocation_wins(self):
        self.registry=[{**r,"reuse":"UNKNOWN"} if r["id"]=="INT-WB-NOTICES" else r for r in self.registry]
        self.assertEqual(self.plan()[0]["primary_action"],"PERMISSION_REVIEW")

    def test_record_types_and_identity_cannot_be_relabelled(self):
        original=copy.deepcopy(self.config)
        for mutation in ("type","identity","url","primary","duplicate"):
            self.config=copy.deepcopy(original)
            route=self.config["routes"][0]
            alt=route["alternates"][0]
            if mutation=="type": alt["relationship"]="METADATA_ONLY"
            if mutation=="identity": alt["identity_keys"]=["project_id"]
            if mutation=="url": alt["url"]="https://example.org/"
            if mutation=="primary": route["primary"]="https://example.org/"
            if mutation=="duplicate": route["alternates"].append(copy.deepcopy(alt))
            with self.subTest(mutation=mutation),self.assertRaises(ValueError):
                self.plan()

    def test_malformed_health_or_future_clock_fails_closed(self):
        broken=copy.deepcopy(self.health)
        broken["publication_approved"]=True
        with self.assertRaises(ValueError): self.plan(broken)
        with self.assertRaises(ValueError): self.plan(now=NOW-dt.timedelta(seconds=1))

    def test_metadata_and_related_portal_not_equivalent(self):
        rows=self.plan(now=NOW+dt.timedelta(days=9))
        self.assertEqual(rows[0]["alternates"][0]["identity_keys"],["notice_id"])
        self.assertEqual(rows[1]["alternates"][0]["relationship"],"METADATA_ONLY")
        self.assertEqual(rows[1]["alternates"][1]["relationship"],"RELATED_PORTAL")
        self.assertTrue(all(not a["automatic_substitution_allowed"] for r in rows for a in r["alternates"]))

if __name__=="__main__":
    unittest.main()

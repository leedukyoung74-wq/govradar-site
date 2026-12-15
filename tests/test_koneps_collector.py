import json, os, sys, unittest, datetime
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import feed_more as FM


def page(rows, total=None, code="00"):
    return json.dumps({"response": {"header": {"resultCode": code}, "body": {"totalCount": len(rows) if total is None else total, "items": rows}}})


FUT = (datetime.date.today() + datetime.timedelta(days=10)).isoformat()
PAST = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()


def row(no, ordv="000", dl=FUT + " 10:00:00", amt="900000000", url="https://www.g2b.go.kr/x"):
    return {"bidNtceNo": no, "bidNtceOrd": ordv, "bidNtceNm": "T" + no, "bidClseDt": dl, "bidNtceDtlUrl": url,
            "dminsttNm": "기관", "presmptPrce": amt, "bidNtceDt": "2026-12-04 09:00:00"}


class Koneps(unittest.TestCase):
    def setUp(self):
        FM.STATS.clear(); os.environ["KONEPS_KEY"] = "test-key-not-real"
        self._chunk = FM.KONEPS_CHUNK_DAYS; FM.KONEPS_CHUNK_DAYS = 14   # one query window per category in tests

    def tearDown(self):
        os.environ.pop("KONEPS_KEY", None); FM.KONEPS_CHUNK_DAYS = self._chunk

    def test_error_envelope_variants(self):
        self.assertEqual(FM.koneps_envelope('{"nkoneps.com.response.ResponseError":{"header":{"resultCode":"07","resultMsg":"x"}}}')[0], "07")
        self.assertEqual(FM.koneps_envelope("<OpenAPI_ServiceResponse><cmmMsgHeader><returnReasonCode>30</returnReasonCode></cmmMsgHeader></OpenAPI_ServiceResponse>")[0], "30")
        self.assertEqual(FM.koneps_envelope("not json")[0], "missing")

    def run_with(self, by_op):
        def fetch(url):
            for op, body in by_op.items():
                if op in url: return body
            return page([])
        return FM.koneps(fetch=fetch)

    def test_deadline_kst_and_filters(self):
        got = self.run_with({"Thng": page([row("A1"), row("A2", amt="1000"), row("A3", dl=PAST + " 10:00"),
                                           row("A4", url="ftp://x"), row("A5", dl="bad")]),
                             "Frgcpt": page([row("F1", amt="0")])})
        self.assertEqual(sorted(x["sid"] for x in got), ["A1-000", "F1-000"])
        self.assertTrue(all(x["deadline_at"].endswith("+09:00") for x in got))
        f = FM.STATS["KONEPS (Korea)"]["filtered"]
        self.assertEqual((f["below-size"], f["closed"], f["missing-official-url"], f["bad-deadline"]), (1, 1, 1, 1))

    def test_highest_order_kept(self):
        got = self.run_with({"Servc": page([row("B1", "000"), row("B1", "002"), row("B1", "001")])})
        self.assertEqual([x["sid"] for x in got], ["B1-002"])

    def test_error_code_is_failure_not_zero(self):
        self.run_with({"Thng": page([], code="30")})
        st = FM.STATS["KONEPS (Korea)"]
        self.assertGreaterEqual(st["failed"], 1)
        self.assertTrue(any("resultCode=30" in n for n in st["notes"]))

    def test_page_cap_marks_partial(self):
        old = FM.KONEPS_PAGE_CAP; FM.KONEPS_PAGE_CAP = 1
        try:
            self.run_with({"Cnstwk": page([row("C1")], total=5000)})
        finally:
            FM.KONEPS_PAGE_CAP = old
        self.assertTrue(FM.STATS["KONEPS (Korea)"].get("coverage_partial"))

    def test_no_key_skips_and_key_masked(self):
        os.environ.pop("KONEPS_KEY")
        self.assertEqual(FM.koneps(fetch=lambda u: page([])), [])
        self.assertTrue(FM.STATS["KONEPS (Korea)"]["skipped"])
        os.environ["KONEPS_KEY"] = "abc123secret"
        self.assertNotIn("abc123secret", FM.mask("x?serviceKey=abc123secret&y=1 abc123secret"))


    def test_numeric_order_with_unpadded_revisions(self):
        got = self.run_with({"Servc": page([row("B1", "9"), row("B1", "10")])})
        self.assertEqual([x["sid"] for x in got], ["B1-10"])

    def test_latest_closed_does_not_restore_old_revision(self):
        got = self.run_with({"Servc": page([row("B1", "1"), row("B1", "2", dl=PAST + " 10:00")])})
        self.assertEqual(got, [])
        self.assertIn("B1", FM.KONEPS_OBSERVED)

    def test_latest_small_does_not_restore_old_revision(self):
        got = self.run_with({"Thng": page([row("B1", "1"), row("B1", "2", amt="1")])})
        self.assertEqual(got, [])

    def test_conflicting_revision_withheld(self):
        got = self.run_with({"Thng": page([row("B1", "2"), row("B1", "2", amt="950000000")])})
        self.assertEqual(got, [])
        self.assertTrue(FM.STATS["KONEPS (Korea)"]["coverage_partial"])

    def test_nonofficial_url_withheld(self):
        got = self.run_with({"Thng": page([row("B1", url="https://www.g2b.go.kr.example.invalid/x")])})
        self.assertEqual(got, [])

    def test_missing_order_does_not_restore_prior_revision(self):
        got = self.run_with({"Thng": page([row("B1", "1"), row("B1", "")])})
        self.assertEqual(got, [])
        self.assertIn("B1", FM.KONEPS_OBSERVED)


class DirectTransportGuardTests(unittest.TestCase):
    def test_direct_real_transport_without_reservation_makes_no_request(self):
        from unittest.mock import patch
        with patch.dict(os.environ, {"KONEPS_KEY":"offline-fake"}, clear=True):
            FM.STATS.clear()
            with patch.object(FM, "_get", side_effect=AssertionError("network forbidden")) as get:
                self.assertEqual(FM.koneps(), [])
                get.assert_not_called()
                self.assertEqual(FM.STATS["KONEPS (Korea)"]["guard_hold"],"not_reserved")
            FM.STATS.clear()

if __name__ == "__main__":
    unittest.main()

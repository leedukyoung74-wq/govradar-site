import datetime, os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import feed_tenders as FT  # noqa: E402


class UrgentFlag(unittest.TestCase):
    R = datetime.date(2026, 12, 1)

    def test_expired_by_korean_date_is_never_urgent(self):
        self.assertFalse(FT.urgent_flag("2026-11-30", self.R))
        self.assertFalse(FT.urgent_flag("2026-11-29", self.R))

    def test_d0_to_d2_urgent(self):
        for d in ("2026-12-01", "2026-12-02", "2026-12-03"):
            self.assertTrue(FT.urgent_flag(d, self.R), d)

    def test_later_or_bad_not_urgent(self):
        self.assertFalse(FT.urgent_flag("2026-12-04", self.R))
        self.assertFalse(FT.urgent_flag("", self.R))
        self.assertFalse(FT.urgent_flag("soon", self.R))

    def test_current_feed_has_no_expired_urgent_after_fix(self):
        import json
        from pathlib import Path
        p = Path(os.environ.get("WMM_TENDER_SNAPSHOT") or
                 Path(__file__).resolve().parents[1] / "data_branch" / "feeds" / "tenders.json")
        if not p.is_file():
            if os.environ.get("WMM_REQUIRE_TENDER_SNAPSHOT") == "1":
                self.fail("Required read-only tender snapshot missing")
            self.skipTest("data branch not checked out")
        with p.open(encoding="utf-8") as fp:
            doc = json.load(fp)
        items = doc.get("items")
        self.assertIsInstance(items, list)
        self.assertGreater(len(items), 0, "Empty snapshot cannot pass as verified")
        self.assertEqual(doc.get("count"), len(items))
        # 2026-12-05: 이 시험은 수집 '전'에 돈다. 벽시계(오늘)로 재면 자료가 하루만 묵어도 FAIL → 수집이 멈추고 자료가 더 묵는
        # 교착이 생겼다(12-02~12-05 수집 6회 연속 중단). 저장된 긴급 표시는 그 피드를 만든 시각(KST 날짜) 기준으로 검사한다.
        # 자료가 오래됐는지는 수집 뒤 'Check the public site reads fresh feeds' 단계가 따로 막는다.
        KST = datetime.timezone(datetime.timedelta(hours=9))
        try:
            today = datetime.datetime.strptime(str(doc.get("updated", ""))[:16], "%Y-%m-%dT%H:%M").replace(tzinfo=datetime.timezone.utc).astimezone(KST).date()
        except ValueError:
            self.skipTest("stored feed 'updated' is malformed — not judged here (no wall-clock fallback); the post-collection quality gate validates it")
        invalid, bad = [], []
        for i, x in enumerate(items):
            try:
                deadline = datetime.date.fromisoformat(str(x.get("deadline", ""))[:10])
            except (ValueError, TypeError):
                invalid.append(i)
                continue
            if type(x.get("urgent")) is not bool:
                invalid.append(i)
            if x.get("urgent") is True and (
                deadline < today or not FT.urgent_flag(x["deadline"], today)
                or x.get("stale") is True or x.get("verify") == "partial"
            ):
                bad.append(i)
        self.assertEqual(invalid, [], "Invalid deadline or stored urgent field at row indices")
        self.assertEqual(bad, [], "Invalid stored urgent flags at row indices")
        print("Read-only stored tender flags checked:", len(items), "feed KST date:", today)



if __name__ == "__main__":
    unittest.main()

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

    def test_snapshot_urgent_flags_match_snapshot_generation_day(self):
        """Validate the immutable JSON as of its own generated timestamp.

        A snapshot created yesterday correctly marked yesterday's D-0 notices
        urgent at generation time. Re-evaluating those stored flags against
        today's date breaks pre-collection CI, which then blocks today's
        refresh forever. Current-day freshness is a separate operational gate.
        """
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

        timestamp = doc.get("updated")
        self.assertIsInstance(timestamp, str, "Snapshot needs a provenance timestamp")
        try:
            asof = datetime.datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        except ValueError as exc:
            self.fail(f"Invalid published snapshot timestamp: {type(exc).__name__}")
        self.assertIsNotNone(asof.tzinfo, "Snapshot timestamp must include UTC offset")
        kst = datetime.timezone(datetime.timedelta(hours=9))
        today = datetime.datetime.now(kst).date()
        snapshot_day = asof.astimezone(kst).date()
        self.assertLessEqual(snapshot_day, today, "Future-dated snapshot is invalid")

        invalid, bad, expired_now = [], [], []
        for i, x in enumerate(items):
            try:
                deadline = datetime.date.fromisoformat(str(x.get("deadline", ""))[:10])
            except (ValueError, TypeError):
                invalid.append(i)
                continue
            if type(x.get("urgent")) is not bool:
                invalid.append(i)
            if x.get("urgent") is True and (
                deadline < snapshot_day or not FT.urgent_flag(x["deadline"], snapshot_day)
                or x.get("stale") is True or x.get("verify") == "partial"
            ):
                bad.append(i)
            if x.get("urgent") is True and deadline < today:
                expired_now.append(i)
        self.assertEqual(invalid, [], "Invalid stored deadline/urgent field at row indices")
        self.assertEqual(bad, [], "Invalid urgent flags AT SNAPSHOT GENERATION at row indices")
        print("READ_ONLY_SNAPSHOT_ASOF_PASS:", len(items), "snapshot_kst:", snapshot_day,
              "today_kst:", today, "EXPIRED_IF_REUSED_TODAY:", len(expired_now),
              "current-day freshness must be checked independently")

    def test_yesterday_d0_is_valid_then_but_not_today(self):
        """Frozen D-0 status must not depend on CI runner's calendar date."""
        yesterday = datetime.date(2026, 12, 2)
        today = datetime.date(2026, 12, 3)
        self.assertTrue(FT.urgent_flag("2026-12-02", yesterday))
        self.assertFalse(FT.urgent_flag("2026-12-02", today))



if __name__ == "__main__":
    unittest.main()

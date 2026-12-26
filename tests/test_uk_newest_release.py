"""Contracts Finder and Find a Tender list several releases of one notice. The newest one is the notice. No network."""
import datetime
import itertools
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import feed_more as FM  # noqa: E402

OCID, U = "ocds-b5fd17-e3c02f86-87d3-4ff0-b737-bbf2e4e89526", "8880eeeb-af31-40f8-9887-a06bc5166ef0"
END = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=30)).strftime("%Y-%m-%dT10:00:00Z")
LATER = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=45)).strftime("%Y-%m-%dT15:00:00Z")


def release(number, date, title, status="active", end=END, amount=5_000_000, ocid=OCID):
    return {"ocid": ocid, "id": f"{U}-{number}", "date": date, "buyer": {"name": "DERBY CITY COUNCIL"},
            "tender": {"title": title, "status": status, "tenderPeriod": {"endDate": end}, "value": {"amount": amount, "currency": "GBP"}}}


OLD = release(924591, "2026-12-15T10:14:56Z", "Flexible Framework for the Provision of Community Short Breaks")
NEW = release(924594, "2026-12-15T10:16:25Z", "TD2370 - Flexible Framework for the Provision of Community Short Breaks", end=LATER)


class NewestRelease(unittest.TestCase):
    def collect(self, source, releases):
        FM.STATS.clear()
        pages = itertools.chain([json.dumps({"releases": releases, "links": {}})], itertools.repeat(json.dumps({"releases": [], "links": {}})))
        with mock.patch.object(FM, "_get", side_effect=lambda *a, **k: next(pages)), mock.patch("time.sleep"):
            return source()

    def test_real_case_in_any_order(self):
        for source in (FM.ukcf, FM.uk):
            for order in itertools.permutations([OLD, NEW]):
                got = self.collect(source, list(order))
                self.assertEqual([(x["title"], x["deadline_at"]) for x in got], [(NEW["tender"]["title"], LATER)], source.__name__)

    def test_notice_withdrawn_or_closed_by_its_newest_release_is_not_listed(self):
        for status in ("cancelled", "withdrawn", "complete", "unsuccessful"):
            gone = release(924600, "2026-12-16T09:00:00Z", "same", status=status)
            for order in itertools.permutations([OLD, NEW, gone]):
                for source in (FM.ukcf, FM.uk): self.assertEqual(self.collect(source, list(order)), [], (status, source.__name__))

    def test_deadline_moved_into_the_past_is_not_listed(self):
        gone = release(924600, "2026-12-16T09:00:00Z", "same", end="2026-12-01T10:00:00Z")
        for order in ([gone, NEW], [NEW, gone]): self.assertEqual(self.collect(FM.ukcf, order), [])

    def test_same_instant_uses_the_release_number_and_a_missing_date_is_oldest(self):
        a, b = release(9, "2026-12-15T10:00:00Z", "nine"), release(10, "2026-12-15T11:00:00+01:00", "ten")
        undated = release(99, None, "undated")
        for order in itertools.permutations([a, b, undated]):
            self.assertEqual([x["title"] for x in self.collect(FM.ukcf, list(order))], ["ten"])

    def test_find_a_tender_numbers_are_serial_then_year(self):
        """Independent review of c6dd142 (2026-12-26 20:06): 000002-2026 and 000001-2026 both sorted as 2026."""
        def fts(i, **k): return dict(release(1, "2026-12-15T10:00:00Z", i, **k), id=i)
        for want, pair in (([], [fts("000002-2026", status="cancelled"), fts("000001-2026")]), (["000002-2026"], [fts("000002-2026"), fts("000001-2026", status="cancelled")]), (["000003-2027"], [fts("000003-2027"), fts("999999-2026")])):
            for order in itertools.permutations(pair): self.assertEqual([x["title"] for x in self.collect(FM.uk, list(order))], want)

    def test_two_releases_nothing_can_tell_apart_are_not_kept_open(self):
        a, b = dict(release(1, "2026-12-15T10:00:00Z", "open"), id="x"), dict(release(1, "2026-12-15T10:00:00Z", "gone", status="cancelled"), id="y")
        for order in itertools.permutations([a, b]): self.assertEqual(self.collect(FM.uk, list(order)), [])

    def test_the_order_of_arrival_never_decides(self):
        """Independent re-review of 3231705 (2026-12-26 20:10)."""
        a, b, c = (dict(release(1, "2026-12-15T10:00:00Z", t), id=i) for t, i in (("A", "x"), ("B", "y"), ("C", "y")))
        for group in ([a, b], [a, b, c], [b, c]):
            got = {tuple(x["title"] for x in self.collect(FM.uk, list(order))) for order in itertools.permutations(group)}
            self.assertEqual(len(got), 1, got); self.assertEqual(len(next(iter(got))), 1)

    def test_equal_amounts_at_the_cap_do_not_depend_on_arrival_order(self):
        ocids = [f"ocds-b5fd17-{n:02d}" for n in range(41)]
        rels = [release(n, "2026-12-15T10:00:00Z", ocid, ocid=ocid) for n, ocid in enumerate(ocids)]
        for order in (rels, rels[::-1], rels[20:] + rels[:20]):
            self.assertEqual([x["sid"] for x in self.collect(FM.uk, order)], ocids[:40])
            self.assertEqual(FM.stat("UK Find a Tender")["filtered"].get("source-cap"), 1)

    def test_releases_without_an_id_are_not_merged_with_each_other(self):
        row = FM._ordered(lambda r: {"title": r["tender"]["title"]} if r["tender"]["status"] == "active" else None)
        a, b = (dict(release(1, d, t, status=s), ocid=None, id=None) for d, t, s in (("2026-12-15T10:00:00Z", "A", "active"), ("2026-12-16T10:00:00Z", "B", "cancelled")))
        FM.STATS.clear(); keep = dict(release(5, "2026-12-15T10:00:00Z", "K"))
        self.assertEqual([x["title"] for x in FM._newest("UK Find a Tender", [row(a), row(keep), row(b)])], ["K"]); self.assertEqual(FM.stat("UK Find a Tender")["filtered"].get("no-identifier"), 2)

    def test_other_notices_are_kept_and_updates_are_counted(self):
        other = release(1, "2026-12-14T10:00:00Z", "other", ocid="ocds-b5fd17-other")
        got = self.collect(FM.ukcf, [NEW, other, OLD])
        self.assertEqual({x["title"] for x in got}, {NEW["tender"]["title"], "other"})
        self.assertEqual(FM.stat("UK Contracts Finder")["filtered"].get("same-notice-update"), 1)


if __name__ == "__main__":
    unittest.main()

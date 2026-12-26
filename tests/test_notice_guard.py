"""Whole-feed check: every publisher answer here is synthetic, no network."""
import datetime
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import notice_guard as G  # noqa: E402

NOW = datetime.datetime(2026, 12, 26, 9, 0, tzinfo=G.UTC)
END = "2027-01-22T12:00:00Z"


def notice(**k):
    return dict({"source": "UK Contracts Finder", "sid": "ocds-b5fd17-1", "iso": "GB", "title": "Display Services", "deadline": "2027-01-22", "deadline_at": END, "est": "916666", "cur": "GBP", "url": "https://x"}, **k)


def off(**k): return dict(G.record("Display Services", END, 916666, "GBP", "OPEN", "active"), **k)


def rel(n, date, title="Display Services", amount=916666, status="active", end=END, tag="tender", cur="GBP"):
    return {"ocid": "ocds-b5fd17-1", "id": "u-%d" % n, "date": date, "tag": [tag], "tender": {"title": title, "status": status, "tenderPeriod": {"endDate": end}, "value": {"amount": amount, "currency": cur}}}


class Judge(unittest.TestCase):
    def v(self, x, o, before=None): return G.judge(x, o, NOW, before)

    def test_same(self):
        self.assertEqual(self.v(notice(), off())[0], "OK"); self.assertEqual(self.v(notice(deadline_at="2027-01-22T13:00:00+01:00"), off())[0], "OK")
        self.assertEqual(self.v(notice(title="DISPLAY  services!"), off())[0], "OK"); self.assertEqual(self.v(notice(est="", cur=""), off(amount=None, currency=""))[0], "OK")

    def test_real_ten_times_larger_amount_is_held(self):
        v, why, diff = self.v(notice(est="9160000"), off()); self.assertEqual((v, diff["est"]), ("HELD", ["9160000", "916666"])); self.assertIn("amount differs", why[0])

    def test_newer_official_values_replace_ours_and_are_recorded(self):
        v, why, diff = self.v(notice(title="Old", est="800000", deadline="2027-01-10", deadline_at="2027-01-10T12:00:00Z"), off())
        self.assertEqual((v, why), ("FIXED", ["deadline_at", "est", "title"])); self.assertEqual(diff["deadline_at"], ["2027-01-10T12:00:00Z", END])

    def test_currency(self):
        self.assertEqual(self.v(notice(cur="EUR"), off())[0], "HELD"); self.assertEqual(self.v(notice(cur=""), off())[0], "HELD"); self.assertEqual(self.v(notice(cur="XXX"), None)[0], "HELD"); self.assertEqual(self.v(notice(), off(currency="??"))[0], "HELD")

    def test_gone_or_closed(self):
        self.assertEqual(self.v(notice(), off(status="GONE", why="cancelled"))[0], "REMOVED"); self.assertEqual(self.v(notice(), off(deadline_at="2026-12-20T10:00:00Z"))[0], "REMOVED"); self.assertEqual(self.v(notice(deadline="2026-12-25", deadline_at="2026-12-25T10:00:00Z"), None)[0], "REMOVED")

    def test_not_read_is_never_ok(self):
        self.assertEqual(self.v(notice(), None)[0], "UNREAD"); self.assertEqual(self.v(notice(), off(status="UNKNOWN"))[0], "UNREAD"); self.assertEqual(self.v(notice(), off(deadline_at="soon"))[0], "UNREAD"); self.assertEqual(self.v(notice(), off(deadline_at=""))[0], "UNREAD")

    def test_broken_values(self):
        for k in ({"est": "abc"}, {"est": "-5"}, {"est": "0"}, {"est": "nan"}, {"deadline_at": "tomorrow", "deadline": "tomorrow"}, {"deadline": "2027-01-10"}): self.assertEqual(self.v(notice(**k), off())[0], "HELD", k)
        self.assertEqual(self.v(notice(), off(amount=None, currency=""))[0], "HELD")

    def test_jump_since_last_publication_without_an_official_read(self):
        self.assertEqual(self.v(notice(est="9160000"), None, notice())[0], "HELD"); self.assertEqual(self.v(notice(est="1000000"), None, notice())[0], "UNREAD")

    def test_an_official_extension_keeps_a_notice_whose_old_deadline_passed(self):
        x = notice(deadline="2026-12-25", deadline_at="2026-12-25T12:00:00Z"); v, why, diff = self.v(x, off()); self.assertEqual((v, diff["deadline_at"]), ("FIXED", ["2026-12-25T12:00:00Z", END]))
        for o in (None, off(status="UNKNOWN"), off(status="GONE"), off(deadline_at="2026-12-26T08:00:00Z"), off(deadline_at="")): self.assertEqual(self.v(x, o)[0], "REMOVED", o)

    def test_a_negative_official_amount_is_never_written(self):
        for o in (off(amount=-500.0), dict(off(amount=-500.0), now_as="900-2026", now_url="u")): self.assertEqual(self.v(notice(est="100"), o)[0], "HELD", o)
        self.assertEqual(self.v(notice(est="", cur=""), off(amount=-1.0))[0], "HELD")

    def test_a_jump_is_held_when_the_official_record_cannot_confirm_the_amount(self):
        was = notice(est="100"); self.assertEqual(self.v(notice(est="1000"), off(status="UNKNOWN"), was)[0], "HELD"); self.assertEqual(self.v(notice(est="1000"), off(status="UNKNOWN"), notice(est="900"))[0], "UNREAD")
        self.assertEqual(self.v(notice(est="1000"), off(status="GONE"), was)[0], "REMOVED"); self.assertEqual(self.v(notice(est="1000"), off(amount=1000), was)[0], "OK")

    def test_titles_differ_anywhere_in_what_we_keep(self):
        a = "A" * 150; self.assertFalse(G.same_text(a + " Lot 1", a + " Lot 2")); self.assertEqual(self.v(notice(title=a + " Lot 1"), off(title=a + " Lot 2"))[0], "FIXED")
        long = "Supply of medical equipment " * 12; self.assertTrue(G.same_text(long[:220], long)); self.assertTrue(G.same_text(long[:217] + "...", long)); self.assertFalse(G.same_text(long[:100], long)); self.assertFalse(G.same_text("", long)); self.assertFalse(G.same_text(long[:219] + "X", long))


class Readers(unittest.TestCase):
    def one(self, source, items, get, **k): return source(items, get, G.time.monotonic() + 60, NOW.date(), **k)

    def test_contracts_finder_uses_the_newest_release_in_any_order(self):
        a, b = rel(1, "2026-12-15T10:14:56Z", amount=9160000), rel(2, "2026-12-15T10:16:25Z")
        for r in ([a, b], [b, a]): self.assertEqual(self.one(G.contracts_finder, [notice()], lambda u: {"releases": r})["ocds-b5fd17-1"]["amount"], 916666)
        gone = rel(3, "2026-12-16T00:00:00Z", status="cancelled"); self.assertEqual(self.one(G.contracts_finder, [notice()], lambda u: {"releases": [gone, a, b]})["ocds-b5fd17-1"]["status"], "GONE")
        award = rel(3, "2026-12-16T00:00:00Z", tag="award"); self.assertEqual(self.one(G.contracts_finder, [notice()], lambda u: {"releases": [award, a]})["ocds-b5fd17-1"]["status"], "GONE")

    def test_find_a_tender_stops_when_asked_to_slow_down(self):
        calls = []
        def get(u): calls.append(u); raise urllib.error.HTTPError(u, 429, "x", {}, None)
        with mock.patch.object(G.time, "sleep"): self.assertEqual(self.one(G.find_a_tender, [notice(sid="a"), notice(sid="b")], get), {})
        self.assertEqual(len(calls), 1)

    def ted(self, later, lots=("LOT-1",), x=None):
        base = {"notice-title": {"eng": "Spain – Display Services"}, "deadline-receipt-tender-date-lot": ["2027-01-30+01:00", "2027-01-22+01:00"], "deadline-receipt-tender-time-lot": ["10:00:00+01:00", "13:00:00+01:00"],
                "estimated-value-proc": "916666", "estimated-value-cur-proc": "GBP", "procedure-identifier": "p", "notice-type": "cn-standard", "publication-number": "800-2026", "identifier-lot": list(lots)}
        get = lambda u, body: {"notices": [base] if "publication-number" in body["query"] else [base] + [dict(base, **n) for n in later]}
        return self.one(G.ted, [x or notice(source="EU TED", sid="800-2026")], get)["800-2026"]

    def test_ted_correction_result_and_cancellation_are_later_notices(self):
        CH = {"change-notice-version-identifier": "a-01"}; x = notice(source="EU TED", sid="800-2026"); n = lambda p, t="cn-standard", **k: dict({"publication-number": p, "notice-type": t}, **{q.replace("_", "-"): v for q, v in k.items()})
        same = self.ted([]); self.assertEqual((same["title"], G.moment(same["deadline_at"])[0], G.judge(x, same, NOW)[0]), ("Display Services", G.moment(END)[0], "OK"))
        for quiet in (n("900-2026"), dict(n("700-2026"), **CH), n("900-2026", "pin-only"), n("900-2026", "can-standard", winner_selection_status=["open-nw"])): self.assertEqual(G.judge(x, self.ted([quiet]), NOW)[0], "OK", quiet)
        for end in ("clos-nw", "selec-w"): self.assertEqual(G.judge(x, self.ted([n("5-2027", "can-standard", winner_selection_status=[end])]), NOW)[0], "REMOVED")
        self.assertEqual(G.judge(x, self.ted([n("900-2026", "can-standard", winner_selection_status=["clos-nw"])], lots=("LOT-1", "LOT-2")), NOW)[0], "OK")      # one of two lots ended
        self.assertEqual(G.judge(x, self.ted([dict(n("900-2026", change_reason_code=["cancel"]), **CH)]), NOW)[0], "REMOVED")
        fix = dict(n("900-2026", estimated_value_proc="91666", deadline_receipt_tender_date_lot=["2027-02-12+01:00"], deadline_receipt_tender_time_lot=["09:30:00+01:00"]), **CH)
        v, why, diff = G.judge(x, self.ted([dict(n("850-2026"), **CH), fix]), NOW); self.assertEqual((v, why, sorted(diff)), ("FIXED", ["replaced by 900-2026"], ["deadline_at", "est", "sid", "url"])); self.assertEqual((diff["est"][1], diff["deadline_at"][1]), ("91666", "2027-02-12T09:30:00+01:00"))

    def test_ted_two_results_for_one_lot_do_not_close_the_other_lot(self):
        x = notice(source="EU TED", sid="800-2026"); n = lambda p, lot, st: {"publication-number": p, "notice-type": "can-standard", "identifier-lot": lot, "winner-selection-status": st}; two = ("LOT-1", "LOT-2")
        self.assertEqual(G.judge(x, self.ted([n("900-2026", ["LOT-1"], ["selec-w"]), n("901-2026", ["LOT-1"], ["selec-w"])], lots=two), NOW)[0], "OK")
        self.assertEqual(G.judge(x, self.ted([n("900-2026", ["LOT-1"], ["selec-w"]), n("901-2026", ["LOT-2"], ["open-nw"])], lots=two), NOW)[0], "OK")
        self.assertEqual(G.judge(x, self.ted([n("900-2026", ["LOT-1"], ["selec-w"]), n("901-2026", ["LOT-2"], ["clos-nw"])], lots=two), NOW)[0], "REMOVED")
        self.assertEqual(G.judge(x, self.ted([n("900-2026", ["LOT-1", "LOT-2"], ["selec-w", "clos-nw"])], lots=two), NOW)[0], "REMOVED")
        self.assertEqual(G.judge(x, self.ted([n("900-2026", [], ["selec-w"])], lots=()), NOW)[0], "REMOVED"); self.assertEqual(G.judge(x, self.ted([n("900-2026", [], ["selec-w", "open-nw"])], lots=()), NOW)[0], "OK"); self.assertEqual(G.judge(x, self.ted([n("900-2026", [], [])], lots=()), NOW)[0], "OK")

    def test_prozorro_without_a_known_status_is_not_removed(self):
        x = notice(source="Prozorro (Ukraine)", sid="UA-1", pid="a" * 32); t = {"tenderID": "UA-1", "title": "Display Services", "tenderPeriod": {"endDate": END}, "value": {"amount": 916666, "currency": "GBP"}}
        with mock.patch.object(G.time, "sleep"):
            for st, want, verdict in ((None, "UNKNOWN", "UNREAD"), ("", "UNKNOWN", "UNREAD"), ("draft.future", "UNKNOWN", "UNREAD"), ("active.qualification", "GONE", "REMOVED"), ("complete", "GONE", "REMOVED"), ("active.tendering", "OPEN", "OK")):
                o = self.one(G.prozorro, [x], lambda u: {"data": dict(t, **({} if st is None else {"status": st}))})["UA-1"]; self.assertEqual((o["status"], G.judge(x, o, NOW)[0]), (want, verdict), st)

    def test_a_replaced_notice_is_not_listed_twice(self):
        new = dict(off(), now_as="900-2026", now_url="u"); t = lambda *s: [notice(source="EU TED", sid=i, url="u" + i, eur=1) for i in s]
        kept, r = G.check(t("800-2026", "801-2026"), now=NOW, sources={"EU TED": lambda *a: {"800-2026": new, "801-2026": new}}); self.assertEqual(([x["sid"] for x in kept], r["total"]), (["900-2026"], {"FIXED": 1, "REMOVED": 1}))
        kept, r = G.check(t("800-2026", "900-2026"), now=NOW, sources={"EU TED": lambda *a: {"800-2026": new, "900-2026": off()}}); self.assertEqual(([x["sid"] for x in kept], r["total"]), (["900-2026"], {"REMOVED": 1, "OK": 1}))

    def test_prozorro_id_must_match(self):
        x = notice(source="Prozorro (Ukraine)", sid="UA-1", pid="a" * 32); t = {"tenderID": "UA-1", "title": "Display Services", "tenderPeriod": {"endDate": END}, "value": {"amount": 916666, "currency": "GBP"}, "status": "active.tendering"}
        with mock.patch.object(G.time, "sleep"):
            self.assertEqual(self.one(G.prozorro, [x], lambda u: {"data": t})["UA-1"]["status"], "OPEN"); self.assertEqual(self.one(G.prozorro, [x], lambda u: {"data": dict(t, status="cancelled")})["UA-1"]["status"], "GONE"); self.assertEqual(self.one(G.prozorro, [x], lambda u: {"data": dict(t, tenderID="UA-2")}), {})


class Whole(unittest.TestCase):
    def test_one_publisher_in_trouble_does_not_stop_the_others(self):
        def broken(*a): raise OSError("down")
        items = [notice(), notice(source="EU TED", sid="1-2026"), notice(source="SAM.gov (US)", sid="z", est="", cur="")]
        kept, r = G.check(items, now=NOW, sources={"UK Contracts Finder": lambda *a: {"ocds-b5fd17-1": off()}, "EU TED": broken})
        self.assertEqual((len(kept), r["total"], r["checked"]), (3, {"OK": 1, "UNREAD": 2}, 1)); self.assertEqual((r["reading"]["EU TED"], r["reading"]["SAM.gov (US)"]), ("FAILED OSError", "NO_PUBLIC_RECORD_READER")); self.assertEqual(list(r["last_read"]), ["UK Contracts Finder|ocds-b5fd17-1"])

    def test_apply_writes_only_what_is_allowed(self):
        def run(items, answers, *extra):
            with tempfile.TemporaryDirectory() as d:
                f = Path(d, "tenders.json"); f.write_text(json.dumps({"updated": "u", "count": len(items), "items": items})); real = G.check
                with mock.patch.object(G, "check", lambda i, **k: real(i, now=NOW, sources={"UK Contracts Finder": lambda *a: answers})), mock.patch("builtins.print"): code = G.main([d, "--report", str(Path(d, "r.json")), *extra])
                return code, json.loads(f.read_text()), json.loads(Path(d, "r.json").read_text())
        items = [notice(sid="s%d" % i, url="u%d" % i) for i in range(10)]; good = {x["sid"]: off() for x in items}
        ans = dict(good, s0=off(status="GONE", why="cancelled"), s1=off(amount=1000000))
        code, d, r = run(items, ans); self.assertEqual((code, d["count"], r["applied"]), (0, 10, False))                       # read only by default
        code, d, r = run(items, ans, "--apply"); self.assertEqual((code, d["count"], len(d["items"]), r["applied"]), (0, 9, 9, True)); x = [i for i in d["items"] if i["sid"] == "s1"][0]; self.assertEqual((x["est"], x["corrected"]), ("1000000", "2026-12-26T09:00Z"))
        code, d, r = run(items, {k: off(status="GONE", why="cancelled") for k in good}, "--apply"); self.assertEqual((code, d["count"], r["applied"]), (1, 10, False)); self.assertIn("20%", r["not_applied"])

    def test_a_corrected_notice_is_not_counted_as_new_and_urgency_follows_the_deadline(self):
        new = dict(off(deadline_at="2026-12-28T10:00:00Z"), now_as="900-2026", now_url="u"); x = notice(source="EU TED", sid="800-2026", added="2026-12-26", urgent=False)
        for old in ("800-2026", "900-2026"):
            kept, _ = G.check([x], now=NOW, previous=[notice(source="EU TED", sid=old, added="2026-12-14")], sources={"EU TED": lambda *a: {"800-2026": new}}); self.assertEqual((kept[0]["added"], kept[0]["urgent"], kept[0]["deadline"]), ("2026-12-14", True, "2026-12-28"))

    def test_the_daily_run_checks_before_it_counts_and_publishes(self):
        s = (ROOT / ".github/workflows/feeds.yml").read_text(encoding="utf-8"); at = [s.index(x) for x in ("run: python tools/feed_tenders.py", "python tools/notice_guard.py data_branch/feeds --apply", "python3 tools/feed_cty.py", "run: python tools/feed_today.py", "run: python tools/quality_gate.py data_branch", "- name: Publish to data branch")]
        self.assertEqual(at, sorted(at))

    def test_checked_counts_only_notices_whose_official_record_was_read(self):
        kept, r = G.check([notice(source="No Reader", sid="n1", est="abc"), notice(est="abc"), notice(sid="ocds-b5fd17-2")], now=NOW, sources={"UK Contracts Finder": lambda *a: {"ocds-b5fd17-2": off()}})
        self.assertEqual((r["total"], r["checked"], r["decided_without_official_record"], len(kept)), ({"HELD": 2, "OK": 1}, 1, 2, 1))

    def test_one_time_budget_is_shared_and_the_slowest_publisher_goes_last(self):
        seen = []; read = lambda s: (lambda group, get, end, day: seen.append((s, end)) or {})
        G.check([notice(source=s, sid=s) for s in ("UK Find a Tender", "Nobody", "EU TED", "World Bank")], now=NOW, sources={s: read(s) for s in G.SOURCES})
        self.assertEqual([s for s, _ in seen], ["EU TED", "World Bank", "UK Find a Tender"]); self.assertEqual(len({e for _, e in seen}), 1)

    def test_oldest_check_goes_first(self):
        a, b, c = notice(sid="a"), notice(sid="b"), notice(sid="c", deadline_at="2027-01-01T00:00:00Z"); s = {"UK Contracts Finder|a": "2026-12-20T00:00Z", "UK Contracts Finder|b": "2026-12-26T00:00Z"}
        self.assertEqual([x["sid"] for x in sorted([a, b, c], key=lambda x: G.order(x, s))], ["c", "a", "b"])


if __name__ == "__main__":
    unittest.main()

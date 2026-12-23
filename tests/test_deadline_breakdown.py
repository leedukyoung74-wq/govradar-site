"""Deadline certainty is a split of the existing candidate count, not live status."""
import datetime as dt
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import deadline as DL
import feed_cty as FC
import feed_today as FT
import quality_gate as QG

class DeadlineBreakdownTests(unittest.TestCase):
    def test_exact_uncertain_closed_stale_and_partial(self):
        now=dt.datetime(2026,12,16,10,tzinfo=dt.timezone.utc)
        rows=[{"deadline_at":"2026-12-17T09:00:00+02:00"},
              {"deadline_at":"2026-12-17T09:00:00"},
              {"deadline":"2026-12-17"},
              {"deadline_at":"2026-12-16T09:00:00Z"},
              {"deadline":"2026-12-17","stale":True},
              {"deadline":"2026-12-17","verify":"partial"},
              {"deadline":"bad"}]
        self.assertEqual(DL.deadline_breakdown(rows,now),{"exact":1,"uncertain":2})
        self.assertEqual(sum(DL.deadline_breakdown(rows,now).values()),sum(DL.is_listed_open(x,now) for x in rows))

    def test_home_and_country_generators(self):
        future=(dt.datetime.now(dt.timezone.utc).date()+dt.timedelta(days=3)).isoformat()
        items=[{"iso":"GB","deadline_at":future+"T12:00:00Z","deadline":future},
               {"iso":"BD","deadline":future},
               {"iso":"BD","deadline":future,"stale":True}]
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            feeds=root/"feeds"
            feeds.mkdir()
            (feeds/"tenders.json").write_text(json.dumps({"items":items}),encoding="utf8")
            with patch.object(FC,"FEEDS",str(feeds)):
                FC.main()
            with patch.object(FT,"D",str(root)),patch.object(FT,"NOW",dt.datetime.now(dt.timezone.utc)):
                today=FT.build()
            summary=json.loads((feeds/"cty/_summary.json").read_text(encoding="utf8"))
            bd=json.loads((feeds/"cty/BD.json").read_text(encoding="utf8"))
            self.assertEqual(summary["t"]["deadline_breakdown"],{"exact":1,"uncertain":1})
            self.assertEqual(today["deadline_breakdown"],summary["t"]["deadline_breakdown"])
            self.assertEqual(today["n"]["open"],summary["t"]["n"])
            self.assertEqual(bd["t"]["deadline_breakdown"],{"exact":0,"uncertain":1})

    def test_gate_rejects_inconsistent_breakdown(self):
        for bad in (None, {"exact":1}, {"exact":-1,"uncertain":2},
                    {"exact":True,"uncertain":0}, {"exact":1,"uncertain":1}):
            self.assertTrue(QG.check_deadline_breakdown({"deadline_breakdown":bad},1,"test"))
        self.assertEqual(QG.check_deadline_breakdown({"deadline_breakdown":{"exact":1,"uncertain":0}},1,"test"),[])
        self.assertEqual(QG.check_deadline_breakdown({},1,"test"),[])

if __name__=="__main__":
    unittest.main()

"""Home board never bakes in stale notices; live candidate checks run offline."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import pages3 as P

class HomeTenderBoardTests(unittest.TestCase):
    def test_all_seven_languages_initial_markup_contains_no_old_rows(self):
        for lang in ("ko","en","es","fr","ar","vi","id"):
            html=P.deadline_board(lang,{},limit=6,home=True)
            self.assertIn('<ul class="dl" id="home-tender-live"></ul>',html)
            self.assertIn(P.HOME_TENDER_STATUS[lang][0],html)
            self.assertIn("data/feeds/tenders.json",html)
            self.assertIn("noscript",html)
            self.assertNotIn('<li class=',html)
    def test_full_board_has_no_static_rows_and_keeps_filters_and_preparation(self):
        for lang in ("ko","en","es","fr","ar","vi","id"):
            html=P.deadline_board(lang,{},home=False)
            self.assertIn('id="home-tender-live" data-feed="1"',html)
            self.assertIn('class="filters dlf"',html)
            self.assertIn("watch.dataset.act=",html)
            self.assertIn("new MutationObserver",html)
            self.assertNotIn('<li class=',html)

    def test_country_preview_is_scoped_and_limited(self):
        for lang in ("ko","en","es","fr","ar","vi","id"):
            html=P.country_tender_preview(lang,"ET")
            self.assertIn('"iso": "ET"',html)
            self.assertIn('"limit": 2',html)
            self.assertIn('countryTenderSnapshot(j,now,cfg.iso,cfg.limit)',html)
            self.assertNotIn('<li class=',html)
        self.assertIn('"iso": "GB-SCT"',P.country_tender_preview("en","GB-SCT"))
        for lang in ("ko","en","es","fr","ar","vi","id"):
            compact=P.country_tender_compact(lang,"ET")
            self.assertIn('id="ci-t">–</b>',compact)
            self.assertIn('id="ci-deadline-count"',compact)
            self.assertIn('id="ci-t-source"',compact)
            self.assertIn(P.COUNTRY_TENDER_SCOPE_NOTE[lang],compact)
            self.assertIn(P.COUNTRY_TENDER_SCOPE_MISSING[lang],compact)
        with self.assertRaises(ValueError):
            P.country_tender_preview("en","../GB")

    @unittest.skipUnless(shutil.which("node"),"Node.js required")
    def test_fresh_candidate_selection_and_rejection(self):
        script="global.window={};\n"+P.DLJS+"\n"+P.HOME_TENDER_JS+"""
const now=Date.parse("2026-12-16T15:00:00Z");
function row(id, extra={}){return {title:id,iso:"GB",slug:"united-kingdom",url:"https://example.org/"+id,deadline:"2026-12-17",deadline_at:"2026-12-17T12:00:00Z",...extra}}
const items=[row("open"),row("closed",{deadline_at:"2026-12-16T14:00:00Z"}),row("unknown",{deadline_at:"bad"}),row("stale",{stale:true}),row("partial",{verify:"partial"}),row("invalid",{url:"javascript:alert(1)"}),row("badslug",{slug:"../other"}),row("auth",{url:"https://name:secret@example.org/auth"}),row("dateonly",{deadline_at:"2026-12-17"}),row("open")];
const feed={updated:"2026-12-16T14:00Z",count:items.length,items};
const results=[
homeTenderCandidates(feed,now,6).map(r=>[r.x.title,r.i.timed]),
homeTenderCandidates({...feed,updated:"2026-12-14T00:00Z"},now,6),
homeTenderCandidates({...feed,updated:"2026-12-17T00:00Z"},now,6),
homeTenderCandidates({...feed,count:100},now,6),
homeTenderCandidates(feed,now,1).length,
homeTenderCandidates({...feed,items:[],count:0},now,6),
homeTenderCandidates(feed,now,null).length,
homeTenderCandidates({...feed,items:[row("no-country-page",{iso:"BL",slug:""})],count:1},now,null).map(r=>r.x.iso),
homeTenderCandidates({...feed,updated:"2026-02-30T00:00Z"},now,null),
homeTenderCandidates(feed,now,null,"GB").length,
homeTenderCandidates(feed,now,null,"GB-SCT").length,
homeTenderCandidates(feed,now,null,"ET").length
];console.log(JSON.stringify(results));
"""
        out=json.loads(subprocess.check_output(["node","-e",script],text=True))
        self.assertEqual(out[0],[["open",True],["dateonly",False]])
        self.assertEqual(out[1:4],[None,None,None])
        self.assertEqual(out[4:], [1,[],2,["BL"],None,2,0,0])
    @unittest.skipUnless(shutil.which("node"),"Node.js required")
    def test_country_snapshot_count_and_preview_expire_together(self):
        script="global.window={};\n"+P.DLJS+"\n"+P.HOME_TENDER_JS+"""
const now=Date.parse("2026-12-16T15:00:00Z");
function row(id,iso,deadline_at,extra={}){return {title:id,iso,slug:"test",url:"https://example.org/"+id,deadline_at,...extra}}
const items=[row("first","ET","2026-12-16T15:01:00Z"),row("second","ET","2026-12-16T15:02:00Z"),row("third","ET","2026-12-17"),row("fourth","ET","2026-12-18T10:00:00Z"),row("foreign","GB","2026-12-17T00:00:00Z"),row("stale","ET","2026-12-17",{stale:true})];
const j={updated:"2026-12-16T14:00Z",count:items.length,items};
function result(at,iso){const s=countryTenderSnapshot(j,at,iso,2);return s&&[s.total,s.breakdown,s.rows.map(r=>r.x.title)]}
console.log(JSON.stringify([result(now,"ET"),result(now+60000,"ET"),result(now+120000,"ET"),result(now,"GB"),result(now,"GB-SCT"),result(now,"US"),result(now+31*3600000,"ET")]));
"""
        out=json.loads(subprocess.check_output(["node","-e",script],text=True))
        self.assertEqual(out,[
            [4,{"exact":3,"uncertain":1},["first","second"]],
            [3,{"exact":2,"uncertain":1},["second","fourth"]],
            [2,{"exact":1,"uncertain":1},["fourth","third"]],
            [1,{"exact":1,"uncertain":0},["foreign"]],
            None,None,None])

    @unittest.skipUnless(shutil.which("node"),"Node.js required")
    def test_unattributed_country_differs_from_observed_zero(self):
        script="global.window={};\n"+P.DLJS+"\n"+P.HOME_TENDER_JS+"""
const now=Date.parse("2026-12-16T15:00:00Z");
const j={updated:"2026-12-16T14:00Z",count:2,items:[
{title:"expired",iso:"ET",slug:"ethiopia",url:"https://example.org/expired",deadline_at:"2026-12-16T14:00:00Z"},
{title:"other",iso:"GB",slug:"united-kingdom",url:"https://example.org/other",deadline_at:"2026-12-17T00:00:00Z"}]};
console.log(JSON.stringify([countryTenderSnapshot(j,now,"ET",2),countryTenderSnapshot(j,now,"KR",2),countryTenderSnapshot(j,now,"GB-SCT",2)]));
"""
        out=json.loads(subprocess.check_output(["node","-e",script],text=True))
        self.assertEqual(out,[{"total":0,"breakdown":{"exact":0,"uncertain":0},"rows":[]},None,None])

    @unittest.skipUnless(shutil.which("node"),"Node.js required")
    def test_global_snapshot_counts_match_preview_and_kst_day(self):
        script="global.window={};\n"+P.DLJS+"\n"+P.HOME_TENDER_JS+"""
const now=Date.parse("2026-12-16T15:00:00Z");
function row(id,iso,deadline_at,added,extra={}){return {title:id,iso,slug:"test",url:"https://example.org/"+id,deadline_at,added,...extra}}
const items=[
row("near","ET","2026-12-16T15:01:00Z","2026-12-17"),
row("dateonly","ET","2026-12-17","2026-12-17"),
row("later","GB","2026-12-19T15:00:00Z","2026-12-16"),
row("stale","US","2026-12-17T00:00:00Z","2026-12-17",{stale:true})];
const j={updated:"2026-12-16T14:00Z",count:items.length,items};
function result(at){const s=globalTenderSnapshot(j,at,1);return s&&[s.total,s.breakdown,s.countries,s.fresh.length,s.urgent.length,s.rows.map(r=>r.x.title)]}
console.log(JSON.stringify([result(now),result(now+60000),result(now+31*3600000)]));
"""
        out=json.loads(subprocess.check_output(["node","-e",script],text=True))
        self.assertEqual(out,[
            [3,{"exact":2,"uncertain":1},2,2,1,["near"]],
            [2,{"exact":1,"uncertain":1},2,1,0,["dateonly"]],
            None])

if __name__=="__main__":
    unittest.main()

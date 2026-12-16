"""Seven-language deadline counts in generated panels, without fabricated zeros."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import pages3 as P

class DeadlineCountDisplayTests(unittest.TestCase):
    def test_seven_languages_home_and_country_markup(self):
        languages={"ko","en","es","fr","ar","vi","id"}
        self.assertEqual(set(P.DEADLINE_COUNT_LABELS),languages)
        for lang in languages:
            with self.subTest(lang=lang):
                labels=P.DEADLINE_COUNT_LABELS[lang]
                country=P.cty_intel("GB",lang)
                home=P.today_band(lang)
                self.assertIn('id="ci-deadline-count"',country)
                self.assertIn('id="td-deadline-count"',home)
                self.assertIn(labels[0],country)
                self.assertIn(labels[3],country)
                for label in labels[1:3]:
                    self.assertIn(label,country)
                    self.assertIn(label,home)
                preview=P.country_tender_preview(lang,"GB")
                self.assertNotIn('$("ci-t").textContent=d.t.n',country)
                self.assertIn("deadlineCountText(snap.breakdown,snap.total",preview)
                self.assertIn("count.textContent=String(snap.total)",preview)
                self.assertIn("countryTenderSnapshot(j,now,cfg.iso,cfg.limit)",preview)
                self.assertIn('count.textContent="–"',preview)
                self.assertIn("setInterval(update,30000)",preview)
                board=P.deadline_board(lang,{},limit=6,home=True)
                about=P.about_tender_summary(lang)
                self.assertIn('id="td-open">–</b>',home)
                self.assertNotIn('$("td-open").textContent=F(n.open)',home)
                self.assertIn('put("td-open",s?fmt.format(s.total)',board)
                self.assertIn('put("kp-t",s?fmt.format(s.total)',board)
                self.assertIn("deadlineCountText(s.breakdown,s.total",board)
                self.assertIn("globalTenderSnapshot(j,Date.now(),0)",about)
                self.assertIn('id="abt-t">–</b>',about)
                self.assertIn(labels[0],about)

    @unittest.skipUnless(shutil.which("node"),"Node.js required")
    def test_display_valid_and_legacy_or_invalid_counts(self):
        labels=json.dumps(P.DEADLINE_COUNT_LABELS["en"])
        script=P.DEADLINE_COUNT_JS+"""
const labels=LABELS;
console.log(JSON.stringify([
deadlineCountText({exact:692,uncertain:325},1017,labels,"en"),
deadlineCountText({exact:0,uncertain:0},0,labels,"en"),
deadlineCountText(undefined,1017,labels,"en"),
deadlineCountText({exact:692,uncertain:324},1017,labels,"en"),
deadlineCountText({exact:-1,uncertain:2},1,labels,"en"),
deadlineCountText({exact:"1",uncertain:0},1,labels,"en"),
deadlineCountText({exact:1,uncertain:0},null,labels,"en")
]));
""".replace("LABELS",labels)
        out=json.loads(subprocess.check_output(["node","-e",script],text=True))
        self.assertEqual(out[0],"Time and offset specified: 692 · Time or offset uncertain: 325")
        self.assertEqual(out[1],"Time and offset specified: 0 · Time or offset uncertain: 0")
        self.assertEqual(out[2:],[""]*5)

if __name__=="__main__":
    unittest.main()

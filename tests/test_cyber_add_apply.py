import json, os, subprocess, sys, tempfile, unittest

TOOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "cyber_add_apply.py")
OK = {"date": "2026-11-30", "v": "atk", "type": "", "title_ko": "A", "title_en": "A", "desc_ko": "d", "desc_en": "d",
      "note_ko": "n", "note_en": "n", "pts": [[127, 37.5, "s", "s"]], "src": [["a", "https://a.example"], ["b", "https://b.example"]]}


class Apply(unittest.TestCase):
    def run_tool(self, items):
        d = tempfile.mkdtemp(); i, o, r = (os.path.join(d, n) for n in ("in.txt", "out.json", "rep.json"))
        open(i, "w").write("X\n===JSON START===\n" + json.dumps({"items": items}) + "\n===JSON END===\n")
        code = subprocess.run([sys.executable, TOOL, i, o, "--report", r]).returncode
        return code, json.load(open(r)), (json.load(open(o)) if os.path.exists(o) else None)

    def test_pass_and_reject(self):
        bad = dict(OK, title_ko="B", src=[["a", "https://a.example"]])          # attack with a single source
        kor = dict(OK, title_ko="C", title_en="한글")
        code, rep, out = self.run_tool([OK, bad, kor])
        self.assertEqual(code, 0); self.assertEqual(rep["added"], 1); self.assertEqual(len(out["items"]), 1)
        self.assertEqual([x["reason"] for x in rep["items"]][1:], ["atk-needs-2-sources-or-official", "korean-in-en"])

    def test_bad_json(self):
        d = tempfile.mkdtemp(); i = os.path.join(d, "i.txt"); open(i, "w").write("===JSON START===\n{oops\n===JSON END===")
        self.assertEqual(subprocess.run([sys.executable, TOOL, i, os.path.join(d, "o.json"), "--report", os.path.join(d, "r.json")]).returncode, 2)


if __name__ == "__main__":
    unittest.main()

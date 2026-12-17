"""DAPA documented request contract; offline only, no credentials or network."""
import ast
import datetime as dt
from pathlib import Path
import unittest
from urllib.parse import urlencode, urlsplit, parse_qs

ROOT = Path(__file__).resolve().parents[1]

class DapaDateQueryTest(unittest.TestCase):
    def test_documented_date_window(self):
        tree = ast.parse((ROOT / "tools/feed_more.py").read_text(encoding="utf-8"))
        dapa = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "dapa")
        get_list = next(n for n in dapa.body if isinstance(n, ast.FunctionDef) and n.name == "get_list")
        assignment = next(n for n in get_list.body if isinstance(n, ast.Assign)
                          and any(isinstance(t, ast.Name) and t.id == "q" for t in n.targets))
        expr = ast.Expression(assignment.value)
        today = dt.date(2026, 12, 16)
        query = eval(compile(expr, "<query>", "eval"), {"datetime": dt},
                     {"today": today, "key": "fixture-only", "page": 2, "rows": 500})
        parsed = parse_qs(urlsplit("https://example.invalid/?" + urlencode(query)).query)
        self.assertEqual(set(parsed), {"serviceKey", "pageNo", "numOfRows", "bidFrom", "bidTo"})
        self.assertEqual(parsed["bidFrom"], ["20261017"])
        self.assertEqual(parsed["bidTo"], ["20270614"])
        self.assertEqual(parsed["pageNo"], ["2"])
        self.assertEqual(parsed["numOfRows"], ["500"])
        self.assertGreater(parsed["bidTo"][0], today.strftime("%Y%m%d"))

if __name__ == "__main__":
    unittest.main()

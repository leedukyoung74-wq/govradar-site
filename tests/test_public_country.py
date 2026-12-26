"""The build and the overlay must use one and the same rule for what the public country file shows."""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import public_country as pc  # noqa: E402


class PublicCountry(unittest.TestCase):
    def test_build_has_no_second_copy_of_the_rule(self):
        s = (ROOT / "build.py").read_text(encoding="utf-8")
        self.assertEqual(s.count("public_view(d, _open_first)"), 1)
        self.assertIsNone(re.search(r"def _strip\(", s))

    def test_view(self):
        full = {"biz": [{"title": "t", "why": "w", "target": "x", "basis": "b", "fit": "high"}], "history": [1], "guide": {}, "agenda": list("abcde"),
                "projects": list("abc"), "tenders": [{"t": 1}, {"t": 2}, {"t": 3}], "gov": {"notices": [1, 2, 3], "url": "u"},
                "en": {"agenda": list("abcd"), "biz": [{"title": "e", "why": "w"}]}, "i18n": {"es": {"agenda": list("abcd"), "biz": [{"title": "s", "target": "x"}]}}}
        before = json.dumps(full, sort_keys=True); got = pc.public_view(full, open_first=lambda x: -x["t"])
        self.assertEqual(got, {"biz": [{"title": "t"}], "agenda": list("abc"), "projects": list("ab"), "tenders": [{"t": 3}, {"t": 2}], "gov": {"notices": [1, 2], "url": "u"},
                               "en": {"agenda": list("abc"), "biz": [{"title": "e"}]}, "i18n": {"es": {"agenda": list("abc"), "biz": [{"title": "s"}]}}})
        self.assertEqual(json.dumps(full, sort_keys=True), before)      # the full record is not changed
        text = json.dumps(got); self.assertFalse([k for k in pc.MEMBER_ONLY if '"%s"' % k in text])


if __name__ == "__main__":
    unittest.main()

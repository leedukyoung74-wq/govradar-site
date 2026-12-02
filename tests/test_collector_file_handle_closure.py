"""Regression: offline feed collectors close files passed to JSON parsing/writing."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
FILES = ("tools/feed_official.py", "tools/feed_more.py", "tools/feed_tenders.py")


class CollectorFileHandleClosureTests(unittest.TestCase):
    def test_json_load_dump_never_take_inline_unclosed_open(self):
        for relpath in FILES:
            with self.subTest(file=relpath):
                tree = ast.parse((ROOT / relpath).read_text(encoding="utf-8"))
                for node in ast.walk(tree):
                    if not isinstance(node, ast.Call):
                        continue
                    if not (isinstance(node.func, ast.Attribute) and
                            isinstance(node.func.value, ast.Name) and
                            node.func.value.id == "json" and
                            node.func.attr in ("load", "dump")):
                        continue
                    for arg in [*node.args, *[kw.value for kw in node.keywords]]:
                        if (isinstance(arg, ast.Call) and isinstance(arg.func, ast.Name)
                                and arg.func.id == "open"):
                            self.fail(
                                f"{relpath}:{node.lineno}: json.{node.func.attr}("
                                "open(...)) leaks a file descriptor; use with open(...)"
                            )


if __name__ == "__main__":
    unittest.main()

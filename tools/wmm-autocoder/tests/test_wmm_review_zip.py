"""Safe packaging tests with synthetic source directories only."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
import sys
sys.path.insert(0, str(TOOLS))
from build_review_zip import build_archive, ROOT_NAME


class ReviewZipTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.src = self.root / "source"
        self.src.mkdir()
        (self.src / "README_KO.md").write_text("테스트 문서\n", encoding="utf-8")
        (self.src / "tests").mkdir()
        (self.src / "tests" / "sample.py").write_text("VALUE = 1\n", encoding="utf-8")
        items = []
        for name in ("README_KO.md", "tests/sample.py"):
            data = (self.src / name).read_bytes()
            items.append({"path": name, "bytes": len(data),
                          "sha256": hashlib.sha256(data).hexdigest()})
        (self.src / "MANIFEST_SHA256.json").write_text(
            json.dumps({"files": items}, ensure_ascii=False), encoding="utf-8")

    def test_archive_reproducible_and_self_contained(self):
        a, b = self.root / "a.zip", self.root / "b.zip"
        result = build_archive(self.src, a)
        other = build_archive(self.src, b)
        self.assertEqual(a.read_bytes(), b.read_bytes())
        self.assertEqual(result["archive_sha256"], other["archive_sha256"])
        self.assertFalse(result["production_deployed"])
        self.assertEqual(result["manifest_files"], 2)
        with zipfile.ZipFile(a) as z:
            self.assertEqual(z.testzip(), None)
            self.assertEqual(z.namelist(), [ROOT_NAME + "/MANIFEST_SHA256.json",
                                                  ROOT_NAME + "/README_KO.md",
                                                  ROOT_NAME + "/tests/sample.py"])

    def test_modified_file_fails_closed(self):
        (self.src / "tests" / "sample.py").write_text("VALUE = 2\n")
        with self.assertRaisesRegex(ValueError, "MANIFEST_SHA_MISMATCH"):
            build_archive(self.src, self.root / "bad.zip")
        self.assertFalse((self.root / "bad.zip").exists())

    def test_unlisted_file_fails_closed(self):
        (self.src / "injected.cmd").write_text("echo unapproved")
        with self.assertRaisesRegex(ValueError, "MANIFEST_UNLISTED_FILE"):
            build_archive(self.src, self.root / "bad.zip")

    def test_refuses_output_inside_source_root(self):
        with self.assertRaisesRegex(ValueError, "OUTPUT_MUST_BE_OUTSIDE_SOURCE_ROOT"):
            build_archive(self.src, self.src / "installer.zip")


if __name__ == "__main__":
    unittest.main()

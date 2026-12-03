"""Offline manifest checks (hashes detect corruption; no cryptographic signature)."""
import importlib.util
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

FILE=Path(__file__).resolve().parents[1]/'tools/verify_package_integrity.py'
spec=importlib.util.spec_from_file_location('wmm_v04_integrity',FILE)
M=importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


class IntegrityChecks(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.f=self.root/'tools/worker.py'
        self.f.parent.mkdir()
        self.f.write_bytes(b'print(123)\n')
        self.record={'path':'tools/worker.py','bytes':len(self.f.read_bytes()),
                     'sha256':hashlib.sha256(self.f.read_bytes()).hexdigest()}
        self.manifest=self.root/'MANIFEST_SHA256.json'
        self.store([self.record])

    def tearDown(self):
        self.tmp.cleanup()

    def store(self,rows):
        self.manifest.write_text(json.dumps({'files':rows}),encoding='utf-8')

    def test_untouched_contents_match(self):
        result=M.check(self.root)
        self.assertEqual(result['verified_files'],1)
        self.assertFalse(result['publisher_identity_verified'])

    def test_payload_tampering_fails(self):
        self.f.write_bytes(b'print(999)\n')
        with self.assertRaisesRegex(ValueError, 'SHA_MISMATCH'):
            M.check(self.root)

    def test_missing_file_fails(self):
        self.f.unlink()
        with self.assertRaisesRegex(ValueError, 'MISSING_OR_SYMLINK'):
            M.check(self.root)

    def test_bad_manifest_traversal_is_rejected(self):
        self.store([{**self.record,'path':'../outside.py'}])
        with self.assertRaisesRegex(ValueError, 'BAD_PATH'):
            M.check(self.root)

    def test_casefold_duplicate_rejected(self):
        self.store([self.record,{**self.record,'path':'tools/WORKER.py'}])
        with self.assertRaisesRegex(ValueError, 'DUPLICATE_PATH'):
            M.check(self.root)

    def test_unlisted_new_test_module_is_not_trusted(self):
        test = self.root/'tests/test_injected.py'
        test.parent.mkdir()
        test.write_text('print("unexpected code")\n', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'MANIFEST_UNLISTED_FILE'):
            M.check(self.root)

    def test_bytecode_cache_is_ignored(self):
        compiled = self.root/'tools/__pycache__/worker.cpython-313.pyc'
        compiled.parent.mkdir()
        compiled.write_bytes(b'\x00\x00')
        self.assertEqual(M.check(self.root)['verified_files'], 1)

    def test_bad_manifest_size_fails(self):
        self.store([{**self.record,'bytes':8}])
        with self.assertRaisesRegex(ValueError, 'SIZE_MISMATCH'):
            M.check(self.root)


if __name__=='__main__': unittest.main()

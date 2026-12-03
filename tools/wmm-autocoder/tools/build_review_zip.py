#!/usr/bin/env python3
"""Build a deterministic, manifest-verified WMM AutoCoder review ZIP.

NO deployment, no network, no model installation, no Windows auto-start.
This script checks file bytes before packaging and checks the resulting ZIP.
It does not prove publisher identity or the integrity of a downloaded ZIP.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import os
import tempfile
import zipfile

from verify_package_integrity import check

ROOT_NAME = "WMM_LOCAL_AI_AUTOCODER"
FIXED_DATE = (2020, 1, 1, 0, 0, 0)
MAX_ARCHIVE_BYTES = 10_000_000


def build_archive(root: Path, destination: Path) -> dict:
    root = root.resolve(strict=True)
    # Normalize Windows junctions, casing and symlinked parent directories.
    destination = destination.resolve(strict=False)
    if destination.is_relative_to(root):
        raise ValueError("OUTPUT_MUST_BE_OUTSIDE_SOURCE_ROOT")
    check(root)
    manifest = json.loads((root / "MANIFEST_SHA256.json").read_text("utf-8"))
    records = {item["path"]: item for item in manifest["files"]}
    all_names = sorted(["MANIFEST_SHA256.json", *records])
    destination.parent.mkdir(parents=True, exist_ok=True)

    # Write into the destination directory, then atomically replace the target.
    fd, partial = tempfile.mkstemp(prefix=".wmm-archive-", suffix=".zip", dir=destination.parent)
    os.close(fd)
    partial_path = Path(partial)
    try:
        with zipfile.ZipFile(partial_path, "w", compression=zipfile.ZIP_DEFLATED,
                             compresslevel=9, allowZip64=False) as archive:
            for name in all_names:
                rel = PurePosixPath(name)
                if rel.is_absolute() or ".." in rel.parts or "\\" in name:
                    raise ValueError("UNSAFE_ARCHIVE_PATH")
                source = root.joinpath(*rel.parts)
                if source.is_symlink() or not source.is_file():
                    raise ValueError("SOURCE_FILE_CHANGED")
                data = source.read_bytes()
                if name in records:
                    expected = records[name]
                    if (len(data) != expected["bytes"] or
                            hashlib.sha256(data).hexdigest() != expected["sha256"]):
                        raise ValueError("SOURCE_CHANGED_DURING_PACKAGING")
                info = zipfile.ZipInfo(ROOT_NAME + "/" + name, FIXED_DATE)
                info.compress_type = zipfile.ZIP_DEFLATED
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                archive.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
        if partial_path.stat().st_size > MAX_ARCHIVE_BYTES:
            raise ValueError("REVIEW_ARCHIVE_TOO_LARGE")
        # CRC and bytes are checked before returning an archive advertised as valid.
        with zipfile.ZipFile(partial_path) as archive:
            if archive.testzip() is not None:
                raise ValueError("ZIP_CRC_FAILURE")
            expected_names = [ROOT_NAME + "/" + name for name in all_names]
            if archive.namelist() != expected_names:
                raise ValueError("ZIP_UNEXPECTED_ENTRIES")
            for name, entry in records.items():
                data = archive.read(ROOT_NAME + "/" + name)
                if len(data) != entry["bytes"] or hashlib.sha256(data).hexdigest() != entry["sha256"]:
                    raise ValueError("ZIP_MANIFEST_MISMATCH")
        os.replace(partial_path, destination)
    finally:
        partial_path.unlink(missing_ok=True)
    return {"status": "REVIEW_ZIP_BUILT_NO_DEPLOY", "archive": str(destination),
            "archive_sha256": hashlib.sha256(destination.read_bytes()).hexdigest(),
            "archive_bytes": destination.stat().st_size,
            "manifest_files": len(records), "total_files": len(all_names),
            "publisher_identity_verified": False, "windows_ollama_verified": False,
            "production_deployed": False}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(build_archive(args.source, args.output), ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

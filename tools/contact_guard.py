#!/usr/bin/env python3
"""게시 직전 안전장치: 옛 공개 연락처가 어느 경로로든 다시 들어오면 새 연락처로 바꾼다.
2026-11-29 대표 지시 — 공개 연락처는 Gmail 하나. 사용: contact_guard.py cf/public"""
import os, sys

OLD = "73036396" + "@" + "naver.com"
NEW = "leedukyoung74" + "@" + "gmail.com"
EXT = (".html", ".js", ".json", ".txt", ".xml", ".md", ".css")


def main(root):
    n = 0
    for d, _, fs in os.walk(root):
        for f in fs:
            if not f.endswith(EXT):
                continue
            p = os.path.join(d, f)
            try:
                s = open(p, encoding="utf-8").read()
            except (UnicodeDecodeError, OSError):
                continue
            if OLD in s:
                open(p, "w", encoding="utf-8").write(s.replace(OLD, NEW)); n += 1
    print(f"contact_guard: {n} files fixed")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "cf/public")

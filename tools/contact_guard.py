#!/usr/bin/env python3
"""게시 직전 안전장치: 옛 공개 연락처가 어느 경로로든 다시 들어오면 새 연락처로 바꾼다.
2026-11-29 대표 지시 — 공개 연락처는 Gmail 하나. 사용: contact_guard.py cf/public"""
import os, re, sys

OLD = "73036396" + "@" + "naver.com"
NEW = "leedukyoung74" + "@" + "gmail.com"
EXT = (".html", ".js", ".json", ".txt", ".xml", ".md", ".css")


IMG = re.compile(r'(<img\b(?=[^>]*\bsrc="https://(?:thumb|upload|commons)\.wikimedia\.org/)(?![^>]*\bonerror=)[^>]*?)(/?>)')
# 외부(위키미디어) 사진이 막히거나 늦으면 깨진 그림 대신 사진 칸을 숨긴다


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
            t = s.replace(OLD, NEW)
            if f.endswith(".html"):
                t = IMG.sub(lambda m: m.group(1) + ' onerror="var f=this.closest(\'figure\')||this;f.style.display=\'none\'"' + m.group(2), t)
            if t != s:
                open(p, "w", encoding="utf-8").write(t); n += 1
    print(f"contact_guard: {n} files fixed")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "cf/public")

#!/usr/bin/env python3
"""외국어 화면에 남은 한국어 조각(나라 페이지의 예산·기관·행사 이름 등)을 영어로 바꾼다.
번역표: src/ko_leak_en.tsv (한국어<TAB>영어). <html lang> 이 ko 가 아닌 페이지의 본문 글자만 바꾸고 스크립트·스타일은 건드리지 않는다.
사용: python3 tools/ko_leak_fix.py cf/public [--check]  — --check 는 바꾸지 않고 남은 한국어 페이지 수만 센다."""
import html, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPLIT = re.compile(r"(<script\b.*?</script>|<style\b.*?</style>|<[^>]+>)", re.S | re.I)
HANGUL = re.compile(r"[가-힣]")


def load():
    pairs = []
    for line in open(os.path.join(ROOT, "src", "ko_leak_en.tsv"), encoding="utf-8"):
        line = line.rstrip("\n")
        if "\t" not in line:
            continue
        ko, en = line.split("\t", 1)
        if ko and en:
            pairs.append((ko, en))
    out = []
    for ko, en in sorted(pairs, key=lambda p: -len(p[0])):
        out.append((ko, en))
        e = html.escape(ko, quote=True)
        if e != ko:
            out.append((e, html.escape(en, quote=False)))
    return out


def fix(text, pairs):
    parts = SPLIT.split(text)
    for i in range(0, len(parts), 2):
        t = parts[i]
        if not HANGUL.search(t):
            continue
        for ko, en in pairs:
            if ko in t:
                t = t.replace(ko, en)
        parts[i] = t
    return "".join(parts)


def main(root, check=False):
    pairs = load()
    n = left = 0
    for d, _, fs in os.walk(root):
        for f in fs:
            if not f.endswith(".html"):
                continue
            p = os.path.join(d, f)
            s = open(p, encoding="utf-8").read()
            m = re.search(r'<html[^>]*\blang="([a-zA-Z-]+)"', s)
            if not m or m.group(1).lower().startswith("ko"):
                continue
            t = fix(s, pairs)
            if t != s:
                n += 1
                if not check:
                    open(p, "w", encoding="utf-8").write(t)
            body = "".join(SPLIT.split(t)[0::2])
            if len(HANGUL.findall(body)) > 40:
                left += 1
    print(f"ko_leak_fix: {n} pages fixed, {left} foreign pages still with notable Korean")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else "cf/public", "--check" in sys.argv)

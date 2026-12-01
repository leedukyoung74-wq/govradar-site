#!/usr/bin/env python3
"""Cloudflare Web Analytics 수집 코드를 게시 직전 모든 HTML 에 정확히 한 번 넣는다 (2026-12-01 대표 지시).
- 페이지를 만든 생성기(build.py·welcome·live·start·signals·buyers·widget 등)와 상관없이 마지막 단계에서 보장한다.
- 예전 수집 코드(다른 토큰·형식 포함)는 모두 지우고 아래 공식 코드 하나로 바꾼다.
- 페이지 안에 CSP 메타 태그가 있으면 수집 스크립트·전송 주소만 허용 목록에 더한다(다른 정책은 그대로).
비용 0원(Cloudflare 무료). 사용: python3 tools/cf_beacon.py cf/public"""
import os, re, sys

TOKEN = "57b3c9c0155f448bb4697880e474765e"
SNIP = ("<!-- Cloudflare Web Analytics -->"
        "<script type='module' src='https://static.cloudflareinsights.com/beacon.min.js' "
        "data-cf-beacon='{\"token\":\"" + TOKEN + "\"}'></script>"
        "<!-- End Cloudflare Web Analytics -->")
OLD = [re.compile(r"<!--\s*Cloudflare Web Analytics\s*-->", re.I),
       re.compile(r"<!--\s*End Cloudflare Web Analytics\s*-->", re.I),
       re.compile(r"<script\b[^>]*cloudflareinsights\.com/beacon[^>]*>\s*</script>", re.I)]
CSP = re.compile(r'(<meta[^>]+http-equiv=["\']Content-Security-Policy["\'][^>]+content=")([^"]*)(")', re.I)


def _csp(policy):
    parts = [p.strip() for p in policy.split(";") if p.strip()]
    def add(name, src):
        for i, p in enumerate(parts):
            if p.split()[0].lower() == name:
                toks = [t for t in p.split()[1:] if t != "'none'"]
                if src not in toks:
                    toks.append(src)
                parts[i] = " ".join([name] + toks)
                return
        parts.append(f"{name} {src}")
    add("script-src", "https://static.cloudflareinsights.com")
    add("connect-src", "https://cloudflareinsights.com")
    return "; ".join(parts)


def fix(s):
    for r in OLD:
        s = r.sub("", s)
    s = CSP.sub(lambda m: m.group(1) + _csp(m.group(2)) + m.group(3), s)
    i = s.lower().find("</head>")
    if i < 0:
        m = re.search(r"<body\b", s, re.I)
        if not m:
            return s  # HTML 조각(템플릿 일부)은 건드리지 않음
        i = m.start()
    return s[:i] + SNIP + s[i:]


def main(root):
    n = changed = 0
    for d, _, fs in os.walk(root):
        for f in fs:
            if not f.endswith(".html"):
                continue
            p = os.path.join(d, f)
            s = open(p, encoding="utf-8", errors="surrogateescape").read()
            t = fix(s)
            n += 1
            if t != s:
                open(p, "w", encoding="utf-8", errors="surrogateescape").write(t)
                changed += 1
    print(f"cf_beacon: {n} pages checked, {changed} updated")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "cf/public")

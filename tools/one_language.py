#!/usr/bin/env python3
"""Keep every page in the visitor's language (live PR #562 and #563, CEO approval 2026-12-25). Runs on the finished publish folder.

    python3 tools/one_language.py cf/public

1. src/wmm-lang.js is copied to /assets/ and loaded by every public page.
2. On /xx/ pages, links that fell back to an English page go to the same page in the visitor's language, when it exists.
3. A page that only forwarded the visitor to the English edition shows that edition at its own address instead (noindex, canonical unchanged).
Running it twice changes nothing."""
import hashlib, os, re, shutil, sys
LANGS = ("ko", "en", "es", "fr", "ar", "vi", "id")
ASSET = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "wmm-lang.js")
SKIP = re.compile(r"^(404\.html|owner/|pay/|playground/|quality/|review/|widget/)")          # error page, staff pages, payment, playground, embedded widget
STUB = re.compile(r'http-equiv="refresh" content="0;url=/en/([^"?#]*)"')
LOAD = re.compile(r'<script defer src="/assets/wmm-lang\.js(?:\?v=\w+)?"></script>\n?')
FELL_BACK = re.compile(r'href="(/signals/en/|/alerts/en/|/en/legal/privacy/|/hazards/\?l=en)(#[^"]*)?"')


def read(p):
    with open(p, encoding="utf-8", newline="") as f: return f.read()


def write(p, s):
    with open(p, "w", encoding="utf-8", newline="") as f: f.write(s)


def language(rel):
    return next((x for x in rel.split("/")[:-1] if x in LANGS), "")


class Site:
    def __init__(self, root): self.root, self.ids = root, {}

    def has(self, url, mark=""):
        """True when this address, and the place on the page if one is named, really exists."""
        path = url.split("?")[0].strip("/"); p = os.path.join(self.root, *path.split("/"), "index.html") if path else os.path.join(self.root, "index.html")
        if p not in self.ids:
            s = read(p) if os.path.isfile(p) else None
            self.ids[p] = None if s is None else {"*"} if 'http-equiv="refresh"' in s else set(re.findall(r'\bid="([^"]+)"', s))      # "*": a page that forwards passes the place on
        return self.ids[p] is not None and (not mark or "*" in self.ids[p] or mark.lstrip("#") in self.ids[p])


def own_links(html, lang, site):
    def one(m):
        new = "/hazards/?l=" + lang if "?l=en" in m[1] else m[1].replace("/en/", "/%s/" % lang)
        return 'href="%s%s"' % (new, m[2] or "") if site.has(new, m[2] or "") else m[0]
    return re.sub(r"<[a-zA-Z][^<>]*>", lambda t: t[0] if re.search(r"\shreflang=", t[0]) else FELL_BACK.sub(one, t[0]), html)      # a language choice keeps its language


def own_edition(english, page, lang, site):
    """The English edition of `page`, shown at the address of `lang`."""
    s = re.sub(r'<html lang="en" dir="ltr"', '<html lang="%s" dir="%s"' % (lang, "rtl" if lang == "ar" else "ltr"), english, count=1)
    s, had = re.subn(r'<meta\s+name="robots"[^>]*>', '<meta name="robots" content="noindex">', s, count=1, flags=re.I)      # the English page may say index: this copy at another address never does
    if not had: s = s.replace("<head>", '<head><meta name="robots" content="noindex">', 1)
    def one(m):
        url = m[2]
        if url.startswith("/feeds/") or re.search(r"\shreflang=", m[0]): return m[0]      # a language choice keeps its language
        new = url.replace("/en/", "/%s/" % lang, 1) if "/en/" in url else url
        new = re.sub(r"\?(l|lang)=en\b", r"?\1=" + lang, new); to, _, mark = new.partition("#")
        if new == url or not site.has(to) or mark and not site.has(to, mark) and site.has(url.partition("#")[0], mark): return m[0]      # the place exists only on the English page. A place on neither page is made by script
        return m[1] + new + m[3]
    s = re.sub(r'(<a\b[^>]*?\bhref=")([^"]*)("[^>]*>)', one, s)
    s = s.replace('<span class="lcode">EN</span>', '<span class="lcode">%s</span>' % lang.upper())
    s = re.sub(r'(<option value="[^"]*" data-l="en") selected>', r"\1>", s)
    return re.sub(r'(<option value="[^"]*" data-l="%s") >' % lang, r"\1 selected>", s)


def run(root, asset=ASSET):
    os.makedirs(os.path.join(root, "assets"), exist_ok=True); shutil.copyfile(asset, os.path.join(root, "assets", "wmm-lang.js"))
    tag = '<script defer src="/assets/wmm-lang.js?v=%s"></script>\n' % hashlib.sha256(read(asset).encode("utf-8")).hexdigest()[:8]
    site, done, english, count = Site(root), {}, {}, {"pages": 0, "links": 0, "editions": 0, "forwards": 0}
    pages = [os.path.relpath(os.path.join(d, f), root).replace(os.sep, "/") for d, _, fs in os.walk(root) for f in fs if f.endswith(".html")]
    for rel in sorted(p for p in pages if not SKIP.match(p)):
        old = s = read(os.path.join(root, rel)); lang = language(rel); stub = STUB.search(s)
        if "<html" not in s and "<!doctype" not in s[:200].lower(): continue      # a piece another page loads, not a page
        if not stub and 'http-equiv="refresh"' in s: count["forwards"] += 1; continue      # /signals/es/ and the like: no translation yet, so it still forwards (tools/signals_i18n.py)
        if stub:
            if lang in ("", "en"): continue
            src = os.path.join(root, "en", *stub[1].strip("/").split("/"), "index.html") if stub[1].strip("/") else os.path.join(root, "en", "index.html")
            if not os.path.isfile(src): raise SystemExit("one_language: %s forwards to a page that does not exist: /en/%s" % (rel, stub[1]))
            s = own_edition(english.setdefault(src, LOAD.sub("", read(src))), stub[1], lang, site); count["editions"] += 1
        elif lang not in ("", "en"): s = own_links(s, lang, site)
        count["links"] += s != old and not stub
        s = LOAD.sub("", s)
        a, end, b = s.rpartition("</body>"); s = a + tag + end + b if end else s + tag; count["pages"] += 1
        if s != old: done[rel] = s
    for rel, s in done.items(): write(os.path.join(root, rel), s)
    print("one_language", count); return count


if __name__ == "__main__": run(sys.argv[1] if len(sys.argv) > 1 else "cf/public")

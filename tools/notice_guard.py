"""Check every published notice against its publisher's record: amount, currency, deadline, title, amendment, cancellation.

    python tools/notice_guard.py FEEDS_DIR --report OUT.json [--previous OLD_tenders.json] [--seconds N] [--apply]

Read only unless --apply. No AI, no keys. verify_samples.py looks at 22 notices; this looks at all of them, in bulk where the
publisher allows it (TED, World Bank, Contracts Finder) and by rotation where it asks for a slow pace (Find a Tender).
The official values are read here again with separate code on purpose: a mistake in a collector must not repeat itself in the check.

Verdict per notice
  OK       every value the publisher gives is the same as ours
  FIXED    same notice, newer official value: ours is replaced and the change is written to the report (before and after)
  REMOVED  the publisher closed, cancelled, awarded or replaced it, or its deadline has passed
  HELD     not safe to show or to correct by itself (unknown currency, amount five times larger or smaller, notice id differs)
  UNREAD   the publisher's record could not be read now. Never counted as OK.
"""
import argparse
import collections
import datetime
import json
import os
import pathlib
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

UTC = datetime.timezone.utc
AGENT = {"User-Agent": "GOV RADAR notice guard (https://radar.wmm-hoa.com)"}
CURRENCY = set("AED ALL AMD AOA ARS AUD AZN BAM BDT BGN BHD BRL BWP BYN CAD CDF CHF CLP CNY COP CRC CZK DKK DOP DZD EGP ETB EUR GBP GEL GHS GNF GTQ HNL "
               "HUF IDR ILS INR IQD ISK JOD JPY KES KGS KHR KRW KWD KZT LAK LBP LKR MAD MDL MGA MKD MMK MNT MRU MUR MWK MXN MYR MZN NAD NGN NIO NOK NPR NZD OMR "
               "PAB PEN PGK PHP PKR PLN PYG QAR RON RSD RUB RWF SAR SCR SEK SGD SLE SOS SSP THB TJS TND TOP TRY TTD TWD TZS UAH UGX USD UYU UZS VND VUV WST XAF XCD "
               "XOF XPF YER ZAR ZMW".split())
JUMP = 5


# ---- reading -------------------------------------------------------------------------------------------------------------
def http(url, body=None, timeout=60):
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(),
                                 headers=dict(AGENT, **({"Content-Type": "application/json"} if body is not None else {})))
    import source_host_guard as host             # the same World Bank cooldown every other daily collector honours
    host.before_request(url)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r: return json.loads(r.read(60_000_000))
    except urllib.error.HTTPError as ex:
        host.observe_http_error(url, ex); raise


def moment(raw):
    """-> (instant, has a clock time). A date alone counts as the end of that day in the last time zone."""
    raw = str(raw or "").strip().replace("Z", "+00:00")
    try:
        if re.match(r"\d{4}-\d\d-\d\dT\d\d:\d\d", raw):
            d = datetime.datetime.fromisoformat(raw)
            if d.tzinfo: return d.astimezone(UTC), True
            raw = raw[:10]
        day = datetime.date.fromisoformat(raw[:10])
        return datetime.datetime(day.year, day.month, day.day, 23, 59, 59, tzinfo=datetime.timezone(datetime.timedelta(hours=-12))).astimezone(UTC), False
    except ValueError:
        return None, False


def number(v):
    if v in (None, "") or isinstance(v, bool): return None
    try: n = float(v)
    except (TypeError, ValueError): return None
    return n if n == n and abs(n) != float("inf") else None


def record(title, deadline, amount, currency, status, why=""):
    return {"title": title or "", "deadline_at": deadline or "", "amount": number(amount), "currency": currency or "", "status": status, "why": why}


def ocds(rel):
    t = rel.get("tender") or {}; v = t.get("value") or {}; amount = v.get("amount") if v.get("amount") is not None else v.get("amountGross")
    st = str(t.get("status") or "").lower(); tag = rel.get("tag") or []; tag = [tag] if isinstance(tag, str) else tag
    gone = st in ("cancelled", "withdrawn", "unsuccessful", "complete") or any(x in ("award", "contract", "tenderCancellation") for x in tag)
    return record(t.get("title"), (t.get("tenderPeriod") or {}).get("endDate"), amount, v.get("currency"), "GONE" if gone else "OPEN" if st == "active" else "UNKNOWN", st or ",".join(tag))


def newest(releases):
    """{ocid: newest release}. By publication time, then by the number at the end of the release id."""
    out = {}
    for r in releases:
        d = moment(r.get("date"))[0] or datetime.datetime.min.replace(tzinfo=UTC); m = re.search(r"-(\d+)$", str(r.get("id") or "")); key = (d, int(m.group(1)) if m else 0)
        if r.get("ocid") and (r["ocid"] not in out or key > out[r["ocid"]][0]): out[r["ocid"]] = (key, r)
    return {k: v[1] for k, v in out.items()}


def contracts_finder(items, get, until, today):
    url = "https://www.contractsfinder.service.gov.uk/Published/Notices/OCDS/Search?" + urllib.parse.urlencode(
        {"publishedFrom": (today - datetime.timedelta(days=35)).isoformat() + "T00:00:00", "stages": "tender", "limit": 100})
    rel, seen = [], set()
    while url and url not in seen and len(seen) < 12 and time.monotonic() < until:
        if urllib.parse.urlsplit(url).hostname != "www.contractsfinder.service.gov.uk": break
        seen.add(url); j = get(url); rel += j.get("releases") or []; nxt = (j.get("links") or {}).get("next"); url = urllib.parse.urljoin(url, nxt) if nxt else None
    new = newest(rel); return {x["sid"]: ocds(new[x["sid"]]) for x in items if x["sid"] in new}


def find_a_tender(items, get, until, today, pace=10.5):
    out = {}
    for k, x in enumerate(items):
        if time.monotonic() + pace > until: break
        if k: time.sleep(pace)                        # the service asks for at most 12 requests in 2 minutes
        try: j = get("https://www.find-tender.service.gov.uk/api/1.0/ocdsRecordPackages/" + urllib.parse.quote(x["sid"]))
        except urllib.error.HTTPError as ex:
            if ex.code == 429: break
            continue
        except (OSError, ValueError): continue
        rec = (j.get("records") or [{}])[0]; rel = rec.get("compiledRelease") or {}
        if rel.get("ocid") == x["sid"]: out[x["sid"]] = ocds(rel)
    return out


def ted(items, get, until, today):
    api = "https://api.ted.europa.eu/v3/notices/search"; out, proc = {}, {}
    fields = ["publication-number", "notice-title", "deadline-receipt-tender-date-lot", "deadline-receipt-tender-time-lot", "estimated-value-proc", "estimated-value-cur-proc",
              "notice-type", "publication-date", "procedure-identifier", "change-notice-version-identifier", "change-reason-code", "identifier-lot", "winner-selection-status"]

    def ask(query):
        page, got = 1, []
        while time.monotonic() < until:
            n = get(api, {"query": query, "fields": fields, "limit": 250, "page": page}).get("notices") or []; got += n
            if len(n) < 250: return got
            page += 1
        raise TimeoutError("TED")

    def closing(n):
        """Earliest lot deadline, as TED writes it: dates and times in two parallel lists."""
        days, hours = n.get("deadline-receipt-tender-date-lot") or [], n.get("deadline-receipt-tender-time-lot") or []; best = None
        for i, d in enumerate(days):
            h = str(hours[i]) if i < len(hours) else ""; zone = re.search(r"(Z|[+-]\d\d:\d\d)$", h) or re.search(r"(Z|[+-]\d\d:\d\d)$", str(d)[10:]); clock = re.match(r"\d\d:\d\d(:\d\d)?", h)
            raw = f"{str(d)[:10]}T{clock.group(0)}{zone.group(1)}" if clock and zone else str(d)[:10]; at = moment(raw)[0]
            if at and (best is None or at < best[0]): best = (at, raw)
        return best[1] if best else ""

    def name(n):
        t = n.get("notice-title"); t = t.get("eng") or next(iter(t.values()), "") if isinstance(t, dict) else t; t = t[0] if isinstance(t, list) and t else t
        return re.sub(r"^[^–]{2,60}–\s*", "", str(t or ""), count=1)
    ids = [x["sid"] for x in items if re.fullmatch(r"\d{1,8}-\d{4}", x["sid"])]; lots = {}
    seen = lambda n: record(name(n), closing(n), n.get("estimated-value-proc"), n.get("estimated-value-cur-proc"), "OPEN", n.get("notice-type") or "")
    for i in range(0, len(ids), 150):
        for n in ask("publication-number IN (" + " ".join(ids[i:i + 150]) + ")"):
            p = n["publication-number"]; out[p] = seen(n); lots[p] = set(n.get("identifier-lot") or [])
            if n.get("procedure-identifier"): proc.setdefault(n["procedure-identifier"], []).append(p)
    # TED never edits a notice. A correction, a cancellation or a result is a later notice of the same procedure.
    keys = list(proc); rank = lambda p: (int(p[-4:]), int(p[:-5]))
    for i in range(0, len(keys), 80):
        later = collections.defaultdict(list)
        for n in ask("procedure-identifier IN (" + " ".join(keys[i:i + 80]) + ")"): later[n.get("procedure-identifier")].append(n)
        for k in keys[i:i + 80]:
            for p in proc[k]:
                after = sorted((n for n in later[k] if rank(n["publication-number"]) > rank(p)), key=lambda n: rank(n["publication-number"])); out[p]["later_checked"] = True
                change = [n for n in after if str(n.get("notice-type")).startswith("cn") and n.get("change-notice-version-identifier")]; done = [n for n in after if str(n.get("notice-type")).startswith("can")]
                # A result counts for a lot only when the notice names that lot. A second result or a correction for the same lot adds nothing.
                ended, plain = set(), bool(done)
                for n in done:
                    L, S = n.get("identifier-lot") or [], n.get("winner-selection-status") or []; over = [st in ("clos-nw", "selec-w") for st in S]; plain = plain and bool(S) and all(over)
                    if len(L) == len(S): ended.update(l for l, o in zip(L, over) if o)
                if done and (lots[p] <= ended if lots[p] else plain): out[p].update(status="GONE", why="result of every lot published " + done[-1]["publication-number"])
                elif change and "cancel" in str(change[-1].get("change-reason-code")): out[p].update(status="GONE", why="cancelled by " + change[-1]["publication-number"])
                elif change: out[p] = dict(seen(change[-1]), later_checked=True, now_as=change[-1]["publication-number"], now_url="https://ted.europa.eu/en/notice/-/detail/" + change[-1]["publication-number"])
    return out


def world_bank(items, get, until, today):
    want, out = {x["sid"] for x in items}, {}
    for start in range(0, 6000, 500):
        if time.monotonic() > until or want <= set(out): break
        rows = get("https://search.worldbank.org/api/v2/procnotices?" + urllib.parse.urlencode({"format": "json", "rows": 500, "os": start, "srt": "submission_date", "order": "desc"})).get("procnotices") or []
        if not rows: break
        for r in rows:
            if r.get("id") in want:
                st = str(r.get("notice_status") or "").lower(); kind = str(r.get("notice_type") or "").lower(); gone = st in ("cancelled", "canceled", "withdrawn") or "award" in kind or "cancel" in kind
                day = r.get("submission_deadline_date") or r.get("submission_date"); day = str(day or "")
                m = re.match(r"(\d{4})-(\d\d)-(\d\d)", day) or None; day = m.group(0) if m else ""
                out[r["id"]] = record(re.sub(r"\s+", " ", str(r.get("bid_description") or r.get("project_name") or "")).strip(), r.get("submission_deadline_date") and day, r.get("bid_estimate_amount"), r.get("bid_currency_code"), "GONE" if gone else "OPEN" if st == "published" else "UNKNOWN", st)
    return out


PROZORRO_CLOSED = {"cancelled", "unsuccessful", "complete", "active.auction", "active.qualification", "active.awarded", "active.pre-qualification", "active.pre-qualification.stand-still",
                   "active.qualification.stand-still", "active.stage2.pending", "active.stage2.waiting"}      # bidding is over in each of these; anything else is not a reason to remove


def prozorro(items, get, until, today):
    out = {}
    for x in items:
        if time.monotonic() > until: break
        if not re.fullmatch(r"[0-9a-f]{32}", str(x.get("pid") or "")): continue
        try: t = get("https://public-api.prozorro.gov.ua/api/2.5/tenders/" + x["pid"]).get("data") or {}
        except (OSError, ValueError): continue
        if t.get("tenderID") != x["sid"]: continue
        v = t.get("value") or {}; st = t.get("status") or ""
        out[x["sid"]] = record(t.get("title_en") or t.get("title"), (t.get("tenderPeriod") or {}).get("endDate"), v.get("amount"), v.get("currency"), "OPEN" if st == "active.tendering" else "GONE" if st in PROZORRO_CLOSED else "UNKNOWN", st or "no status")
        time.sleep(.15)
    return out


SOURCES = {"UK Contracts Finder": contracts_finder, "EU TED": ted, "World Bank": world_bank, "Prozorro (Ukraine)": prozorro, "UK Find a Tender": find_a_tender}      # slowest last: it uses whatever time is left


# ---- judging -------------------------------------------------------------------------------------------------------------
def same_text(a, b):
    """Ours is cut at 220 characters, so the whole of ours is compared; a difference anywhere in it counts."""
    f = lambda s: re.sub(r"\W+", " ", str(s or "").lower()).strip(); a, b = str(a or ""), str(b or ""); x, y = f(a), f(b)
    if x == y: return True
    (short, raw), (long, _) = sorted(((x, a), (y, b)), key=lambda p: len(p[0]))
    return bool(len(raw) >= 215 and short and long.startswith(short))      # only a title that was cut may be a beginning of the other


def judge(x, off, now, before=None):
    """-> (verdict, reasons, {field: [ours, official]})"""
    ours, cur = number(x.get("est")), x.get("cur") or ""; close, timed = moment(x.get("deadline_at") or x.get("deadline"))
    if close is None: return "HELD", ["deadline unreadable"], {}
    later = moment((off or {}).get("deadline_at"))[0] if (off or {}).get("status") == "OPEN" else None
    if close <= now and not (later and later > now): return "REMOVED", ["deadline passed"], {}      # an official extension keeps the notice: the new deadline is written below
    if str(x.get("deadline") or "")[:10] != str(x.get("deadline_at") or x.get("deadline"))[:10]: return "HELD", ["two different deadlines in one notice"], {}
    if x.get("est") not in (None, "") and (ours is None or ours <= 0): return "HELD", ["amount unreadable"], {}
    if ours and cur not in CURRENCY and not (off or {}).get("now_as"): return "HELD", ["currency unknown: " + (cur or "none")], {}
    was = number((before or {}).get("est"))
    if ours and was and (before or {}).get("cur") == cur and (not off or off["status"] not in ("OPEN", "GONE")) and (ours / was >= JUMP or was / ours >= JUMP): return "HELD", ["amount changed %gx since the last publication, official record not read" % round(ours / was, 3)], {}
    if not off: return "UNREAD", ["no official record read"], {}
    if off["status"] == "GONE": return "REMOVED", ["publisher: " + off["why"]], {}
    if off["status"] != "OPEN": return "UNREAD", ["publisher status unknown: " + off["why"]], {}
    end, exact = moment(off["deadline_at"]); diff = {}
    if off["amount"] is not None and off["amount"] < 0: return "HELD", ["official amount is negative"], {"est": [x.get("est") or "", str(off["amount"])]}
    if end is None and not off.get("now_as"): return "UNREAD", ["the official record gives no deadline to compare"], {}
    if end is not None:
        if end <= now: return "REMOVED", ["official deadline passed"], {"deadline_at": [x.get("deadline_at"), off["deadline_at"]]}
        if (timed and exact and end != close) or (not (timed and exact) and off["deadline_at"][:10] != str(x.get("deadline_at") or x.get("deadline"))[:10]): diff["deadline_at"] = [x.get("deadline_at"), off["deadline_at"]]
    if off.get("now_as"):
        # The publisher itself replaced this notice: every value comes from the newer one, however far it is from ours.
        if off["amount"] and off["currency"] not in CURRENCY: return "HELD", ["official currency unknown: " + (off["currency"] or "none")], diff
        new = {"sid": off["now_as"], "url": off["now_url"], "title": off["title"][:220], "deadline_at": off["deadline_at"], "est": str(round(off["amount"])) if off["amount"] else "", "cur": off["currency"] if off["amount"] else ""}
        if end is None or not off["title"]: return "HELD", ["replaced by %s, which has no deadline or title" % off["now_as"]], diff
        return "FIXED", ["replaced by " + off["now_as"]], {k: [x.get(k), v] for k, v in new.items() if x.get(k) != v and not (k == "deadline_at" and "deadline_at" not in diff) and not (k == "title" and same_text(x.get(k), v))}
    if off["title"] and not same_text(x.get("title"), off["title"]): diff["title"] = [x.get("title"), off["title"][:220]]
    if off["amount"]:
        if off["currency"] not in CURRENCY: return "HELD", ["official currency unknown: " + (off["currency"] or "none")], diff
        if ours and cur != off["currency"]: return "HELD", ["currency differs"], dict(diff, cur=[cur, off["currency"]], est=[x.get("est"), str(round(off["amount"]))])
        if ours != round(off["amount"]) and x.get("est") != str(round(off["amount"])):
            diff["est"] = [x.get("est") or "", str(round(off["amount"]))]
            if ours and (ours / off["amount"] >= JUMP or off["amount"] / ours >= JUMP): return "HELD", ["amount differs %gx" % round(ours / off["amount"], 3)], diff
            if not ours: diff["cur"] = [cur, off["currency"]]
    elif ours: return "HELD", ["we show an amount the publisher does not give"], dict(diff, est=[x.get("est"), ""])
    return ("FIXED", sorted(diff), diff) if diff else ("OK", [], {})


def order(x, state):
    """Unverified longest first, then what closes soonest."""
    return (state.get(x["source"] + "|" + x["sid"], ""), str(x.get("deadline_at") or ""))


def check(items, get=http, now=None, previous=(), seconds=600, state=None, sources=SOURCES):
    now = now or datetime.datetime.now(UTC); state = dict(state or {}); by = collections.defaultdict(list); old = {(p.get("source"), p.get("sid")): p for p in previous}; rows, kept, health = [], [], {}; read_n = 0
    for x in items: by[x.get("source")].append(x)
    official = {}; end = time.monotonic() + seconds      # one budget for the whole check, so a slow day cannot run the daily job into its time limit
    for s, group in sorted(by.items(), key=lambda g: list(sources).index(g[0]) if g[0] in sources else -1):
        read = sources.get(s)
        if not read: health[s] = "NO_PUBLIC_RECORD_READER"; continue
        try: official[s] = read(sorted((x for x in group if x.get("sid")), key=lambda x: order(x, state)), get, end, now.date()); health[s] = "READ %d of %d" % (len(official[s]), len(group))
        except Exception as ex: official[s] = {}; health[s] = "FAILED " + type(ex).__name__       # one publisher in trouble never stops the others
    stamp = now.strftime("%Y-%m-%dT%H:%MZ"); listed = {(x.get("source"), x.get("sid")) for x in items}
    for x in items:
        off = official.get(x.get("source"), {}).get(x.get("sid")); v, why, diff = judge(x, off, now, old.get((x.get("source"), x.get("sid"))))
        if off: state[x["source"] + "|" + x["sid"]] = stamp; read_n += 1
        if v == "FIXED" and "sid" in diff:
            new = (x["source"], diff["sid"][1])
            if new in listed: v, why, diff = "REMOVED", [why[0] + ", already listed"], {"sid": diff["sid"]}
            listed.add(new)
        rows.append({"source": x.get("source"), "sid": x.get("sid"), "iso": x.get("iso"), "verdict": v, "why": why, "diff": diff, "url": x.get("url"), "official": bool(off)})
        if v in ("REMOVED", "HELD"): continue
        if v == "FIXED":
            x = dict(x, corrected=stamp, **{k: d[1] for k, d in diff.items()})
            x["added"] = (old.get((x["source"], x["sid"])) or old.get((x["source"], (diff.get("sid") or [None])[0])) or x).get("added", x.get("added"))      # a corrected notice is not a new one
            if "deadline_at" in diff:
                x["deadline"] = x["deadline_at"][:10]; left = (datetime.date.fromisoformat(x["deadline"]) - (now + datetime.timedelta(hours=9)).date()).days
                x["urgent"] = 0 <= left <= 2 and not x.get("stale") and x.get("verify") != "partial"       # same rule as feed_tenders.urgent_flag
            if x.get("eur") not in (None, "") and ("est" in diff or "cur" in diff): x.pop("eur")
        kept.append(x)
    total = collections.Counter(r["verdict"] for r in rows); per = collections.defaultdict(collections.Counter)
    for r in rows: per[r["source"]][r["verdict"]] += 1
    live = {x["source"] + "|" + x["sid"] for x in items if x.get("sid")}
    return kept, {"schema": "WMM_NOTICE_GUARD_V1", "at": stamp, "notices": len(items), "total": dict(total), "checked": read_n, "decided_without_official_record": sum(1 for r in rows if r["verdict"] in ("HELD", "REMOVED")) - sum(1 for r in rows if r["verdict"] in ("HELD", "REMOVED") and r.get("official")), "sources": {s: dict(c) for s, c in per.items()}, "reading": health,
                  "problems": [r for r in rows if r["verdict"] in ("FIXED", "REMOVED", "HELD")], "last_read": {k: v for k, v in state.items() if k in live}, "ai_calls": 0}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument("feeds"); p.add_argument("--report", required=True); p.add_argument("--previous"); p.add_argument("--state"); p.add_argument("--seconds", type=int, default=600); p.add_argument("--apply", action="store_true")
    a = p.parse_args(argv); f = os.path.join(a.feeds, "tenders.json"); load = lambda q: json.loads(pathlib.Path(q).read_bytes()) if q and os.path.exists(q) else {}; d = load(f)
    kept, rep = check(d["items"], previous=load(a.previous).get("items") or (), seconds=a.seconds, state=load(a.state).get("last_read")); rep["feed_updated"] = d.get("updated"); rep["applied"] = False
    dropped = len(d["items"]) - len(kept)
    if a.apply:
        if dropped > .2 * len(d["items"]): rep["not_applied"] = "more than 20% of the notices would disappear; a person must look"
        else:
            kept.sort(key=lambda x: x["deadline"]); d.update(items=kept, count=len(kept)); d.update({"eligible_count": d["eligible_count"] - dropped} if "eligible_count" in d else {}); tmp = f + ".tmp"
            with open(tmp, "w", encoding="utf-8") as o: json.dump(d, o, ensure_ascii=False)
            os.replace(tmp, f); rep["applied"] = True
    with open(a.report, "w", encoding="utf-8") as o: json.dump(rep, o, ensure_ascii=False, indent=1)
    print(json.dumps({k: rep[k] for k in ("notices", "checked", "total", "reading", "applied")}, ensure_ascii=False)); return 1 if rep.get("not_applied") else 0


if __name__ == "__main__": sys.exit(main())

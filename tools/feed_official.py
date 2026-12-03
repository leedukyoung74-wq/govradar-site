#!/usr/bin/env python3
"""Official situation feed — no AI. Pulls agencies' own feeds and writes data_branch/hz/official.json.

Sources: USGS (M5.5+ quakes, tsunami flag), GDACS RSS (orange/red alerts), NASA EONET (open storms,
volcanoes, floods, wildfires), WHO Disease Outbreak News, NASA JPL CNEOS close approaches (<0.05 au, 60 days),
NOAA SWPC space-weather scales.
A source that fails keeps its last good items and is marked ok=false with its last success time,
so the site can say "delayed" instead of showing old data as new.
"""
import json, math, os, re, sys, time, tempfile, urllib.error, urllib.request, datetime as dt, xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data_branch", "hz", "official.json")
ISO3 = json.load(open(os.path.join(ROOT, "tools", "iso3.json")))
KST = dt.timezone(dt.timedelta(hours=9))
NOW = dt.datetime.now(dt.timezone.utc)
UA = {"User-Agent": "GOV-RADAR-feed/1.0 (leedukyoung74@gmail.com)"}


MAX_RESPONSE_BYTES = 8 * 1024 * 1024


def get(url, t=40):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=t) as r:
        raw = r.read(MAX_RESPONSE_BYTES + 1)
    if not raw or len(raw) > MAX_RESPONSE_BYTES:
        raise ValueError("invalid official response size")
    return raw


def iso_from_text(s):
    m = re.search(r",\s*([A-Za-z .'-]+)$", s or "")
    return None if not m else None


def usgs():
    d = json.loads(get("https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_week.geojson"))
    out = []
    for f in d["features"]:
        p = f["properties"]
        if (p.get("mag") or 0) < 5.5 and not p.get("tsunami"):
            continue
        # USGS ComCat defines "tsunami" as an oceanic-event flag, not an
        # active warning or even evidence that a tsunami occurred. NOAA/NWS
        # Tsunami Warning Centers alone issue the authoritative alerts.
        # Match the independent fast-USGS collector's quake classification.
        out.append({"k": "quake", "tsu_flag_review": bool(p.get("tsunami")),
                    "t": f"M{p['mag']:.1f} {p.get('place') or ''}".strip(),
                    "date": dt.datetime.fromtimestamp(p["time"] / 1000, dt.timezone.utc).strftime("%Y-%m-%d"),
                    "lvl": {"red": "red", "orange": "orange"}.get(p.get("alert") or "", ""), "url": p.get("url"),
                    "x": f["geometry"]["coordinates"][0], "y": f["geometry"]["coordinates"][1], "src": "USGS", "mag": p["mag"]})
    out.sort(key=lambda x: -x["mag"])
    return out[:12]


GD = {"EQ": "quake", "TC": "storm", "FL": "flood", "VO": "volcano", "WF": "wildfire", "DR": "drought", "TS": "tsunami"}


def gdacs():
    root = ET.fromstring(get("https://www.gdacs.org/xml/rss.xml", 60))
    ns = {"gdacs": "http://www.gdacs.org"}
    out = []
    for it in root.iter("item"):
        lv = (it.findtext("gdacs:alertlevel", "", ns) or "").lower()
        if lv not in ("orange", "red"):
            continue
        ty = it.findtext("gdacs:eventtype", "", ns)
        to = it.findtext("gdacs:todate", "", ns) or it.findtext("pubDate", "")
        try:
            end = dt.datetime.strptime(to[:25].strip(), "%a, %d %b %Y %H:%M:%S")
            if (NOW.replace(tzinfo=None) - end).days > 14:
                continue
            date = end.strftime("%Y-%m-%d")
        except Exception:
            date = ""
        i3 = (it.findtext("gdacs:iso3", "", ns) or "").strip().upper()
        out.append({"k": GD.get(ty, "storm"), "t": (it.findtext("title") or "").strip(), "date": date, "lvl": lv,
                    "iso": ISO3.get(i3), "url": (it.findtext("link") or "").strip(), "src": "GDACS"})
    out.sort(key=lambda x: (x["lvl"] != "red", x["date"]), reverse=False)
    return out[:20]


EO = {"severeStorms": "storm", "volcanoes": "volcano", "floods": "flood", "wildfires": "wildfire", "drought": "drought", "landslides": "landslide"}


def eonet():
    # NASA sometimes returns a transient HTTP 5xx. At most 3 GETs total,
    # with short bounded delays; preserve prior-good data after final failure.
    # Do not retry 4xx, schema problems, or non-EONET providers.
    url = "https://eonet.gsfc.nasa.gov/api/v3/events?status=open&days=10&limit=200"
    for attempt in range(3):
        try:
            d = json.loads(get(url))
            break
        except urllib.error.HTTPError as exc:
            if exc.code not in (500, 502, 503, 504) or attempt == 2:
                raise
            time.sleep(attempt + 1)
    return parse_eonet(d)


def parse_eonet(d):
    """Select supported categories and the newest dated geometry, not array order."""
    events = d["events"]
    if not isinstance(events, list):
        raise ValueError("invalid EONET event list")
    out, wf = [], []
    seen = {}
    for e in events:
        if not isinstance(e, dict):
            raise ValueError("invalid EONET event row")
        if e.get("closed") is not None:
            raise ValueError("closed EONET event in open-only response")
        categories = e.get("categories")
        if not isinstance(categories, list) or not categories or any(
                not isinstance(c, dict) or "id" not in c for c in categories):
            raise ValueError("invalid EONET categories")
        kinds = list(dict.fromkeys(EO[c["id"]] for c in categories
                                   if isinstance(c["id"], str) and c["id"] in EO))
        if not kinds:
            continue
        title, geometries = e.get("title"), e.get("geometry")
        if not isinstance(title, str) or not title.strip() or not isinstance(geometries, list) or not geometries:
            raise ValueError("invalid EONET title or geometry")
        points = []
        for g in geometries:
            if not isinstance(g, dict) or not isinstance(g.get("date"), str):
                raise ValueError("invalid EONET geometry date")
            when = dt.datetime.fromisoformat(g["date"].replace("Z", "+00:00"))
            if when.tzinfo is None or when.utcoffset() is None or when > NOW + dt.timedelta(minutes=5):
                raise ValueError("unverified EONET observation time")
            if g.get("type") not in ("Point", "Polygon"):
                raise ValueError("unsupported EONET geometry type")
            points.append((when, g))
        when, g = max(points, key=lambda pair: pair[0])
        sources = e.get("sources")
        if not isinstance(sources, list) or not sources:
            raise ValueError("missing EONET source list")
        urls = [v.get("url") for v in sources if isinstance(v, dict)
                and isinstance(v.get("url"), str)
                and v["url"].startswith(("https://", "http://"))]
        if not urls:
            raise ValueError("missing EONET source URL")
        k = kinds[0]
        it = {"k": k, "categories": kinds, "t": title.strip(),
              "date": when.astimezone(dt.timezone.utc).date().isoformat(),
              "observed_at": when.astimezone(dt.timezone.utc).isoformat(),
              "url": urls[0], "src": "NASA EONET"}
        if g["type"] == "Point":
            xy = g.get("coordinates")
            if not isinstance(xy, list) or len(xy) < 2 or any(
                    type(v) not in (int, float) or not math.isfinite(v) for v in xy[:2]):
                raise ValueError("invalid EONET coordinates")
            if not -180 <= xy[0] <= 180 or not -90 <= xy[1] <= 90:
                raise ValueError("EONET coordinates outside range")
            it["x"], it["y"] = xy[:2]
        event_id = e.get("id")
        if isinstance(event_id, str) and event_id:
            it["event_id"] = event_id
            if event_id in seen:
                if seen[event_id] != it:
                    raise ValueError("conflicting duplicate EONET event")
                continue
            seen[event_id] = it
        (wf if k == "wildfire" else out).append(it)
    order = lambda item: (item["observed_at"], item["t"])
    return sorted(out, key=order, reverse=True)[:14] + sorted(wf, key=order, reverse=True)[:6]

def who():
    q = "https://www.who.int/api/news/diseaseoutbreaknews?sf_culture=en&$top=8&$orderby=PublicationDateAndTime%20desc"
    d = json.loads(get(q))
    out = []
    if not isinstance(d, dict) or d.get("error") is not None or not isinstance(d.get("value"), list):
        raise ValueError("invalid WHO outbreak response")
    for v in d["value"]:
        if not isinstance(v, dict) or not isinstance(v.get("Title"), str) or not v["Title"].strip():
            raise ValueError("invalid WHO outbreak row")
        date = (v.get("PublicationDateAndTime") or "")[:10]
        u = v.get("ItemDefaultUrl") or ""
        out.append({"k": "epidemic", "t": (v.get("Title") or "").strip(), "date": date,
                    "url": "https://www.who.int/emergencies/disease-outbreak-news/item" + u if u.startswith("/") else u, "src": "WHO"})
    return out[:6]


def cneos():
    d = json.loads(get("https://ssd-api.jpl.nasa.gov/cad.api?dist-max=0.05&date-min=now&date-max=%2B60&sort=dist"))
    # Documented CAD API v1.5: successful zero count may omit data/fields.
    if not isinstance(d, dict) or d.get("error") is not None:
        raise ValueError("invalid CAD response")
    signature = d.get("signature")
    if not isinstance(signature, dict) or signature.get("version") != "1.5" or signature.get("source") != "NASA/JPL SBDB Close Approach Data API":
        raise ValueError("unrecognized CAD API signature")
    count = d.get("count")
    if type(count) is not int or count < 0:
        raise ValueError("invalid CAD count")
    if count == 0:
        if d.get("data") not in (None, []):
            raise ValueError("CAD zero count contradicts rows")
        return []
    f, rows = d.get("fields"), d.get("data")
    if not isinstance(f, list) or not all(isinstance(x, str) for x in f) or len(set(f)) != len(f) or not {"des", "cd", "dist"} <= set(f):
        raise ValueError("invalid CAD field definitions")
    if not isinstance(rows, list) or len(rows) != count or any(not isinstance(r, list) or len(r) != len(f) for r in rows):
        raise ValueError("invalid CAD row count or width")
    out = []
    for r in rows[:6]:
        o = dict(zip(f, r))
        if not isinstance(o["des"], str) or not o["des"].strip() or not isinstance(o["cd"], str):
            raise ValueError("invalid CAD designation or date")
        when = dt.datetime.strptime(o["cd"], "%Y-%b-%d %H:%M")
        distance = float(o["dist"])
        if not math.isfinite(distance) or not 0 <= distance <= 0.05:
            raise ValueError("invalid CAD approach distance")
        ld = distance * 389.17
        # Preserve the legacy UI category for compatibility; never claim impact.
        out.append({"k": "impact", "is_impact_warning": False, "event_type": "close_approach",
                    "t": f"{o['des']} — {ld:.1f} LD", "date": when.date().isoformat(),
                    "date_time_scale": "TDB", "ld": round(ld, 1),
                    "url": "https://cneos.jpl.nasa.gov/ca/", "src": "NASA JPL"})
    return out


def swpc():
    d = json.loads(get("https://services.swpc.noaa.gov/products/noaa-scales.json"))
    if not isinstance(d, dict) or not isinstance(d.get("0"), dict):
        raise ValueError("missing current SWPC scales")
    c = d["0"]
    scales = {}
    for name in ("R", "S", "G"):
        entry = c.get(name)
        scale = entry.get("Scale") if isinstance(entry, dict) else None
        if type(scale) is int and 0 <= scale <= 5:
            value = str(scale)
        elif isinstance(scale, str) and re.fullmatch("[0-5]", scale):
            value = scale
        else:
            raise ValueError("missing or invalid SWPC scale")
        scales[name.lower()] = name + value
    return {**scales, "url": "https://www.swpc.noaa.gov/"}


def load_previous():
    # A missing file is an initial run. A corrupt existing file is not.
    try:
        with open(OUT, encoding="utf-8") as fp:
            old = json.load(fp)
    except FileNotFoundError:
        return {"sources": {}, "items": {}}
    if not isinstance(old, dict) or not isinstance(old.get("sources"), dict) or not isinstance(old.get("items"), dict):
        raise ValueError("invalid previous official snapshot")
    if any(not isinstance(v, dict) for v in old["sources"].values()):
        raise ValueError("invalid previous source status")
    if any(not isinstance(v, list) for v in old["items"].values()):
        raise ValueError("invalid previous source items")
    return old


def save_snapshot(res):
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8",
                                         dir=os.path.dirname(OUT), delete=False) as fp:
            tmp = fp.name
            json.dump(res, fp, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            fp.flush()
            os.fsync(fp.fileno())
        os.replace(tmp, OUT)
        tmp = None
    finally:
        if tmp is not None:
            os.unlink(tmp)


def main():
    old = load_previous()
    stamp = NOW.astimezone(KST).strftime("%Y-%m-%dT%H:%M")
    res = {"v": 1, "checked": stamp, "sources": {}, "items": {}, "space": old.get("space")}
    # The fast USGS publisher owns this independent heartbeat. A daily
    # six-agency refresh must never erase its provenance or invent a new
    # fast-poll timestamp. A future real fast poll will update it itself.
    if "usgs_fast_checked" in old:
        res["usgs_fast_checked"] = old["usgs_fast_checked"]
    for name, fn in (("usgs", usgs), ("gdacs", gdacs), ("eonet", eonet), ("who", who), ("cneos", cneos), ("swpc", swpc)):
        prev = old.get("sources", {}).get(name, {})
        try:
            data = fn()
            if name == "swpc" and not isinstance(data, dict):
                raise ValueError("invalid space weather payload")
            if name != "swpc" and (not isinstance(data, list) or any(not isinstance(x, dict) for x in data)):
                raise ValueError("invalid official source payload")
            if name == "swpc":
                res["space"] = data
            else:
                res["items"][name] = data
            res["sources"][name] = {"ok": True, "last_ok": stamp, "n": len(data) if isinstance(data, list) else 1}
        except Exception as e:
            if name != "swpc":
                res["items"][name] = old.get("items", {}).get(name, [])
            error_status = {"ok": False, "last_ok": prev.get("last_ok"),
                            "err": type(e).__name__, "n": prev.get("n", 0)}
            # The generic HTTPError label cannot distinguish 403/429 from
            # upstream 5xx. Record only the status code, never URL credentials
            # or response-body text. Old verified items remain retained.
            if isinstance(e, urllib.error.HTTPError):
                error_status["http_status"] = int(e.code)
            res["sources"][name] = error_status
            print(f"{name} failed: {type(e).__name__}" + (f" HTTP {e.code}" if isinstance(e, urllib.error.HTTPError) else ""), file=sys.stderr)
    save_snapshot(res)
    ok = sum(1 for s in res["sources"].values() if s["ok"])
    print(f"official feed: {ok}/6 sources ok, " + ", ".join(f"{k} {v['n']}" for k, v in res["sources"].items()))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""ChatGPT가 Drive 01 에 올린 GPT_CYBER_YYYYMMDD (===JSON START=== … ===JSON END===) 를 무료로 검사해
data 브랜치 hz/cyber_add.json 에 합친다 (2026-12-01). 통과분은 다음 자동 게시 때 /cyber/·/live/ 두 지도에 함께 반영된다.
사용: python3 tools/cyber_add_apply.py <입력.txt> <data_branch/hz/cyber_add.json> --report <rep.json>
종료 코드: 0 반영 있음 · 3 반영할 것 없음 · 2 형식 오류. 검사 기준은 tools/cyber_data.py _overlay() 와 같다."""
import datetime, json, re, sys

HANGUL = re.compile(r"[ㄱ-힝]")
KINDS = {"", "ransom", "ddos", "malware", "phish", "supply", "ics", "ot", "wallet", "wiper", "gnss", "api", "ai"}
BANNED = re.compile(r"예언|prophecy|수주 보장|확실히 공격|will attack", re.I)
KEEP_DAYS = 45


def check(x, today):
    try:
        if not re.fullmatch(r"20\d\d-\d\d-\d\d", str(x["date"])): return "date"
        if str(x["date"]) > today: return "future-date"
        if x["v"] not in ("atk", "susp", "no", "vuln"): return "verdict"
        if x.get("type", "") not in KINDS: return "type"
        for k in ("title_ko", "title_en", "desc_ko", "desc_en", "note_ko", "note_en"):
            if not isinstance(x.get(k), str) or not x[k].strip(): return "missing-" + k
        if any(HANGUL.search(x[k]) for k in ("title_en", "desc_en", "note_en")): return "korean-in-en"
        if any(BANNED.search(x[k]) for k in ("title_ko", "title_en", "desc_ko", "desc_en", "note_ko", "note_en")): return "banned-wording"
        src = [s for s in x.get("src") or [] if isinstance(s, list) and len(s) == 2 and str(s[1]).startswith("https://")]
        if not src: return "no-https-source"
        if x["v"] == "atk" and len(src) < 2 and not x.get("official"): return "atk-needs-2-sources-or-official"
        pts = x.get("pts") or []
        if not pts or not all(len(p) == 4 and -180 <= float(p[0]) <= 180 and -90 <= float(p[1]) <= 90 for p in pts): return "points"
    except (KeyError, TypeError, ValueError):
        return "malformed"
    return ""


def main(inp, out, rep_path):
    raw = open(inp, encoding="utf-8").read()
    m = re.search(r"===JSON START===\s*(.*?)\s*===JSON END===", raw, re.S)
    try:
        j = json.loads(m.group(1) if m else raw)
        items = j["items"] if isinstance(j, dict) else j
        assert isinstance(items, list)
    except Exception as e:
        json.dump({"ok": False, "error": "parse: " + type(e).__name__}, open(rep_path, "w"), ensure_ascii=False)
        return 2
    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).date().isoformat()
    try:
        cur = json.load(open(out, encoding="utf-8"))
    except Exception:
        cur = {"updated": "", "items": []}
    have = {i.get("title_ko") for i in cur.get("items", [])}
    rep, added = [], 0
    for x in items:
        why = check(x, today) if isinstance(x, dict) else "malformed"
        if not why and x["title_ko"] in have: why = "duplicate"
        rep.append({"title": (x.get("title_ko") if isinstance(x, dict) else "")[:80], "pass": not why, "reason": why})
        if why: continue
        cur["items"].insert(0, x); have.add(x["title_ko"]); added += 1
    cutoff = (datetime.date.fromisoformat(today) - datetime.timedelta(days=KEEP_DAYS)).isoformat()
    cur["items"] = [i for i in cur["items"] if str(i.get("date", "")) >= cutoff][:60]
    if added:
        cur["updated"] = today
        json.dump(cur, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump({"ok": True, "added": added, "rejected": sum(1 for r in rep if not r["pass"]), "items": rep}, open(rep_path, "w"), ensure_ascii=False, indent=1)
    return 0 if added else 3


if __name__ == "__main__":
    a = sys.argv[1:]
    rp = a[a.index("--report") + 1] if "--report" in a else "/tmp/cyber_rep.json"
    sys.exit(main(a[0], a[1], rp))

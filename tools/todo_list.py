#!/usr/bin/env python3
"""오늘 조사할 나라 목록 /data/todo.json (무료·AI 없음) — 게시 때 만든다.
나라 자료(cf/public/data/c/<ISO>.json)의 updated 가 오래된 순서로 전체 국가를 제공한다. ChatGPT(매일 07:00)와 Claude 대체 조사가 이 목록을 위에서부터 쓴다.
사용: python3 tools/todo_list.py cf/public"""
import datetime, glob, json, os, sys


def main(pub):
    meta = {}
    try:
        for x in json.load(open(os.path.join(pub, "data", "countries.json"), encoding="utf-8")):
            meta[x["iso"]] = x
    except Exception:
        pass
    rows = []
    for p in glob.glob(os.path.join(pub, "data", "c", "*.json")):
        try:
            d = json.load(open(p, encoding="utf-8"))
        except Exception:
            continue
        iso = d.get("iso") or os.path.basename(p)[:-5]
        if iso not in meta:
            continue
        m = meta[iso]
        rows.append({"iso": iso, "updated": d.get("updated", ""), "name_ko": (m.get("names") or {}).get("ko", ""),
                     "name_en": (m.get("names") or {}).get("en", ""), "slug": m.get("slug", ""),
                     "leader_now": d.get("leader", ""), "page": f"https://radar.wmm-hoa.com/ko/{m.get('slug', '')}/",
                     "auto_facts": f"https://radar.wmm-hoa.com/api/cfacts?iso={iso}&l=en"})
    rows.sort(key=lambda r: (r["updated"], r["iso"]))
    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).date().isoformat()
    out = {"generated": today, "how": "Research from the top. ChatGPT: first 6 every day (07:00 KST, GPT_DAILY_YYYYMMDD in Drive 01 with en + es/fr/ar/vi/id). "
                                      "Compare leader_now with auto_facts (Wikidata) — if different, research that country first.",
           "stale_over_14_days": sum(1 for r in rows if r["updated"] and r["updated"] < (datetime.date.fromisoformat(today) - datetime.timedelta(days=14)).isoformat()),
           "total_countries": len(rows), "queue_complete": len(rows) >= 193,
           "countries": rows}
    os.makedirs(os.path.join(pub, "data"), exist_ok=True)
    json.dump(out, open(os.path.join(pub, "data", "todo.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if len(rows) < 193:
        print("todo_list WARNING: fewer than 193 country records; audit missing codes", file=sys.stderr)
    print(f"todo_list: {len(rows)} countries, {out['stale_over_14_days']} older than 14 days; first {', '.join(r['iso'] for r in rows[:6])}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "cf/public")

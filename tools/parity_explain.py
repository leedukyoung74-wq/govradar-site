#!/usr/bin/env python3
"""parity 차단 국가별 근거(날짜·대기열 상태)만 출력 — 공개 정보와 상태값만, 본문·키 없음 (2026-12-05)."""
import json, os, re, subprocess, sys
site, live, overlay_log = sys.argv[1:4]
sys.path.insert(0, os.path.join(site, "tools"))
from check_country_release_parity import audit
r = audit(os.path.join(site, "cf", "public"), live)
st = {}
for line in open(overlay_log, encoding="utf-8", errors="replace"):
    m = re.match(r"country_overlay: ([A-Z]{2}(?:-[A-Z0-9]{2,3})?) (\S+)", line)
    if m: st.setdefault(m.group(1), []).append(m.group(2))
def upd(path):
    try: return json.load(open(path)).get("updated")
    except Exception: return None
rows = []
for i in r["issues"]:
    iso = i.split(":")[1] if ":" in i else ""
    try: lv = json.loads(subprocess.check_output(["git", "-C", live, "show", f"origin/live:public/data/c/{iso}.json"])).get("updated")
    except Exception: lv = None
    rows.append({"issue": i, "live": lv, "candidate": upd(os.path.join(site, "cf/public/data/c", iso + ".json")),
                 "vault_export": upd(os.path.join(site, "export/countries", iso + ".json")), "queue_status": st.get(iso, [])})
print(json.dumps({"status": r["status"], "issues": len(r["issues"]), "rows": rows, "queue_all": st}, ensure_ascii=False, indent=1))

#!/usr/bin/env python3
"""data 브랜치 hz/foresight.json(검사 통과분)을 게시 직전 작업 폴더에 합친다. AI 사용 없음.

- src/scenarios.json : 6개 대비 시나리오의 '현재 실제 지표'와 기준일
- cf/extra/signals/p7d.js, p7d.en.js : 7인 전망 새 기록·판정 변경·최신 업데이트·기준일
파일이 없거나 비어 있으면 아무것도 바꾸지 않는다. 작업 폴더만 바꾸고 src 브랜치에는 올리지 않는다.
사용: foresight_merge.py [repo 루트(기본: 현재 폴더)]
"""
import json, os, sys

SCEN_KEYS = ["kp", "tw", "nkru", "mideast", "finance", "blackout"]


def load_js(path, var="window.P7D="):
    s = open(path, encoding="utf-8").read().strip()
    assert s.startswith(var), path
    return json.loads(s[len(var):].rstrip(";"))


def save_js(path, data, var="window.P7D="):
    open(path, "w", encoding="utf-8").write(var + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n")


def merge_p7(d, fs, lang):
    ko = lang == "ko"
    D = d["D"]
    for r in reversed(fs.get("records", [])):
        L = D.setdefault(r["i"], [])
        text = r["ko"] if ko else r["en"]
        if any(x[0] == r["date"] and x[1] == text for x in L):
            continue
        L.append([r["date"], text, r["grade"], r["check_ko"] if ko else r["check_en"], r["st"]])
    for u in reversed(fs.get("updates", [])):
        for x in D.get(u["i"], []):
            if x[0] == u["date"]:
                x[3] = u["check_ko"] if ko else u["check_en"]
                x[4] = u["st"]
    for k in D:
        D[k].sort(key=lambda x: x[0], reverse=True)
    lat = fs.get("latest_ko" if ko else "latest_en") or []
    if lat:
        d["LATEST"] = lat
    asof = fs.get("asof_ko" if ko else "asof_en")
    if asof:
        d["ASOF"] = asof
    return d


def main(root="."):
    fp = os.path.join(root, "data_branch", "hz", "foresight.json")
    if not os.path.exists(fp):
        print("foresight: 자료 없음 — 그대로 둠")
        return 0
    fs = json.load(open(fp, encoding="utf-8"))
    n = 0
    sp = os.path.join(root, "src", "scenarios.json")
    sc = json.load(open(sp, encoding="utf-8"))
    for i, it in enumerate(sc["items"]):
        key = it.get("key") or (SCEN_KEYS[i] if i < len(SCEN_KEYS) else None)
        x = (fs.get("scenarios") or {}).get(key)
        if x:
            it.update({"now_ko": x["now_ko"], "now_en": x["now_en"], "v": x["v"], "date": x["date"]})
            n += 1
    if n:
        old = sc.get("updated", "")
        for it in sc["items"]:  # 이번에 안 바뀐 시나리오는 원래 기준일을 그대로 보여 준다
            it.setdefault("date", old)
        sc["updated"] = max(it.get("date", "") for it in sc["items"]) or sc.get("updated")
        json.dump(sc, open(sp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for f, lang in (("p7d.js", "ko"), ("p7d.en.js", "en")):
        p = os.path.join(root, "cf", "extra", "signals", f)
        if os.path.exists(p):
            save_js(p, merge_p7(load_js(p), fs, lang))
    asof = fs.get("asof_ko")
    hp = os.path.join(root, "cf", "extra", "signals", "index.html")
    if asof and os.path.exists(hp):
        import re
        h = open(hp, encoding="utf-8").read()
        h2 = re.sub(r"최신 업데이트 \(\d{4}년 \d+월 \d+일 기준\)", f"최신 업데이트 ({asof} 기준)", h)
        if h2 != h:
            open(hp, "w", encoding="utf-8").write(h2)
    print(f"foresight: 시나리오 {n}개, 기록 {len(fs.get('records', []))}건, 판정 변경 {len(fs.get('updates', []))}건 합침 ({fs.get('updated')})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "."))

#!/usr/bin/env python3
"""ChatGPT가 매일 올리는 GPT_FORESIGHT_YYYYMMDD 문서를 무료로 검사해 data 브랜치 hz/foresight.json 에 쌓는다.

사용: foresight_apply.py <문서 텍스트 파일> <hz/foresight.json> [--report r.json] [--today YYYY-MM-DD]
- 문서 안 ===JSON START=== 과 ===JSON END=== 사이 JSON 만 읽는다.
- 항목마다 형식·출처·금지어를 검사하고 통과한 것만 반영한다(AI 사용 없음).
- 종료 코드: 0 반영함, 3 반영할 것 없음, 2 형식 오류.
"""
import json, re, sys, datetime, urllib.parse

INITIALS = {"TA", "SSS", "JZ", "NJ", "KZ", "JG", "BB"}
SCEN_KEYS = ["kp", "tw", "nkru", "mideast", "finance", "blackout"]
ST = {"ok", "mid", "no", "fut", "na"}
GRADES = {"A", "B", "C"}
HANGUL = re.compile(r"[가-힣ㄱ-ㆎ]")
BANNED = ["예언", "선지자", "목사", "목회", "신앙 지도자", "prophe", "pastor", "apostle",
          "반드시 일어", "확실히 일어", "will definitely", "guarantee", "@", "http"]
PHONE = re.compile(r"\d{2,4}-\d{3,4}-\d{4}")
MAX_RECORDS = 300


def kst_now():
    return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))


def extract(text):
    a, b = text.find("===JSON START==="), text.find("===JSON END===")
    if a < 0 or b < 0 or b < a:
        raise ValueError("JSON START/END 표시가 없음")
    raw = text[a + len("===JSON START==="):b].strip().rstrip("\\").strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        fixed = raw.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
        try:
            return json.loads(fixed)
        except json.JSONDecodeError:
            # Google 문서 텍스트 내보내기는 마크다운 기호 앞에 \ 를 붙인다(\[ \] \_ 등). JSON 이스케이프(\" \\ \n)는 건드리지 않는다.
            return json.loads(re.sub(r"\\([\[\]_*#`~>+\-.!|{}()=])", r"\1", fixed))


THEMES = {"korea", "war", "disaster", "energy", "finance", "food", "health", "tech", "faith", "prep"}
DECEASED = {"NJ": "2019.12.31"}  # 2019년 별세: 그 뒤 날짜를 본인 새 발언으로 기록하지 않는다(재게시일은 republished 에).


def bad_extra(r):
    """선택 항목 검사 — 지시서 T20261129-GOVRADAR-PROPHECY7-SATIRE-DAILY-01 의 기록 축."""
    th = r.get("theme")
    if th is not None and (not isinstance(th, list) or not set(th) <= THEMES):
        return "theme 은 정해진 축 목록만 (korea·war·disaster·energy·finance·food·health·tech·faith·prep)"
    cs = r.get("country")
    if cs is not None and (not isinstance(cs, list) or not all(isinstance(c, str) and re.fullmatch(r"[A-Z]{2}", c) for c in cs)):
        return "country 는 ISO 두 글자 목록"
    for k in ("first_published", "republished"):
        v = r.get(k)
        if v is not None and not (isinstance(v, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", v)):
            return f"{k} 는 YYYY-MM-DD"
    if r.get("target") is not None and (not isinstance(r["target"], str) or len(r["target"]) > 60):
        return "target 은 60자 이내 글"
    if r.get("i") in DECEASED and isinstance(r.get("date"), str) and r["date"] > DECEASED[r["i"]]:
        return "고인 — 발언일은 원래 날짜로, 재게시일은 republished 에"
    return ""


def extra_fields(r):
    out = {}
    for k in ("theme", "country", "target", "first_published", "republished", "transcript"):
        if r.get(k) not in (None, "", []):
            out[k] = r[k]
    return out


def bad_text(s, en=False, maxlen=260):
    if not isinstance(s, str) or not s.strip():
        return "빈 글"
    if len(s) > maxlen:
        return f"너무 김({len(s)}자)"
    low = s.lower()
    for w in BANNED:
        if w.lower() in low:
            return f"금지어 '{w}'"
    if PHONE.search(s):
        return "전화번호 형태"
    if en and HANGUL.search(s):
        return "영어 문장에 한글"
    return ""


def bad_src(src, need=1):
    if not isinstance(src, list) or not src:
        return "출처 없음"
    hosts = set()
    for x in src:
        if not isinstance(x, dict):
            return "출처 형식"
        u = str(x.get("u", ""))
        if not u.startswith("https://"):
            return "출처가 https 주소가 아님"
        if not str(x.get("t", "")).strip():
            return "출처 제목 없음"
        hosts.add(urllib.parse.urlparse(u).netloc.lower().removeprefix("www."))
    if len(hosts) < need:
        return f"서로 다른 출처 {need}곳 필요"
    return ""


def clean_src(src):
    return [{"t": str(x["t"]).strip()[:120], "u": str(x["u"]).strip()} for x in src][:4]


def check_date(d, today):
    if not isinstance(d, str) or not re.fullmatch(r"\d{4}\.\d{2}\.\d{2}", d):
        return "날짜 형식(YYYY.MM.DD) 아님"
    try:
        dt = datetime.date(*map(int, d.split(".")))
    except ValueError:
        return "없는 날짜"
    if dt > today:
        return "미래 날짜"
    if dt.year < 2015:
        return "2015년 이전"
    return ""


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    doc, out = argv[1], argv[2]
    rep_path = argv[argv.index("--report") + 1] if "--report" in argv else None
    today = (datetime.date.fromisoformat(argv[argv.index("--today") + 1]) if "--today" in argv
             else kst_now().date())
    try:
        with open(doc, encoding="utf-8") as source:
            g = extract(source.read())
        if not isinstance(g, dict):
            raise ValueError("최상위 JSON은 객체여야 함")
        for section in ("records", "updates", "scenarios", "latest_ko", "latest_en"):
            entries = g.get(section, [])
            if not isinstance(entries, list):
                raise ValueError(f"{section}: 목록이어야 함")
            if section in ("records", "updates", "scenarios") and any(
                not isinstance(item, dict) for item in entries
            ):
                raise ValueError(f"{section}: 목록 항목은 객체여야 함")
            if section in ("latest_ko", "latest_en") and any(
                not isinstance(item, str) for item in entries
            ):
                raise ValueError(f"{section}: 목록 항목은 문자열이어야 함")
    except Exception as e:
        print("SCHEMA_FAIL", e)
        if rep_path:
            json.dump({"result": "SCHEMA_FAIL", "error": str(e)}, open(rep_path, "w"), ensure_ascii=False)
        return 2
    try:
        cur = json.load(open(out, encoding="utf-8"))
    except Exception:
        cur = {"v": 1, "records": [], "updates": [], "latest_ko": [], "latest_en": [], "scenarios": {}}
    submitted = sum(len(g.get(section, [])) for section in
                    ("records", "updates", "scenarios", "latest_ko", "latest_en"))
    rep = {"records": [], "updates": [], "scenarios": [], "latest": "",
           "submitted": submitted}
    seen = {(r["i"], r["date"], r["ko"][:30]) for r in cur.get("records", [])}
    added = 0

    for r in g.get("records", []) or []:
        why = ""
        if r.get("i") not in INITIALS:
            why = "이니셜이 7인 목록에 없음"
        why = why or check_date(r.get("date"), today)
        if not why and r.get("grade") not in GRADES:
            why = "등급(A/B/C) 아님"
        if not why and r.get("st") not in ST:
            why = "판정(ok/mid/no/fut/na) 아님"
        for k, en in (("ko", False), ("en", True), ("check_ko", False), ("check_en", True)):
            why = why or (bad_text(r.get(k), en) and f"{k}: {bad_text(r.get(k), en)}")
        why = why or bad_src(r.get("src"))
        why = why or bad_extra(r)
        key = (r.get("i"), r.get("date"), str(r.get("ko", ""))[:30])
        if not why and key in seen:
            why = "이미 있음"
        rep["records"].append({"i": r.get("i"), "date": r.get("date"), "ok": not why, "why": why})
        if why:
            continue
        seen.add(key)
        cur.setdefault("records", []).insert(0, {
            "i": r["i"], "date": r["date"], "ko": r["ko"].strip(), "en": r["en"].strip(), "grade": r["grade"],
            "check_ko": r["check_ko"].strip(), "check_en": r["check_en"].strip(), "st": r["st"],
            "src": clean_src(r["src"]), "added": today.isoformat(), **extra_fields(r)})
        added += 1

    for u in g.get("updates", []) or []:
        why = ""
        if u.get("i") not in INITIALS:
            why = "이니셜이 7인 목록에 없음"
        why = why or check_date(u.get("date"), today)
        if not why and u.get("st") not in {"ok", "mid", "no"}:
            why = "판정 변경은 ok/mid/no 만"
        for k, en in (("check_ko", False), ("check_en", True)):
            why = why or (bad_text(u.get(k), en) and f"{k}: {bad_text(u.get(k), en)}")
        why = why or bad_src(u.get("src"), need=2 if u.get("st") == "ok" else 1)
        if not why and any(x["i"] == u["i"] and x["date"] == u["date"] and x["st"] == u["st"]
                           and x["check_ko"] == u["check_ko"].strip() for x in cur.get("updates", [])):
            why = "이미 있음"
        rep["updates"].append({"i": u.get("i"), "date": u.get("date"), "ok": not why, "why": why})
        if why:
            continue
        cur.setdefault("updates", []).insert(0, {
            "i": u["i"], "date": u["date"], "st": u["st"], "check_ko": u["check_ko"].strip(),
            "check_en": u["check_en"].strip(), "src": clean_src(u["src"]), "at": today.isoformat()})
        added += 1

    for s in g.get("scenarios", []) or []:
        k = s.get("key")
        v = s.get("v")
        why = "" if k in SCEN_KEYS else "시나리오 key 아님"
        if not why and v not in {"ok", "official", "single"}:
            why = "v(ok/official/single) 아님"
        for f, en in (("now_ko", False), ("now_en", True)):
            why = why or (bad_text(s.get(f), en, 320) and f"{f}: {bad_text(s.get(f), en, 320)}")
        why = why or bad_src(s.get("src"), need=2 if v == "ok" else 1)
        old = (cur.get("scenarios") or {}).get(k) or {}
        if not why and old.get("now_ko") == s["now_ko"].strip() and old.get("v") == v:
            why = "이미 있음"
        rep["scenarios"].append({"key": k, "ok": not why, "why": why})
        if why:
            continue
        cur.setdefault("scenarios", {})[k] = {"now_ko": s["now_ko"].strip(), "now_en": s["now_en"].strip(),
                                              "v": v, "src": clean_src(s["src"]), "date": today.isoformat()}
        added += 1

    lk, le = g.get("latest_ko") or [], g.get("latest_en") or []
    if lk or le:
        why = "" if (isinstance(lk, list) and isinstance(le, list) and 1 <= len(lk) <= 6 and len(lk) == len(le)) \
            else "latest_ko/en 개수(1~6, 같은 수)"
        for x in lk:
            why = why or bad_text(x, False, 400)
        for x in le:
            why = why or bad_text(x, True, 500)
        rep["latest"] = why or "ok"
        if not why and [x.strip() for x in lk] == cur.get("latest_ko"):
            why = "이미 있음"
        rep["latest"] = why or "ok"
        if not why:
            cur["latest_ko"], cur["latest_en"] = [x.strip() for x in lk], [x.strip() for x in le]
            added += 1

    cur["records"] = cur.get("records", [])[:MAX_RECORDS]
    cur["updates"] = cur.get("updates", [])[:MAX_RECORDS]
    rep["applied"] = added
    if added:
        now = kst_now()
        cur["v"] = 1
        cur["updated"] = now.strftime("%Y-%m-%dT%H:%M+09:00")
        cur["asof_ko"] = f"{today.year}년 {today.month}월 {today.day}일"
        cur["asof_en"] = today.strftime("%-d %B %Y")
        json.dump(cur, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    fails = sum(1 for sec in ("records", "updates", "scenarios") for x in rep[sec] if not x["ok"])
    rejected = sum(1 for sec in ("records", "updates", "scenarios")
                   for x in rep[sec] if not x["ok"] and x.get("why") != "이미 있음")
    if rep["latest"] and rep["latest"] not in {"ok", "이미 있음"}:
        rejected += 1
    if added:
        rep["result"] = "APPLIED"
    elif submitted == 0:
        rep["result"] = "EMPTY_FILE"
    elif rejected:
        rep["result"] = "REJECTED_ITEMS"
    else:
        rep["result"] = "NO_NEW_VERIFIED_ITEMS"
    if rep_path:
        json.dump(rep, open(rep_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{'APPLIED' if added else 'NOTHING'} applied={added} failed={fails}"
          f" status={rep['result']} submitted={submitted}")
    return 0 if added else 3


if __name__ == "__main__":
    sys.exit(main(sys.argv))

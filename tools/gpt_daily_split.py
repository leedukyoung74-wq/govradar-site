"""ChatGPT GPT_DAILY_YYYYMMDD 통합 파일 → 기존 검사·반영 형식으로 나누기 (AI 크레딧 0).

사용: python tools/gpt_daily_split.py <GPT_DAILY 파일(.json 또는 문서 본문 .txt)> <출력 폴더> [--seen <처리기록.json>]
 - 문서 본문이면 ===JSON START=== 와 ===JSON END=== 사이만 읽는다.
 - 출력: <출력>/country/GPT_COUNTRY_YYYYMMDD.json (inbox_check.py 입력 형식 그대로)
         <출력>/hazard/GPT_HAZARD_YYYYMMDD.json, <출력>/directory/DIR_YYYYMMDD.json (검토용, 자동 반영 안 함)
         <출력>/split_report.json (NODATA / DUPLICATE / SCHEMA_FAIL / SPLIT_OK, 내용 SHA-256)
 - 같은 내용(SHA-256)을 이미 처리했으면 DUPLICATE 로 끝낸다(중복 실행 방지).
"""
import datetime, hashlib, json, os, pathlib, re, sys, tempfile

LANGS = ["es", "fr", "ar", "vi", "id"]
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def extract(text):
    m = re.search(r"===JSON START===\s*(.*?)\s*\\?===JSON END===", text, re.S)
    body = m.group(1) if m else text
    body = body.strip().strip("`")
    if body.startswith("json"):
        body = body[4:]
    return body.strip()


def atomic_json(path, data):
    path = pathlib.Path(path)
    fd, tmp = tempfile.mkstemp(prefix=".wmm-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def split(raw_text, out, seen_path=None, replay=False):
    out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True)
    rep = {"status": None, "sha256": None, "date": None, "countries": 0, "hazard": False, "directory": 0, "errors": []}
    body = extract(raw_text or "")
    if not body:
        rep["status"] = "NODATA"; return finish(out, rep)
    rep["sha256"] = hashlib.sha256(body.encode("utf-8")).hexdigest()
    seen = {}
    if seen_path and pathlib.Path(seen_path).exists():
        try: seen = json.loads(pathlib.Path(seen_path).read_text(encoding="utf-8"))
        except Exception: seen = {}
    if not isinstance(seen, dict):
        seen = {}
    if rep["sha256"] in seen and not replay:
        rep["status"] = "DUPLICATE"; rep["date"] = seen[rep["sha256"]]
        rep["stage"] = "SPLIT_ONLY"
        rep["recovery"] = "Use --replay with the same source in a clean private staging directory after downstream failure."
        return finish(out, rep)
    try:
        try:
            d = json.loads(body)
        except json.JSONDecodeError:
            # Google 문서 텍스트 내보내기가 붙이는 마크다운 이스케이프(\[ \] \_ 등)를 벗긴다. JSON 이스케이프(\" \\ \n)는 그대로.
            # 2026-12-02: \& \' \< \$ \% \@ 등도 붙어 SCHEMA_FAIL 이 반복 → JSON 이 허용하지 않는 '\x' 는 모두 벗긴다(\\ 쌍은 보존).
            d = json.loads(re.sub(r'\\\\|\\([^"\\/bfnrtu])', lambda m: m.group(0) if m.group(0) == "\\\\" else m.group(1), body.rstrip("\\").strip()))
    except Exception as e:
        rep["status"] = "SCHEMA_FAIL"; rep["errors"].append(f"JSON 읽기 실패: {str(e)[:80]}"); return finish(out, rep)
    if not isinstance(d, dict) or d.get("kind") != "wmm_govradar_daily":
        rep["errors"].append("kind 가 wmm_govradar_daily 아님")
    if not isinstance(d, dict):
        rep["status"] = "SCHEMA_FAIL"; return finish(out, rep)
    date = str(d.get("date", ""))
    try:
        if not DATE.fullmatch(date) or datetime.date.fromisoformat(date) > datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).date():
            raise ValueError("invalid or future")
    except ValueError:
        rep["errors"].append("date 형식 오류 또는 미래 날짜(YYYY-MM-DD)")
    rep["date"] = date
    c = d.get("country") or {}
    if not isinstance(c, dict) or not isinstance(c.get("countries", {}), dict) or not isinstance(c.get("tr", {}), dict) or not isinstance(c.get("tenders", []), list):
        rep["errors"].append("country 형식 오류(countries·tr·tenders)")
    for section in ("hazard", "official_directory_updates"):
        if d.get(section) is not None and not isinstance(d[section], dict):
            rep["errors"].append(section + " must be an object")
    if rep["errors"]:
        rep["status"] = "SCHEMA_FAIL"; return finish(out, rep)
    ymd = date.replace("-", "")
    countries = c.get("countries") or {}
    if countries:
        cdir = out / "country"; cdir.mkdir(exist_ok=True)
        tr = {L: (c.get("tr") or {}).get(L, {}) for L in LANGS}
        atomic_json(cdir / f"GPT_COUNTRY_{ymd}.json", {"kind": "country", "date": date, "by": d.get("by", "ChatGPT"), "countries": countries, "tr": tr,
                   "tenders": c.get("tenders") or []})
    rep["countries"] = len(countries)
    hz = d.get("hazard") or {}
    if hz.get("summary_ko") or hz.get("hotspots") or hz.get("disasters"):
        hdir = out / "hazard"; hdir.mkdir(exist_ok=True)
        atomic_json(hdir / f"GPT_HAZARD_{ymd}.json", hz)
        rep["hazard"] = True
    od = d.get("official_directory_updates") or {}
    n = sum(len(v or {}) for v in od.values() if isinstance(v, dict))
    if n:
        ddir = out / "directory"; ddir.mkdir(exist_ok=True)
        atomic_json(ddir / f"DIR_{ymd}.json", od)
    rep["directory"] = n
    rep["notes"] = d.get("notes") or {}
    rep["status"] = "SPLIT_OK" if (countries or rep["hazard"] or n) else "NODATA"
    rep["stage"] = "SPLIT_ONLY" if rep["status"] == "SPLIT_OK" else "NODATA"
    rep["replayed"] = bool(replay)
    finish(out, rep)
    if seen_path and rep["status"] == "SPLIT_OK":
        seen[rep["sha256"]] = date
        atomic_json(seen_path, seen)
    return rep


def finish(out, rep):
    atomic_json(pathlib.Path(out) / "split_report.json", rep)
    return rep


if __name__ == "__main__":
    a = [x for x in sys.argv[1:]]
    replay = "--replay" in a
    if replay:
        a.remove("--replay")
    seen = None
    if "--seen" in a:
        i = a.index("--seen"); seen = a[i + 1]; del a[i:i + 2]
    text = pathlib.Path(a[0]).read_text(encoding="utf-8") if pathlib.Path(a[0]).exists() else ""
    r = split(text, a[1], seen, replay=replay)
    print(json.dumps({k: r[k] for k in ("status", "date", "countries", "hazard", "directory", "errors")}, ensure_ascii=False))

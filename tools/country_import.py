"""scratch 조사 묶음 {ISO:{...}} -> export/countries/{ISO}.json (기존 risk 등 보존 후 병합)"""
import json, sys, pathlib, datetime
import os, re
TODAY = os.environ.get("CI_DATE") or (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).strftime("%Y-%m-%d")  # CI_DATE: country_overlay 가 조사일을 유지
D = pathlib.Path(__file__).resolve().parent.parent / "export" / "countries"
RD = D.parent / "regions"  # 자치·특별지역(코드에 "-", 예: PH-BARMM)은 regions 에 저장, parent·type·status 보존
def merge_partial(previous, incoming):
    """Preserve omitted subfields in partial metadata updates."""
    if not isinstance(previous, dict) or not isinstance(incoming, dict):
        return incoming
    return {**previous, **{k: merge_partial(previous.get(k), v) for k, v in incoming.items()}}


with open(sys.argv[1], encoding="utf-8") as source_fp:
    input_rows = json.load(source_fp)
if not isinstance(input_rows, dict):
    raise ValueError("INVALID_COUNTRY_BUNDLE")
for iso, v in input_rows.items():
    if not isinstance(iso, str) or not re.fullmatch(r"[A-Z]{2}(?:-[A-Z0-9]{2,6})?", iso):
        raise ValueError("INVALID_COUNTRY_CODE")
    if not isinstance(v, dict):
        raise ValueError("INVALID_COUNTRY_ROW")
    f = (RD if "-" in iso else D) / f"{iso}.json"
    previous_exists = f.exists()
    if previous_exists:
        with f.open(encoding="utf-8") as fp:
            d = json.load(fp)
    else:
        d = {}

    # A scheduled re-check is not a new fact. Ignore editorial date, run
    # history and default UI markers when deciding if a country truly changed.
    # Do this BEFORE mutating risk or appending a history record.
    if previous_exists:
        volatile = {"asof", "updated", "history", "isNew", "checked",
                    "_change", "_change_en"}

        def meaningful(value):
            if isinstance(value, dict):
                return {key: meaningful(item) for key, item in value.items()
                        if key not in volatile}
            if isinstance(value, list):
                return [meaningful(item) for item in value]
            return value

        modified = False
        for field, incoming in v.items():
            if field in volatile or field == "tenders":
                continue  # Tenders are managed by official feed collectors.
            old = d.get(field)
            # All nested partial records (including 'en') preserve omitted
            # subfields; an 'en.asof' heartbeat cannot erase summary and
            # cannot by itself pretend to be a newly researched country.
            if meaningful(old) != meaningful(merge_partial(old, incoming)):
                modified = True
                break
        if not modified:
            print(iso, "SKIP_NO_SUBSTANTIVE_CHANGE")
            continue

    risk = d.get("risk") or {}
    if "risk" in v:
        incoming_risk = dict(v.pop("risk"))
        checked = incoming_risk.pop("checked", None)
        risk.update(incoming_risk)
        # A country refresh is not evidence of a separate risk-source check.
        if isinstance(checked, str):
            try:
                date = datetime.date.fromisoformat(checked)
                previous = risk.get("checked") or ""
                if date.isoformat() == checked and checked <= TODAY and checked >= previous:
                    risk["checked"] = checked
            except ValueError:
                pass
    risk.setdefault("level", "low")
    for k in ("conflict", "disaster", "epidemic"): risk.setdefault(k, [])
    ren = d.get("risk_en") or {}
    if "risk_en" in v: ren.update(v.pop("risk_en"))
    for k in ("conflict", "disaster", "epidemic"): ren.setdefault(k, [])
    was = bool(d.get("agenda")); v.pop("tenders", None)
    # Partial English metadata must not replace a previously verified
    # translation; no new source evidence is implied by the date alone.
    if isinstance(v.get("en"), dict) and isinstance(d.get("en"), dict):
        v["en"] = merge_partial(d["en"], v["en"])
    d.update(v); d["risk"] = risk; d["risk_en"] = ren
    for k in ("projects", "tenders", "oda", "krwins", "krsupport", "events"): d.setdefault(k, [])
    for b in d.get("biz", []): b.setdefault("isNew", True)
    d["updated"] = TODAY
    d["history"] = (d.get("history") or []) + [({"date": TODAY, "change": v.get("_change") or "정기 갱신: 정부 과제·지도자·예산·위험 재확인", "en": v.get("_change_en") or "Regular update: agenda, leaders, budget and risks rechecked"} if was else {"date": TODAY, "change": "첫 조사: 정부 과제·지도자·예산·위험 정리", "en": "First review: government agenda, leaders, budget and risks"})]
    d.pop("_change", None); d.pop("_change_en", None)
    with f.open("w", encoding="utf-8") as fp:
        json.dump(d, fp, ensure_ascii=False, indent=1)
    print(iso, "ok", len(d.get("agenda", [])))

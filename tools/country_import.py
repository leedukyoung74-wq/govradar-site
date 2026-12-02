"""scratch 조사 묶음 {ISO:{...}} -> export/countries/{ISO}.json (기존 risk 등 보존 후 병합)"""
import json, sys, pathlib, datetime
import os
TODAY = os.environ.get("CI_DATE") or (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).strftime("%Y-%m-%d")  # CI_DATE: country_overlay 가 조사일을 유지
D = pathlib.Path(__file__).resolve().parent.parent / "export" / "countries"
RD = D.parent / "regions"  # 자치·특별지역(코드에 "-", 예: PH-BARMM)은 regions 에 저장, parent·type·status 보존
for iso, v in json.load(open(sys.argv[1], encoding="utf-8")).items():
    f = (RD if "-" in iso else D) / f"{iso}.json"
    previous_exists = f.exists()
    d = json.load(open(f, encoding="utf-8")) if previous_exists else {}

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
            if field in ("risk", "risk_en") and isinstance(incoming, dict):
                # Preserve previous risk subfields, then compare only real
                # content changes (not a new checked heartbeat).
                incoming = {**(old if isinstance(old, dict) else {}), **incoming}
            if meaningful(old) != meaningful(incoming):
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
    d.update(v); d["risk"] = risk; d["risk_en"] = ren
    for k in ("projects", "tenders", "oda", "krwins", "krsupport", "events"): d.setdefault(k, [])
    for b in d.get("biz", []): b.setdefault("isNew", True)
    d["updated"] = TODAY
    d["history"] = (d.get("history") or []) + [({"date": TODAY, "change": v.get("_change") or "정기 갱신: 정부 과제·지도자·예산·위험 재확인", "en": v.get("_change_en") or "Regular update: agenda, leaders, budget and risks rechecked"} if was else {"date": TODAY, "change": "첫 조사: 정부 과제·지도자·예산·위험 정리", "en": "First review: government agenda, leaders, budget and risks"})]
    d.pop("_change", None); d.pop("_change_en", None)
    json.dump(d, open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(iso, "ok", len(d.get("agenda", [])))

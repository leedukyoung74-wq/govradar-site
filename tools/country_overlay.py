#!/usr/bin/env python3
"""검사를 통과한 나라 자료를 예약 작업 사이에 안전하게 넘긴다(2026-11-29).
- save <d1.json> <d1_tr.json>: 통과분을 마스터 키로 암호화해 data 브랜치 m/country_ready/<시각>.json 에 올린다(회원 전용 내용이 공개되지 않게).
- apply: 게시 준비(daily_setup) 때 금고를 푼 뒤 쌓인 통과분을 날짜 순으로 export/·src/i18n_data 에 반영한다.
  금고에 같은 날짜 이후 자료가 이미 있으면 그 나라는 건너뛴다(더 새 자료를 덮지 않음).
게시(빌드)는 13:37·18:37 자동 게시가 한다. 키는 어디에도 출력하지 않는다."""
import base64, datetime, json, os, re, secrets, subprocess, sys, tempfile
from pathlib import Path
from inbox_check import check_country, LANGS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEY = os.path.join(ROOT, "private", "master.key")
DIR = os.path.join(ROOT, "data_branch", "m", "country_ready")


def aes():
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    return AESGCM(base64.b64decode(open(KEY).read().strip()))


def kst():
    return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))


def research_day(value, envelope_day):
    """Never substitute encryption/storage time for a missing research date."""
    if not isinstance(value, dict):
        raise ValueError("INVALID_ROW")
    day = value.get("asof")
    if not isinstance(day, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", day):
        raise ValueError("INVALID_RESEARCH_DATE")
    if datetime.date.fromisoformat(day) > datetime.date.fromisoformat(envelope_day):
        raise ValueError("FUTURE_RESEARCH_DATE")
    en = value.get("en")
    if isinstance(en, dict) and en.get("asof") not in (None, day):
        raise ValueError("TRANSLATION_DATE_MISMATCH")
    return day


def translated_record(row):
    """Mirror tr_import.py's public translation fields for no-change detection."""
    return {
        "summary": row["s"],
        "leader": row["l"],
        "agenda": row["a"],
        "needs": row["n"],
        "biz": [
            dict({"title": title},
                 **({"why": row["w"][i]} if i < len(row.get("w") or []) and row["w"][i] else {}),
                 **({"target": row["t"][i]} if i < len(row.get("t") or []) and row["t"][i] else {}))
            for i, title in enumerate(row["b"])
        ],
    }


def apply_row(iso, value, tr, day):
    if not re.fullmatch(r"[A-Z]{2}(?:-[A-Z0-9]{2,6})?", iso):
        raise ValueError("INVALID_ISO")
    if check_country(iso, value, tr, net=False):
        raise ValueError("STRUCTURAL_QA_FAIL")
    for lang in LANGS:
        row = tr[lang][iso]
        if not all(isinstance(row.get(k), str) and row[k].strip() for k in ("s", "l")):
            raise ValueError("TRANSLATION_TEXT_MISSING")
    current = Path(ROOT) / "export" / ("regions" if "-" in iso else "countries") / (iso + ".json")
    # Existing catalogue membership only; no unknown country creation.
    if not current.is_file():
        raise ValueError("MISSING_BASE_RECORD")
    existing = json.loads(current.read_text(encoding="utf-8"))
    old = existing.get("updated") or ""
    # A second verified update on the same day may contain new facts.
    # Strictly newer dates are protected; equality is resolved by the importer's
    # substantive-content comparison to avoid date-only refreshes.
    if old and datetime.date.fromisoformat(old) > datetime.date.fromisoformat(day):
        return "SKIPPED_SAME_OR_NEWER"
    targets = [current] + [Path(ROOT) / "src" / "i18n_data" / lang / (iso + ".json") for lang in LANGS]
    backups = {p: p.read_bytes() if p.exists() else None for p in targets}
    try:
        with tempfile.TemporaryDirectory() as t:
            a = Path(t) / "d1.json"
            a.write_text(json.dumps({iso:value}, ensure_ascii=False), encoding="utf-8")
            importer = subprocess.run(
                [sys.executable, os.path.join(ROOT, "tools", "country_import.py"), str(a)],
                check=True, env={**os.environ, "CI_DATE": day},
                stdout=subprocess.PIPE, text=True)
            # Preserve the country update timestamp when there is no genuine
            # national fact change, but still allow real corrected translations.
            skipped = f"{iso} SKIP_NO_SUBSTANTIVE_CHANGE" in (getattr(importer, "stdout", "") or "").splitlines()
            if skipped:
                translation_diff = False
                for lang in LANGS:
                    prior = targets[1 + LANGS.index(lang)]
                    try:
                        actual = json.loads(prior.read_text(encoding="utf-8")) if prior.exists() else None
                    except (ValueError, OSError, UnicodeError):
                        actual = None
                    if actual != translated_record(tr[lang][iso]):
                        translation_diff = True
                        break
                if not translation_diff:
                    return "SKIPPED_NO_SUBSTANTIVE_CHANGE"
            for lang in LANGS:
                b = Path(t) / ("tr_" + lang + ".json")
                b.write_text(json.dumps({iso:tr[lang][iso]}, ensure_ascii=False), encoding="utf-8")
                subprocess.run([sys.executable, os.path.join(ROOT, "tools", "tr_import.py"), lang, str(b)], check=True, stdout=subprocess.DEVNULL)
            refreshed = json.loads(current.read_text(encoding="utf-8"))
            if skipped:
                # Translating does not renew the official-country evidence date.
                if refreshed.get("updated") != old:
                    raise ValueError("TRANSLATION_ONLY_CHANGED_COUNTRY_DATE")
            elif refreshed.get("updated") != day:
                raise ValueError("LOCAL_READBACK_MISMATCH")
    except Exception:
        for target, data in backups.items():
            if data is None:
                target.unlink(missing_ok=True)
            else:
                target.write_bytes(data)
        raise
    return "TRANSLATION_ONLY_APPLIED" if skipped else "APPLIED_LOCAL"


def save(d1p, trp):
    d1 = json.load(open(d1p, encoding="utf-8"))
    tr = json.load(open(trp, encoding="utf-8")) if os.path.exists(trp) else {}
    if not d1:
        print("country_overlay: 저장할 나라 없음"); return 0
    now = kst()
    for iso, value in d1.items():
        research_day(value, now.date().isoformat())
        if check_country(iso, value, tr, net=False):
            raise ValueError("STRUCTURAL_QA_FAIL")
    payload = json.dumps({"date": now.date().isoformat(), "saved_at": now.isoformat(), "d1": d1, "tr": tr}, ensure_ascii=False).encode("utf-8")
    iv = secrets.token_bytes(12)
    os.makedirs(DIR, exist_ok=True)
    name = now.strftime("%Y%m%d-%H%M%S-%f") + ".json"
    json.dump({"iv": base64.b64encode(iv).decode(), "c": base64.b64encode(aes().encrypt(iv, payload, None)).decode(), "n": len(d1)},
              open(os.path.join(DIR, name), "w"))
    db = os.path.join(ROOT, "data_branch")
    msg = f"Country research ready {now:%Y-%m-%d} ({', '.join(sorted(d1))}) — encrypted, applied at next publish"
    subprocess.run(["git", "-C", db, "add", "m/country_ready"], check=True)
    subprocess.run(["git", "-C", db, "-c", "user.name=GOV RADAR bot", "-c", "user.email=noreply@anthropic.com", "commit", "-qm", msg], check=True)
    for _ in range(3):
        if subprocess.run(["git", "-C", db, "push", "-q", "origin", "HEAD:data"]).returncode == 0:
            print(f"country_overlay: {len(d1)}개국 저장 → 다음 자동 게시(13:37·18:37)에 반영"); return 0
        subprocess.run(["git", "-C", db, "pull", "-q", "--rebase", "origin", "data"])
    print("country_overlay: push 실패"); return 1


def apply():
    if not os.path.isdir(DIR):
        print("country_overlay: no queue"); return 0
    files = sorted(f for f in os.listdir(DIR) if f.endswith(".json"))
    if not files:
        print("country_overlay: no queue"); return 0
    if not os.path.exists(KEY):
        print("country_overlay: BLOCKED_KEY"); return 1
    n, failures = 0, 0
    for f in files:
        try:
            j = json.load(open(os.path.join(DIR, f)))
            p = json.loads(aes().decrypt(base64.b64decode(j["iv"]), base64.b64decode(j["c"]), None))
            envelope = p["date"]
            if datetime.date.fromisoformat(envelope) > kst().date():
                raise ValueError("FUTURE_ENVELOPE")
            rows = p["d1"]
            tr = p.get("tr") or {}
            if not isinstance(rows, dict) or not isinstance(tr, dict):
                raise ValueError("INVALID_PAYLOAD")
        except Exception as e:
            failures += 1
            print("country_overlay: BLOCKED_ENVELOPE", type(e).__name__)
            continue
        for iso, value in rows.items():
            try:
                day = research_day(value, envelope)
                status = apply_row(iso, value, tr, day)
                n += status == "APPLIED_LOCAL"
                print("country_overlay:", iso, status)
            except Exception as e:
                failures += 1
                print("country_overlay: BLOCKED_ROW", type(e).__name__)
    print("country_overlay: APPLIED_LOCAL", n, "BLOCKED", failures, "LIVE_NOT_VERIFIED")
    return 1 if failures else 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    sys.exit(save(sys.argv[2], sys.argv[3]) if cmd == "save" else apply() if cmd == "apply" else 2)

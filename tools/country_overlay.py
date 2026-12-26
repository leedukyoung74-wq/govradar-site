#!/usr/bin/env python3
"""검사를 통과한 나라 자료를 예약 작업 사이에 안전하게 넘긴다(2026-11-29).
- save <d1.json> <d1_tr.json>: 통과분을 마스터 키로 암호화해 data 브랜치 m/country_ready/<시각>.json 에 올린다(회원 전용 내용이 공개되지 않게).
- apply: 게시 준비(daily_setup) 때 금고를 푼 뒤 쌓인 통과분을 날짜 순으로 export/·src/i18n_data 에 반영한다.
  금고에 같은 날짜 이후 자료가 이미 있으면 그 나라는 건너뛴다(더 새 자료를 덮지 않음).
게시(빌드)는 13:37·18:37 자동 게시가 한다. 키는 어디에도 출력하지 않는다."""
import base64, datetime, json, os, re, secrets, subprocess, sys, tempfile
from pathlib import Path
from inbox_check import check_country, LANGS
import public_country as pc

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEY = os.path.join(ROOT, "private", "master.key")
DIR = os.path.join(ROOT, "data_branch", "m", "country_ready")
PARTIAL_SAFE = 3


class RollbackFailed(RuntimeError):
    """A row could not be fully restored; abort the entire staging build."""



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


LIVE_REPO = os.path.join(os.path.dirname(ROOT), "govradar-live")   # daily_setup.sh clones the live branch here before the overlay runs
ROW_TRANSFORMED = ("risk", "risk_en", "tenders", "biz")              # fields country_import.py merges or decorates; compared by their own rules below


def _expected_translation(row):
    """Exactly what tools/tr_import.py writes for one language."""
    w, t = row.get("w") or [], row.get("t") or []
    return {"summary": row["s"], "leader": row["l"], "agenda": row["a"], "needs": row["n"],
            "biz": [dict({"title": title}, **({"why": w[i]} if i < len(w) and w[i] else {}), **({"target": t[i]} if i < len(t) and t[i] else {}))
                    for i, title in enumerate(row["b"])]}


def already_published_row(iso, value, tr, envelope_day):
    """Narrow recovery for queue rows that were published BEFORE the research-date rule existed.

    True only when the fetched origin/live country file is this very row in full: same country,
    `updated` equal to the envelope day, and EVERY public field of the row (all top-level fields,
    the English block, business items, risk values and all five translations, field by field)
    identical to what is live. The row is first reduced with the build's own public_view(): the public
    file never carries member-only fields (why, target, ...) or items beyond the free ones, so those
    cannot be compared here. They come from the same encrypted envelope as the public part.
    Re-staging such a row reproduces the public last-good state; it adds no new public content and
    no new date. Any public difference, however small, keeps the row blocked.
    This does NOT verify the research date and must not be used to publish new or changed content.
    """
    if not isinstance(value, dict) or not isinstance(value.get("asof"), str) or not value["asof"].strip():
        return False
    if not re.fullmatch(r"[A-Z]{2}(?:-[A-Z0-9]{2,6})?", iso or "") or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", envelope_day or ""):
        return False
    try:
        raw = subprocess.run(["git", "-C", LIVE_REPO, "show", "origin/live:public/data/c/" + iso + ".json"],
                             check=True, capture_output=True, timeout=60).stdout
        if len(raw) > 2_000_000:
            return False
        live = json.loads(raw.decode("utf-8"))
    except (OSError, ValueError, UnicodeError, subprocess.SubprocessError):
        return False
    if not isinstance(live, dict) or live.get("iso") != iso or live.get("updated") != envelope_day:
        return False
    try:
        for required in ("asof", "summary", "leader", "agenda", "needs", "sources"):
            if not value.get(required):
                return False
        full, value = value, pc.public_view(value)
        for key, want in value.items():
            if key.startswith("_") or key in ROW_TRANSFORMED:
                continue
            if key == "en" and isinstance(want, dict) and isinstance(live.get("en"), dict):
                # the two public tenders are chosen by today's date: they must be tenders of this row, every other field equal
                mine, shown = pc.strip(full["en"]).get("tenders") or [], live["en"].get("tenders") or []
                if any(t not in mine for t in shown) or len(shown) != min(2, len(mine)):
                    return False
                if {k: v for k, v in want.items() if k != "tenders"} != {k: v for k, v in live["en"].items() if k != "tenders"}:
                    return False
                continue
            if key not in live or live[key] != want:           # full source objects (title and url) included
                return False
        strip = lambda items: [{k: v for k, v in b.items() if k != "isNew"} for b in items]
        if "biz" in value and strip(value["biz"]) != strip(live.get("biz") or [{"": None}]):
            return False
        for block in ("risk", "risk_en"):
            for k, v in (value.get(block) or {}).items():
                if (live.get(block) or {}).get(k) != v:
                    return False
        i18n = live.get("i18n")
        if not isinstance(i18n, dict) or not isinstance(tr, dict):
            return False
        for lang in LANGS:
            if i18n.get(lang) != pc.shorten(pc.strip(_expected_translation(tr[lang][iso]))):
                return False
    except (KeyError, TypeError, AttributeError, IndexError):
        return False
    return True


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
    if old and datetime.date.fromisoformat(old) >= datetime.date.fromisoformat(day):
        return "SKIPPED_SAME_OR_NEWER"
    targets = [current] + [Path(ROOT) / "src" / "i18n_data" / lang / (iso + ".json") for lang in LANGS]
    backups = {p: p.read_bytes() if p.exists() else None for p in targets}
    try:
        with tempfile.TemporaryDirectory() as t:
            a = Path(t) / "d1.json"
            a.write_text(json.dumps({iso:value}, ensure_ascii=False), encoding="utf-8")
            subprocess.run([sys.executable, os.path.join(ROOT, "tools", "country_import.py"), str(a)], check=True, env={**os.environ, "CI_DATE": day}, stdout=subprocess.DEVNULL)
            for lang in LANGS:
                b = Path(t) / ("tr_" + lang + ".json")
                b.write_text(json.dumps({iso:tr[lang][iso]}, ensure_ascii=False), encoding="utf-8")
                subprocess.run([sys.executable, os.path.join(ROOT, "tools", "tr_import.py"), lang, str(b)], check=True, stdout=subprocess.DEVNULL)
            if json.loads(current.read_text(encoding="utf-8")).get("updated") != day:
                raise ValueError("LOCAL_READBACK_MISMATCH")
    except Exception:
        failed = False
        for target, data in backups.items():
            try:
                if data is None:
                    target.unlink(missing_ok=True)
                    if target.exists():
                        raise OSError("rollback readback failed")
                else:
                    target.write_bytes(data)
                    if target.read_bytes() != data:
                        raise OSError("rollback readback failed")
            except (OSError, ValueError):
                failed = True
        if failed:
            raise RollbackFailed("ROW_ROLLBACK_NOT_VERIFIED") from None
        raise
    return "APPLIED_LOCAL"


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


# Only fixed internal categories may be logged. Never log raw exception text,
# decrypted envelope names, country content, keys or subprocess arguments.
SAFE_REASONS = {"INVALID_ROW","INVALID_RESEARCH_DATE","FUTURE_RESEARCH_DATE",
    "TRANSLATION_DATE_MISMATCH","INVALID_ISO","STRUCTURAL_QA_FAIL",
    "TRANSLATION_TEXT_MISSING","MISSING_BASE_RECORD","LOCAL_READBACK_MISMATCH",
    "FUTURE_ENVELOPE","INVALID_PAYLOAD"}

def failure_reason(exc):
    if type(exc) is ValueError and len(exc.args)==1 and isinstance(exc.args[0],str) and exc.args[0] in SAFE_REASONS:
        return exc.args[0]
    if isinstance(exc, subprocess.CalledProcessError):
        return "IMPORT_COMMAND_FAILED"
    if isinstance(exc, json.JSONDecodeError):
        return "INVALID_JSON"
    if isinstance(exc, OSError):
        return "IO_FAILED"
    if isinstance(exc, (KeyError, TypeError)):
        return "REQUIRED_FIELD_INVALID"
    return "UNCLASSIFIED_FAILURE"

def safe_iso(iso):
    return iso if isinstance(iso,str) and re.fullmatch(r"[A-Z]{2}(?:-[A-Z0-9]{2,6})?",iso) else "INVALID_ISO"

def apply():
    if not os.path.isdir(DIR):
        print("country_overlay: no queue"); return 0
    files = sorted(f for f in os.listdir(DIR) if f.endswith(".json"))
    if not files:
        print("country_overlay: no queue"); return 0
    if not os.path.exists(KEY):
        print("country_overlay: BLOCKED_KEY"); return 1
    n, failures, kept_rows = 0, 0, 0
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
            print("country_overlay: BLOCKED_ENVELOPE", failure_reason(e))
            continue
        for iso, value in rows.items():
            try:
                kept = False
                try:
                    day = research_day(value, envelope)
                except ValueError as e:
                    # Only the free-text research date case, and only for a row that is already public as-is.
                    if e.args != ("INVALID_RESEARCH_DATE",) or not already_published_row(iso, value, tr, envelope):
                        raise
                    day, kept = envelope, True
                status = apply_row(iso, value, tr, day)
                n += status == "APPLIED_LOCAL"
                kept_rows += kept and status == "APPLIED_LOCAL"
                print("country_overlay:", iso, status + ("_PUBLISHED_ROW_KEPT_DATE_UNVERIFIED" if kept else ""))
            except RollbackFailed:
                print("country_overlay: FATAL_ROW_ROLLBACK")
                raise
            except Exception as e:
                failures += 1
                print("country_overlay: BLOCKED_ROW", safe_iso(iso), failure_reason(e))
    print("country_overlay: APPLIED_LOCAL", n, "BLOCKED", failures, "PUBLISHED_ROWS_KEPT_DATE_UNVERIFIED", kept_rows, "LIVE_NOT_VERIFIED")
    # Distinguish safely isolated row/envelope rejections from a fatal exception.
    # Caller may retain validated local rows only on this explicit status.
    return PARTIAL_SAFE if failures else 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    sys.exit(save(sys.argv[2], sys.argv[3]) if cmd == "save" else apply() if cmd == "apply" else 2)

#!/usr/bin/env python3
"""검사를 통과한 나라 자료를 예약 작업 사이에 안전하게 넘긴다(2026-11-29).
- save <d1.json> <d1_tr.json>: 통과분을 마스터 키로 암호화해 data 브랜치 m/country_ready/<시각>.json 에 올린다(회원 전용 내용이 공개되지 않게).
- apply: 게시 준비(daily_setup) 때 금고를 푼 뒤 쌓인 통과분을 날짜 순으로 export/·src/i18n_data 에 반영한다.
  금고에 같은 날짜 이후 자료가 이미 있으면 그 나라는 건너뛴다(더 새 자료를 덮지 않음).
게시(빌드)는 13:37·18:37 자동 게시가 한다. 키는 어디에도 출력하지 않는다."""
import base64, datetime, json, os, secrets, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEY = os.path.join(ROOT, "private", "master.key")
DIR = os.path.join(ROOT, "data_branch", "m", "country_ready")


def aes():
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    return AESGCM(base64.b64decode(open(KEY).read().strip()))


def kst():
    return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))


def save(d1p, trp):
    d1 = json.load(open(d1p, encoding="utf-8"))
    tr = json.load(open(trp, encoding="utf-8")) if os.path.exists(trp) else {}
    if not d1:
        print("country_overlay: 저장할 나라 없음"); return 0
    now = kst()
    payload = json.dumps({"date": now.date().isoformat(), "d1": d1, "tr": tr}, ensure_ascii=False).encode("utf-8")
    iv = secrets.token_bytes(12)
    os.makedirs(DIR, exist_ok=True)
    name = now.strftime("%Y%m%d-%H%M%S") + ".json"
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
    if not os.path.isdir(DIR) or not os.path.exists(KEY):
        print("country_overlay: 반영할 자료 없음"); return 0
    n = 0
    for f in sorted(os.listdir(DIR)):
        if not f.endswith(".json"):
            continue
        try:
            j = json.load(open(os.path.join(DIR, f)))
            p = json.loads(aes().decrypt(base64.b64decode(j["iv"]), base64.b64decode(j["c"]), None))
        except Exception as e:
            print("country_overlay: 건너뜀", f, type(e).__name__); continue
        day, d1, tr = p["date"], {}, p.get("tr") or {}
        for iso, v in (p.get("d1") or {}).items():
            cur = os.path.join(ROOT, "export", "regions" if "-" in iso else "countries", f"{iso}.json")
            try:
                if json.load(open(cur, encoding="utf-8")).get("updated", "") >= day:
                    continue
            except Exception:
                pass
            d1[iso] = v
        if not d1:
            continue
        with tempfile.TemporaryDirectory() as t:
            a = os.path.join(t, "d1.json"); json.dump(d1, open(a, "w", encoding="utf-8"), ensure_ascii=False)
            subprocess.run([sys.executable, os.path.join(ROOT, "tools", "country_import.py"), a], check=True, env={**os.environ, "CI_DATE": day}, stdout=subprocess.DEVNULL)
            for L, rows in tr.items():
                rows = {k: v for k, v in rows.items() if k in d1}
                if not rows: continue
                b = os.path.join(t, f"tr_{L}.json"); json.dump(rows, open(b, "w", encoding="utf-8"), ensure_ascii=False)
                subprocess.run([sys.executable, os.path.join(ROOT, "tools", "tr_import.py"), L, b], check=True, stdout=subprocess.DEVNULL)
        n += len(d1)
    print(f"country_overlay: {n}개국 반영")
    return 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    sys.exit(save(sys.argv[2], sys.argv[3]) if cmd == "save" else apply() if cmd == "apply" else 2)

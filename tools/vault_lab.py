#!/usr/bin/env python3
"""금고·암호화 자료 격리 점검 및 키 교체 리허설 (2026-12-05, 통합 지시서 20번).

읽기 전용. 어떤 파일도 data/live 브랜치에 쓰지 않고, 새 키는 메모리에서만 만들고 버린다.
키·평문·회원 이메일·코드는 출력하지 않는다(개수·상태·해시 요약만).
사용: WMM_LAB_KEY=<b64> python3 tools/vault_lab.py <site_root> <live_repo> [report.json]
"""
import base64, glob, hashlib, json, os, re, sys, tarfile, io

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes
from cryptography.exceptions import InvalidTag

B = lambda s: base64.b64decode(s)
LANGS = ("ko", "en", "es", "fr", "ar", "vi", "id")


def dec(key, blob):
    return AESGCM(key).decrypt(B(blob["iv"]), B(blob["c"]), None)


def enc(key, pt):
    iv = os.urandom(12)
    return {"iv": base64.b64encode(iv).decode(), "c": base64.b64encode(AESGCM(key).encrypt(iv, pt, None)).decode()}


def kek(code, salt, it):
    return PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=it).derive(code.encode())


def main(site, live, out=None):
    raw = os.environ.get("WMM_LAB_KEY", "").strip()
    if not raw:
        print("STOP: WMM_LAB_KEY missing"); return 2
    K = B(raw); del raw
    m = os.path.join(site, "data_branch", "m")
    R = {"status": "PASS", "groups": {}, "issues": []}

    # 1) 암호문 목록과 기존 키 복호화
    groups = {"vault": [os.path.join(m, "vault.json")],
              "country_ready": sorted(glob.glob(os.path.join(m, "country_ready", "*.json"))),
              "member_files": sorted(p for L in LANGS for p in glob.glob(os.path.join(m, L, "*.json")))}
    plain, manifest = {}, hashlib.sha256()
    for g, paths in groups.items():
        ok = bad = 0
        for p in paths:
            try:
                pt = dec(K, json.load(open(p))); plain[p] = pt; ok += 1
                manifest.update(os.path.relpath(p, m).encode() + b"\0" + hashlib.sha256(pt).digest())
            except Exception:
                bad += 1
        R["groups"][g] = {"files": len(paths), "decrypt_ok": ok, "decrypt_fail": bad}
        if bad or not paths:
            R["issues"].append(f"{g}: decrypt_fail={bad} files={len(paths)}")
    R["plaintext_manifest_sha256"] = manifest.hexdigest()
    per_lang = {L: len(glob.glob(os.path.join(m, L, "*.json"))) for L in LANGS}
    R["member_files_per_language"] = per_lang
    if len(set(per_lang.values())) != 1:
        R["issues"].append("member files count differs by language")

    # 2) 금고 내용(목록만) — 필수 항목 존재
    items = {}
    vp = groups["vault"][0]
    if vp in plain:
        with tarfile.open(fileobj=io.BytesIO(plain[vp]), mode="r:gz") as t:
            names = t.getnames()
        for it in ["export", "private/members.json", "private/tasks.json", "private/foresight_country.json", "src/i18n_data"]:
            items[it] = sum(1 for n in names if n == it or n.startswith(it + "/"))
        items["export/countries"] = sum(1 for n in names if re.fullmatch(r"export/countries/[A-Z]{2}(-[A-Z0-9]{2,5})?\.json", n))
        for it in ("export", "private/members.json"):
            if not items.get(it):
                R["issues"].append("vault missing required item: " + it)
    R["vault_items"] = items

    # 3) 216 대상·7언어 점검 (복원·빌드된 후보 기준, 국가 코드만 출력)
    cand = os.path.join(site, "cf", "public", "data", "c")
    codes = sorted(os.path.basename(p)[:-5] for p in glob.glob(os.path.join(cand, "*.json")))
    codes = [c for c in codes if re.fullmatch(r"[A-Z]{2}(-[A-Z0-9]{2,5})?", c)]
    miss = {L: [] for L in LANGS}
    for c in codes:
        try:
            d = json.load(open(os.path.join(cand, c + ".json")))
        except Exception:
            R["issues"].append("invalid candidate json " + c); continue
        i18n = d.get("i18n") or {}
        for L in LANGS:
            present = (L == "ko" and d.get("summary")) or (L == "en" and (d.get("en") or i18n.get("en"))) or i18n.get(L)
            if not present:
                miss[L].append(c)
    R["coverage"] = {"candidate_codes": len(codes), "expected": 216,
                     "missing_by_language": {L: {"count": len(v), "sample": v[:12]} for L, v in miss.items()}}
    try:
        import subprocess
        names = subprocess.check_output(["git", "-C", live, "ls-tree", "--name-only", "origin/live", "public/data/c/"]).decode().split()
        lcodes = {os.path.basename(n)[:-5] for n in names if n.endswith(".json")}
        R["coverage"]["live_minus_candidate"] = sorted(lcodes - set(codes))[:20]
        R["coverage"]["candidate_minus_live"] = sorted(set(codes) - lcodes)[:20]
    except Exception:
        R["coverage"]["live_compare"] = "UNAVAILABLE"
    if len(codes) != 216:
        R["issues"].append(f"candidate codes {len(codes)} != 216")

    # 4) 회원 열쇠 구조 점검: 회원 코드로 풀리는 키가 금고 키와 같은지(보안 구조 검토)
    members = {}
    mp = os.path.join(site, "private", "members.json")
    if os.path.exists(mp):
        members = json.load(open(mp))
    kj = json.load(open(os.path.join(m, "keys.json")))
    it = int(kj.get("iter", 150000)); wraps = kj.get("keys", {})
    same, unwrap_ok, unwrap_fail = 0, 0, 0
    for _, mem in members.items():
        code = mem.get("code") if isinstance(mem, dict) else None
        if not code:
            continue
        kid = hashlib.sha256(("govradar:" + code).encode()).hexdigest()[:20]
        w = wraps.get(kid)
        if not w:
            continue
        try:
            k2 = AESGCM(kek(code, B(w["s"]), it)).decrypt(B(w["iv"]), B(w["w"]), None); unwrap_ok += 1
            same += k2 == K
        except Exception:
            unwrap_fail += 1
    # 공개 로그이므로 회원 수는 출력하지 않는다(지시서 17: 신청 건수 비공개). 참/거짓만.
    R["member_keys"] = {"all_published_wraps_match_members": unwrap_fail == 0 and unwrap_ok > 0,
                        "member_unwrapped_key_equals_vault_key": bool(same)}
    if same:
        R["issues"].append("SECURITY: member access codes unwrap the same key that encrypts the private vault")

    # 5) 키 교체 리허설 (메모리 전용, 새 키는 버림)
    K2 = os.urandom(32); rk = {"reencrypted": 0, "verified_new_key": 0, "old_key_rejected": 0, "mismatch": 0}
    sample = None
    for p, pt in plain.items():
        b = enc(K2, pt); rk["reencrypted"] += 1
        if dec(K2, b) == pt:
            rk["verified_new_key"] += 1
        else:
            rk["mismatch"] += 1
        try:
            dec(K, b)
        except InvalidTag:
            rk["old_key_rejected"] += 1
        sample = sample or b
    for _, mem in members.items():   # 회원 열쇠 재포장 검증
        code = mem.get("code") if isinstance(mem, dict) else None
        if code:
            s, iv = os.urandom(16), os.urandom(12)
            w = AESGCM(kek(code, s, it)).encrypt(iv, K2, None)
            ok = AESGCM(kek(code, s, it)).decrypt(iv, w, None) == K2
            rk["member_rewrap_all_ok"] = rk.get("member_rewrap_all_ok", True) and ok
    inj = {}
    if sample:
        t = dict(sample); c = bytearray(B(t["c"])); c[0] ^= 1; t["c"] = base64.b64encode(bytes(c)).decode()
        try: dec(K2, t); inj["tampered_ciphertext"] = "NOT_DETECTED"
        except InvalidTag: inj["tampered_ciphertext"] = "detected"
        try: dec(os.urandom(32), sample); inj["wrong_key"] = "NOT_DETECTED"
        except InvalidTag: inj["wrong_key"] = "detected"
        t2 = dict(sample); t2["c"] = t2["c"][: len(t2["c"]) // 2]
        try: dec(K2, t2); inj["truncated"] = "NOT_DETECTED"
        except Exception: inj["truncated"] = "detected"
    del K2
    R["rekey_rehearsal"] = rk; R["failure_injection"] = inj

    # 6) 키 분리 리허설 (지시서 21·22): 운영 금고 키 KV 와 회원 콘텐츠 키 KM 을 따로 만들고(메모리 전용, 폐기),
    #    금고·국가 대기열 → KV, 회원 분석 파일 → KM, 회원 열쇠는 KM 만 포장. 회원 코드로 KV 를 얻을 수 없는지 확인.
    KV, KM = os.urandom(32), os.urandom(32)
    sp = {"vault_side_ok": 0, "member_side_ok": 0, "cross_rejected": 0, "lossless_mismatch": 0}
    mf = set(groups["member_files"])
    for p, pt in plain.items():
        own, other = (KM, KV) if p in mf else (KV, KM)
        b = enc(own, pt)
        if dec(own, b) != pt:
            sp["lossless_mismatch"] += 1
        else:
            sp["member_side_ok" if p in mf else "vault_side_ok"] += 1
        try:
            dec(other, b)
        except InvalidTag:
            sp["cross_rejected"] += 1
    member_gets_vault_key = False
    for _, mem in members.items():
        code = mem.get("code") if isinstance(mem, dict) else None
        if code:
            s, iv = os.urandom(16), os.urandom(12)
            got = AESGCM(kek(code, s, it)).decrypt(iv, AESGCM(kek(code, s, it)).encrypt(iv, KM, None), None)
            member_gets_vault_key = member_gets_vault_key or got == KV
    sp["member_unwrapped_key_equals_vault_key_after_split"] = member_gets_vault_key
    del KV, KM
    R["key_split_rehearsal"] = sp
    if sp["lossless_mismatch"] or sp["cross_rejected"] != len(plain) or member_gets_vault_key:
        R["issues"].append("key split rehearsal failed")
    if rk["mismatch"] or rk["verified_new_key"] != len(plain) or rk["old_key_rejected"] != len(plain) or "NOT_DETECTED" in inj.values():
        R["issues"].append("rekey rehearsal failed")
    del K
    if any(not i.startswith("SECURITY") and "member files count" not in i for i in R["issues"]):
        R["status"] = "FAIL"
    s = json.dumps(R, ensure_ascii=False, indent=1)
    print(s)
    if out:
        open(out, "w").write(s)
    return 0 if R["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))

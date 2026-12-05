"""Encrypted carry-over of non-public working files between sessions (scheduled runs start fresh).
pack:   export/ + private/members.json + private/tasks.json + private/foresight_country.json -> data_branch/m/vault.json (AES-GCM, master key)
unpack: data_branch/m/vault.json -> files (needs private/master.key)"""
import base64, hashlib, io, json, os, secrets, sys, tarfile
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEY = os.path.join(ROOT, "private", "master.key"); OUT = os.path.join(ROOT, "data_branch", "m", "vault.json")
ITEMS = ["export", "private/members.json", "private/tasks.json", "private/foresight_country.json", "src/i18n_data"]   # i18n_data: daily translations (2026-11-17)
k = lambda: AESGCM(base64.b64decode(open(KEY).read().strip()))
MARK = os.path.join(ROOT, "private", ".vault_sha")   # which vault this working folder matches (publish_cf.sh checks it)
def mark(): open(MARK, "w").write(hashlib.sha256(open(OUT, "rb").read()).hexdigest())
def pack():
    # P0 보안(2026-12-05): 회원 명부·업무자료가 든 금고를 공개 data 브랜치에 더 쓰지 않는다. 비공개 저장 전환 전까지 차단.
    if os.environ.get("WMM_PRIVATE_VAULT") != "1":
        print("STOP: public vault write disabled (P0 security). Set WMM_PRIVATE_VAULT=1 only for an approved private target."); sys.exit(3)
    bio = io.BytesIO()
    with tarfile.open(fileobj=bio, mode="w:gz") as t:
        for it in ITEMS:
            p = os.path.join(ROOT, it)
            if os.path.exists(p): t.add(p, arcname=it)
    iv = secrets.token_bytes(12)
    json.dump({"iv": base64.b64encode(iv).decode(), "c": base64.b64encode(k().encrypt(iv, bio.getvalue(), None)).decode()}, open(OUT, "w"))
    mark(); print("packed", os.path.getsize(OUT), "bytes")
def unpack():
    j = json.load(open(OUT)); raw = k().decrypt(base64.b64decode(j["iv"]), base64.b64decode(j["c"]), None)
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as t: t.extractall(ROOT, filter="data")
    mark(); print("unpacked")
if __name__ == "__main__": {"pack": pack, "unpack": unpack}[sys.argv[1]]()

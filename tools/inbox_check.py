"""ChatGPT 조사 파일 무료 검수기 (AI 크레딧 0).

사용: python tools/inbox_check.py <inbox 폴더> <출력 폴더> [--no-net]
 - inbox 폴더의 GPT_COUNTRY_*.json 을 읽어 나라별로 형식·금지어·출처 링크를 검사한다.
 - 출력: <출력>/<이름>.report.json (나라별 PASS/FAIL 와 사유)
         <출력>/<이름>.ready.json  (통과한 나라만: {"d1":{ISO:..}, "tr":{언어:{ISO:..}}, "tenders":[...]})
 - 의미 검수(내용이 출처와 맞는지)는 하지 않는다 — 그건 Claude/ChatGPT 표본 검수 몫.
"""
import datetime, hashlib, json, re, sys, pathlib, urllib.request, ssl, os, tempfile

HANGUL = re.compile(r"[가-힣]")
PHONE = re.compile(r"01[016789][-. ]?\d{3,4}[-. ]?\d{4}")
BANNED = ["수주 보장", "선정 보장", "독점", "유일한", "예언", "prophecy"]
LANGS = ["es", "fr", "ar", "vi", "id"]
REQ = ["asof", "summary", "leader", "agenda", "needs", "biz", "watch", "risk", "sources", "_change", "_change_en", "en"]
ISO = re.compile(r"^[A-Z]{2}(-[A-Z0-9]{2,6})?$")  # 국가 KE 또는 자치·특별지역 PH-BARMM


def texts(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for v in o.values():
            yield from texts(v)
    elif isinstance(o, list):
        for v in o:
            yield from texts(v)


def reach(url, timeout=12):
    """True=열림, False=없음(404/DNS), None=판단불가(403·SSL·시간초과: 봇 차단일 수 있음)"""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 GOV-RADAR-linkcheck"})
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context()) as r:
            return r.status < 400
    except urllib.error.HTTPError as e:
        return False if e.code in (404, 410) else None
    except urllib.error.URLError as e:
        return False if "Name or service not known" in str(e.reason) or "nodename" in str(e.reason) else None
    except Exception:
        return None


def explicit_review_hold(obj):
    """Negative evidence metadata must never be lost in a wrapper.
    Absence is legacy/unknown, not affirmative semantic verification.
    """
    if not isinstance(obj, dict):
        return True
    status = obj.get("status", "")
    if not isinstance(status, str) or status.upper().startswith(("HOLD", "REVIEW_ONLY", "BLOCKED")):
        return True
    if obj.get("schema") == "wmm.research_evidence.v1":
        return True
    if any(obj.get(k) is False for k in ("eligible_for_import", "direct_source_readback",
                                        "direct_readback", "independent_review",
                                        "leader_rechecked", "risk_rechecked")):
        return True
    if (obj.get("publication_date_unverified") is True
            or obj.get("date_type") == "EVENT_DATE_PUBLICATION_UNVERIFIED"
            or obj.get("semantic_review_required") is True
            or obj.get("source_conflicts")):
        return True
    evidence = obj.get("evidence", "")
    if isinstance(evidence, str) and (evidence.endswith("SEARCH_EXTRACT_ONLY")
                                       or "SEMANTIC_REVIEW_PENDING" in evidence):
        return True
    probe = obj.get("direct_probe")
    if isinstance(probe, dict) and probe.get("semantic_review_required") is True:
        return True
    return False


def check_country(iso, v, tr, net=True):
    if not isinstance(v, dict):
        return ["국가 항목은 객체여야 함"]
    why = []
    if explicit_review_hold(v) or ("review" in v and explicit_review_hold(v["review"])):
        why.append("REVIEW_HOLD_NOT_ELIGIBLE_FOR_IMPORT")
    for item in v.get("sources", []) if isinstance(v.get("sources"), list) else []:
        if not isinstance(item, dict) or explicit_review_hold(item):
            why.append("SOURCE_EVIDENCE_HOLD_NOT_ELIGIBLE_FOR_IMPORT")
            break
    if not ISO.match(iso):
        why.append("ISO 코드 형식 아님")
    for k in REQ:
        if k not in v:
            why.append(f"필수 항목 없음: {k}")
    if why:
        return why
    en = v["en"]
    for key in ("agenda", "needs", "biz", "sources"):
        if not isinstance(v[key], list):
            why.append(f"{key} 형식 오류")
    if not isinstance(en, dict):
        why.append("en 형식 오류")
    if not isinstance(v["_change_en"], str):
        why.append("_change_en 형식 오류")
    if why:
        return why
    if any(HANGUL.search(t) for t in texts(en)) or HANGUL.search(v.get("_change_en", "")):
        why.append("en 안에 한글이 있음")
    for k in ("agenda", "needs", "biz"):
        n = len(v[k])
        translated = en.get(k, [])
        if not isinstance(translated, list):
            why.append(f"en.{k} 형식 오류")
        elif len(translated) != n:
            why.append(f"{k} 개수 불일치(한국어 {n}, en {len(translated)})")
    nb = len(v["biz"])
    translations = []
    for L in LANGS:
        lang = tr.get(L) or {}
        t = lang.get(iso) if isinstance(lang, dict) else None
        if not t:
            why.append(f"{L} 번역 없음")
            continue
        if not isinstance(t, dict):
            why.append(f"{L} 번역 형식 오류")
            continue
        translations.append(t)
        for key, n in (("a", len(v["agenda"])), ("n", len(v["needs"])), ("b", nb), ("w", nb), ("t", nb)):
            section = t.get(key, [])
            if not isinstance(section, list):
                why.append(f"{L}.{key} 형식 오류")
            elif len(section) != n:
                why.append(f"{L}.{key} 개수 불일치")
    if not all(isinstance(b, dict) for b in v["biz"]):
        why.append("biz 항목은 객체여야 함")
    elif any(b.get("fit") not in ("high", "medium", "low") for b in v["biz"]):
        why.append("biz.fit 값 오류")
    if not isinstance(v["risk"], dict):
        why.append("risk 형식 오류")
    elif v["risk"].get("level") not in ("high", "medium", "low"):
        why.append("risk.level 값 오류")
    src = [s.get("url", "") for s in v["sources"] if isinstance(s, dict)]
    if len(src) < 2:
        why.append("출처 2개 미만")
    if any(not isinstance(u, str) or not u.startswith("https://") for u in src):
        why.append("https 아닌 출처")
    allt = " ".join(texts(v)) + " " + " ".join(texts(translations))
    for w in BANNED:
        if w in allt:
            why.append(f"금지어: {w}")
    if PHONE.search(allt):
        why.append("휴대폰 번호 형태")
    if net and src and not why:
        res = [reach(u) for u in src]
        if res.count(False) > 0:
            why.append(f"열리지 않는 출처 {res.count(False)}개(404/DNS)")
        if res.count(True) == 0:
            why.append("열리는 출처 0개(모두 차단·시간초과) — 사람 확인 필요")
        elif revised_contract(v.get("asof")) and res.count(None):
            why.append("일부 출처 접근 미확인 — 신규 조사 보류")
    return why


GENERIC_SRC = re.compile(r"^(official )?source ?\d*$|^출처 ?\d*$", re.I)


def quality(v):
    """2026-12-02 품질 관문 — 형식만 맞춘 틀 문장(나라 사실 없음)이 '오늘 갱신'으로 올라가는 것을 막는다."""
    why = []
    ko = [v.get("summary", "")] + list(v.get("agenda") or []) + list(v.get("needs") or []) + list(v.get("watch") or [])
    ko_text = [t for t in ko if isinstance(t, str) and t.strip()]
    if ko_text and sum(1 for t in ko_text if HANGUL.search(t)) < max(1, len(ko_text) // 2):
        why.append("한국어 칸(summary·agenda·needs·watch)이 한국어가 아님")
    whys = [b.get("why", "") for b in v.get("biz") or [] if isinstance(b, dict)]
    if len(whys) >= 2 and len(set(whys)) == 1:
        why.append("biz.why 가 모두 같은 문장(틀 문장)")
    if any(isinstance(sv, dict) and GENERIC_SRC.match(str(sv.get("title", "")).strip()) for sv in v.get("sources") or []):
        why.append("출처 제목이 'Official source 1' 같은 자리표시")
    return why


# 2026-12-02 content-quality layer. It is deliberately scoped to submissions
# dated on/after the new country-quality contract. Legacy reviewed snapshots
# and pre-December unit-test fixtures retain their old schema expectations.
DATE_IN_TEXT = re.compile(
    r"(20\d{2})[-./](\d{1,2})[-./](\d{1,2})|"
    r"(20\d{2})\s*년\s*(\d{1,2})\s*월\s*(\d{1,2})\s*일"
)
NO_CHANGE_TEMPLATES = (
    "공식 원문 기반 조달·정책 진입점 점검",
    "공식 포털 진입점 점검",
    "official-source procurement and policy entry-point review",
)


def revised_contract(asof):
    try:
        return datetime.date.fromisoformat(asof) >= datetime.date(2026, 12, 2)
    except (TypeError, ValueError):
        return False


def submission_quality(iso, v, tr):
    """Offline structural proof only; not proof that a publisher actually changed.

    Keep this explicitly separate from live-source semantic fact checking.
    Source links still require a real readback by the downstream reviewer.
    """
    errors = []
    if not isinstance(v, dict) or not isinstance(tr, dict):
        return ["나라·번역 자료 형식 오류"]
    if not revised_contract(v.get("asof")):
        return errors

    for field in ("summary", "leader", "_change"):
        x = v.get(field)
        if not isinstance(x, str) or not HANGUL.search(x):
            errors.append(f"{field} 한국어 본문 누락")
    for field in ("agenda", "needs", "watch"):
        x = v.get(field)
        if not isinstance(x, list) or not x or any(
            not isinstance(y, str) or not HANGUL.search(y) for y in x
        ):
            errors.append(f"{field} 한국어 항목 누락")
    businesses = v.get("biz")
    if not isinstance(businesses, list) or not 3 <= len(businesses) <= 4:
        errors.append("biz 3~4개 필수")
        businesses = []
    for i, business in enumerate(businesses):
        if not isinstance(business, dict):
            errors.append(f"biz[{i}] 형식 오류")
            continue
        for field in ("title", "why", "target"):
            value = business.get(field)
            if not isinstance(value, str) or not HANGUL.search(value):
                errors.append(f"biz[{i}].{field} 한국어 근거/제목 누락")
    whys = [b.get("why") for b in businesses if isinstance(b, dict) and isinstance(b.get("why"), str)]
    if len(whys) != len(set(whys)):
        errors.append("동일 국가 biz.why 재사용 금지")

    en = v.get("en", {})
    if not isinstance(en, dict):
        errors.append("en 블록 형식 오류")
        en = {}
    for field in ("agenda", "needs", "watch", "biz"):
        val = en.get(field)
        if not isinstance(val, list) or len(val) != len(v.get(field) or []):
            errors.append(f"en.{field} 한국어 개수와 불일치")

    for lang in LANGS:
        layer = tr.get(lang, {})
        item = layer.get(iso) if isinstance(layer, dict) else None
        if not isinstance(item, dict):
            errors.append(f"{lang} {iso} 번역 누락")
            continue
        for short, target in (("s", 1), ("l", 1), ("a", len(v.get("agenda") or [])),
                              ("n", len(v.get("needs") or [])), ("b", len(businesses)),
                              ("w", len(businesses)), ("t", len(businesses))):
            value = item.get(short)
            seq = [value] if short in ("s", "l") else value
            if (not isinstance(seq, list) or len(seq) != target
                    or any(not isinstance(x, str) or not x.strip()
                           or HANGUL.search(x) for x in seq)):
                errors.append(f"{lang}.{short} 번역 길이/언어 오류")
        # w = translated biz[].why, NEVER watch. String identity cannot
        # prove semantics; however a copied watch/agenda/biz-title array
        # demonstrates the wrong mapping and must always fail.
        if isinstance(item.get("w"), list):
            why_list = item["w"]
            if all(isinstance(x, str) for x in why_list) and len(set(why_list)) != len(why_list):
                errors.append(f"{lang}.w 사업별 근거 번역 반복")
            if any(why_list == item.get(field) for field in ("a", "n", "b", "t")):
                errors.append(f"{lang}.w watch/제목/필요와 잘못 대응")

    docs = v.get("sources")
    if not isinstance(docs, list):
        docs = []
    urls, titles = [], []
    for source in docs:
        if not isinstance(source, dict):
            continue
        url, title = source.get("url"), source.get("title")
        if isinstance(url, str):
            urls.append(url)
        if isinstance(title, str):
            titles.append(title.strip())
    if (len(docs) < 2 or len(set(urls)) < 2 or len(titles) < 2
            or len(set(titles)) < 2):
        errors.append("실제 서로 다른 근거 문서 2개 이상 필요")
    official = set(urls)
    for i, business in enumerate(businesses):
        if isinstance(business, dict) and (not isinstance(business.get("basis"), str) or business.get("basis") not in official):
            errors.append(f"biz[{i}].basis가 검증 출처에 없음")

    summary = v.get("summary", "")
    reference = v.get("asof", "")
    try:
        asof = datetime.date.fromisoformat(reference)
    except (TypeError, ValueError):
        errors.append("asof 날짜 오류")
        asof = datetime.date(2026, 12, 2)
    dates = []
    if isinstance(summary, str):
        for match in DATE_IN_TEXT.finditer(summary):
            try:
                y, m, d = (match.group(1), match.group(2), match.group(3)) if match.group(1) else (
                    match.group(4), match.group(5), match.group(6))
                dates.append(datetime.date(int(y), int(m), int(d)))
            except ValueError:
                continue
    if not any(datetime.timedelta(0) <= asof - x <= datetime.timedelta(days=90) for x in dates):
        errors.append("summary에 최근 90일 날짜·사실 증빙 없음")
    change = v.get("_change", "")
    if (not isinstance(change, str) or len(change.strip()) < 25
            or any(template in change.casefold() for template in NO_CHANGE_TEMPLATES)
            or not re.search(r"\d", change)):
        errors.append("_change 실질 변경사항 불충분(날짜만 갱신 불가)")
    return errors


def sentence_repeats(C):
    """Block identical substantive Korean phrases even across two countries."""
    shared = {}
    for iso, item in C.items():
        if not isinstance(item, dict) or not revised_contract(item.get("asof")):
            continue
        for key in ("agenda", "needs", "watch"):
            for phrase in (item.get(key) if isinstance(item.get(key), list) else []):
                if isinstance(phrase, str) and phrase.strip():
                    shared.setdefault(phrase.strip(), set()).add(iso)
        for business in (item.get("biz") if isinstance(item.get("biz"), list) else []):
            if isinstance(business, dict) and isinstance(business.get("why"), str):
                shared.setdefault(business["why"].strip(), set()).add(iso)
    return {iso for group in shared.values() if len(group) >= 2 for iso in group}


def template_repeats(C):
    """같은 파일 안 여러 나라가 같은 agenda·needs·watch 를 쓰면 틀 반복으로 본다."""
    sig = {}
    for iso, v in C.items():
        if isinstance(v, dict):
            k = json.dumps([v.get("agenda"), v.get("needs"), v.get("watch")], ensure_ascii=False, sort_keys=True)
            sig.setdefault(k, []).append(iso)
    return {iso for isos in sig.values() if len(isos) >= 3 for iso in isos}   # 3개국 이상 똑같으면 틀 반복


def atomic_json(path, payload):
    """Publish a complete JSON file or leave the destination unchanged."""
    path = pathlib.Path(path)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix="." + path.name + ".", suffix=".tmp", delete=False) as f:
            tmp = pathlib.Path(f.name)
            json.dump(payload, f, ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def retry_due(previous, digest, net, ready_path, now):
    """A prior offline verdict or transient link outage is not permanent QA."""
    if not isinstance(previous, dict):
        return True
    if previous.get("sha256") != digest or previous.get("network_checked") is not net:
        return True
    if previous.get("pass", 0) and not ready_path.exists():
        return True
    retry_at = previous.get("retry_after")
    if retry_at:
        try:
            return now >= datetime.datetime.fromisoformat(retry_at)
        except (TypeError, ValueError):
            return True
    return False


def run(inbox, out, net=True, now=None):
    now = now or datetime.datetime.now(datetime.timezone.utc)
    inbox, out = pathlib.Path(inbox), pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    done = []
    for f in sorted(inbox.glob("GPT_COUNTRY_*.json")):
        name = f.stem
        report_path = out / f"{name}.report.json"
        ready_path = out / f"{name}.ready.json"
        # Same-day corrected documents keep their filename. Re-evaluate by content,
        # not by the existence of yesterday's/earlier review verdict.
        try:
            raw = f.read_bytes()
        except OSError as e:
            ready_path.unlink(missing_ok=True)
            rep = {"file": f.name, "sha256": None, "countries": {}, "error": f"INPUT_READ_FAILED: {type(e).__name__}",
                   "network_checked": net, "checked_at": now.isoformat(), "retry_after": None}
            atomic_json(report_path, rep)
            done.append(rep)
            continue
        digest = hashlib.sha256(raw).hexdigest()
        if report_path.exists():
            try:
                previous = json.loads(report_path.read_text(encoding="utf-8"))
                if not retry_due(previous, digest, net, ready_path, now):
                    continue
            except (OSError, ValueError, TypeError):
                pass  # Damaged/old report: re-run from source.
        # Fail closed: a changed file that fails QA must not leave its former
        # ready artifact eligible for a downstream importer.
        if ready_path.exists():
            ready_path.unlink()
        rep = {"file": f.name, "sha256": digest, "countries": {}, "error": None,
               "network_checked": net, "checked_at": now.isoformat(), "retry_after": None}
        try:
            j = json.loads(raw.decode("utf-8"))
            if not isinstance(j, dict):
                raise ValueError("submission must be an object")
            review = j.get("review", {})
            if not isinstance(review, dict):
                raise ValueError("invalid review metadata")
            if explicit_review_hold(j) or explicit_review_hold(review):
                raise ValueError("REVIEW_HOLD_NOT_ELIGIBLE_FOR_IMPORT")
            C, tr = j["countries"], j.get("tr", {})
            if not isinstance(C, dict) or not isinstance(tr, dict):
                raise ValueError("countries·tr는 객체여야 함")
        except Exception as e:
            rep["error"] = f"JSON 읽기 실패: {e}"
            atomic_json(report_path, rep)
            done.append(rep)
            continue
        ready = {"d1": {}, "tr": {L: {} for L in LANGS}, "tenders": []}
        rep_tpl = template_repeats(C) | sentence_repeats(C)
        for iso, v in C.items():
            why = check_country(iso, v, tr, net)
            if isinstance(v, dict) and not why:
                why += quality(v)
                why += submission_quality(iso, v, tr)
            if iso in rep_tpl:
                why.append("다른 나라와 agenda·needs·watch 가 똑같음(틀 반복)")
            # A temporarily unreachable source may recover; keep the failed
            # row out of ready, but retry identical input after one hour.
            if net and any("열리는 출처 0개" in reason or "열리지 않는 출처" in reason or "일부 출처 접근 미확인" in reason for reason in why):
                rep["retry_after"] = (now + datetime.timedelta(hours=1)).isoformat()
            rep["countries"][iso] = {"verdict": "PASS" if not why else "FAIL", "why": why}
            if not why:
                ready["d1"][iso] = v
                for L in LANGS:
                    ready["tr"][L][iso] = tr[L][iso]
        ok = set(ready["d1"])
        for t in j.get("tenders", []):
            if isinstance(t, list) and len(t) == 8 and t[0] in ok and str(t[4]).startswith("https://"):
                ready["tenders"].append(t)
        # Do not emit a ready artifact if the source changed while validation ran.
        try:
            unchanged = f.read_bytes() == raw
        except OSError:
            unchanged = False
        if not unchanged:
            rep["error"] = "INPUT_CHANGED_DURING_CHECK"
            rep["countries"] = {}
            rep["pass"] = 0
            rep["fail"] = len(C)
            rep["retry_after"] = now.isoformat()
            atomic_json(report_path, rep)
            done.append(rep)
            continue
        rep["pass"] = len(ok)
        rep["fail"] = len(C) - len(ok)
        atomic_json(report_path, rep)
        if ok:
            atomic_json(ready_path, ready)
        done.append(rep)
    return done


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    r = run(a[0], a[1], net="--no-net" not in sys.argv)
    for x in r:
        print(x["file"], "PASS", x.get("pass", 0), "FAIL", x.get("fail", 0), x["error"] or "")
    if not r:
        print("새 파일 없음")

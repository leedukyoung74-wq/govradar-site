#!/usr/bin/env python3
"""Read-only guard: do not silently delete or roll back existing public country briefs.

Compare a candidate static export against the fetched GitHub origin/live country JSON
objects. No network, private vault access, or writes. This does NOT verify facts.
"""
import argparse
import datetime as dt
import json
from pathlib import Path
import re
import subprocess
import sys

ISO = r"[A-Z]{2}(?:-[A-Z0-9]{2,6})?"
COUNTRY = re.compile(r"^public/data/c/(" + ISO + r")\.json$")
DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MAX_FILE = 2_000_000

def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True).stdout

def read_json(raw):
    if len(raw) > MAX_FILE:
        raise ValueError("oversized JSON")
    value = json.loads(raw.decode("utf-8"))
    if not isinstance(value, dict):
        raise ValueError("country file must be object")
    return value

def parsed_day(value):
    if not isinstance(value, str) or not DAY.fullmatch(value):
        return None
    try:
        return dt.date.fromisoformat(value)
    except ValueError:
        return None

def audit(candidate, repository, ref="origin/live", minimum=216):
    candidate = Path(candidate).resolve()
    repository = Path(repository).resolve()
    result = {"status": "BLOCKED", "scope": "RELEASE_PARITY_ONLY_NOT_OFFICIAL_FACT_QA",
              "candidate": str(candidate), "baseline": ref,
              "baselineCountryFiles": 0, "candidateCountryFiles": 0, "issues": []}
    issues = result["issues"]
    if not (candidate / "data" / "c").is_dir() or not repository.is_dir():
        issues.append("MISSING_CANDIDATE_COUNTRY_DIRECTORY_OR_GIT_REPO")
        return result
    try:
        names = git(repository, "ls-tree", "-r", "--name-only", ref, "--", "public/data/c").decode("utf-8").splitlines()
    except (OSError, subprocess.CalledProcessError, UnicodeError):
        issues.append("CANNOT_READ_FETCHED_LIVE_BASELINE")
        return result
    codes = {m.group(1) for name in names if (m := COUNTRY.fullmatch(name))}
    result["baselineCountryFiles"] = len(codes)
    output = {p.stem for p in (candidate / "data" / "c").glob("*.json") if re.fullmatch(ISO, p.stem)}
    result["candidateCountryFiles"] = len(output)
    if len(codes) < minimum:
        issues.append("BASELINE_TOO_SMALL_OR_NOT_FETCHED")
        return result
    missing = sorted(codes - output)
    if missing:
        issues.append("REMOVED_COUNTRY_FILES:" + ",".join(missing[:30]))
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date()
    for iso in sorted(codes & output):
        try:
            previous = read_json(git(repository, "show", f"{ref}:public/data/c/{iso}.json"))
            proposed = read_json((candidate / "data" / "c" / (iso + ".json")).read_bytes())
        except (OSError, ValueError, UnicodeError, subprocess.CalledProcessError):
            issues.append("INVALID_OR_MISSING_COUNTRY_JSON:" + iso)
            continue
        if previous.get("iso") != iso or proposed.get("iso") != iso:
            issues.append("COUNTRY_ISO_MISMATCH:" + iso)
            continue
        old_date, new_date = parsed_day(previous.get("updated")), parsed_day(proposed.get("updated"))
        if old_date and (not new_date or new_date < old_date):
            issues.append("COUNTRY_DATE_ROLLBACK:" + iso)
        if not new_date:
            issues.append("COUNTRY_INVALID_DATE:" + iso)
        if new_date and new_date > today:
            issues.append("COUNTRY_FUTURE_DATE:" + iso)
        for field in ("summary", "agenda", "biz", "needs", "watch", "sources", "en", "i18n", "leader", "parent"):
            old_value, new_value = previous.get(field), proposed.get(field)
            if old_value and not new_value:
                issues.append("COUNTRY_CONTENT_REMOVED:" + iso + ":" + field)
        # A nonempty i18n object alone does not prove that its existing locales
        # survived. Protect each previously present locale and top-level field.
        old_i18n, new_i18n = previous.get("i18n"), proposed.get("i18n")
        if isinstance(old_i18n, dict):
            for lang, old_payload in sorted(old_i18n.items()):
                if not isinstance(old_payload, dict) or not old_payload:
                    continue
                new_payload = new_i18n.get(lang) if isinstance(new_i18n, dict) else None
                if not isinstance(new_payload, dict) or not new_payload:
                    issues.append("COUNTRY_LOCALE_REMOVED:" + iso + ":" + lang)
                    continue
                for field, value in sorted(old_payload.items()):
                    if value and not new_payload.get(field):
                        issues.append("COUNTRY_LOCALE_FIELD_REMOVED:" + iso + ":" + lang + ":" + field)
    result["status"] = "PASS" if not issues else "BLOCKED"
    result["candidateHasNoCountryLoss"] = not missing and not issues
    return result

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--candidate", required=True)
    p.add_argument("--baseline-repo", required=True)
    p.add_argument("--baseline-ref", default="origin/live")
    p.add_argument("--min-baseline", type=int, default=216)
    args = p.parse_args(argv)
    if args.min_baseline < 1:
        p.error("--min-baseline must be positive")
    report = audit(args.candidate, args.baseline_repo, args.baseline_ref, args.min_baseline)
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    return 0 if report["status"] == "PASS" else 1

if __name__ == "__main__":
    sys.exit(main())

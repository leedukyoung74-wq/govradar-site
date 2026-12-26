#!/usr/bin/env python3
"""Never let a full publish wipe out what was corrected directly on the published site.

A full publish replaces public/ and functions/ with freshly generated files. Between two publishes people also correct the live branch
directly (80 commits between 2026-12-01 and 2026-12-25). For every live file this compares three versions:

    base   what the last full publish generated        live   what is published now        new   what is about to be published

    live == base                          nobody touched it by hand                  -> publish the new file
    live edited, new contains the edit    the correction is already in src           -> publish the new file
    live edited, new lacks the edit       the correction would be lost               -> KEEP the live file and report it
    live file listed in ops/live_edits_superseded.json with this exact content: src corrects it on purpose -> publish the new file
    live only (not generated at all)      a feature added on live                    -> KEEP the live file and report it

Corrections that are kept are remembered in ops/kept_live.json on the live branch, so the next publish still knows about them.
Nothing is downloaded, pushed or deleted here.

    python3 tools/keep_live_edits.py --base DIR --live DIR --new DIR [--check]        each DIR holds public/ and functions/"""
import argparse, collections, hashlib, json, os, re, shutil, sys
ROOTS = ("public", "functions"); MEMORY = os.path.join("ops", "kept_live.json")
SUPERSEDED = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ops", "live_edits_superseded.json")
LOADER = re.compile(r'<script defer src="/assets/wmm-lang\.js(?:\?v=\w+)?"></script>\n?'); VERSION = re.compile(r"(/assets/[\w.-]+)\?v=[0-9a-f]{8}\b")


def files(root):
    out = set()
    for top in ROOTS:
        for d, _, fs in os.walk(os.path.join(root, top)): out |= {os.path.relpath(os.path.join(d, f), root).replace(os.sep, "/") for f in fs}
    return out


def raw(root, rel):
    p = os.path.join(root, *rel.split("/"))
    if not os.path.isfile(p): return None
    with open(p, "rb") as f: return f.read()


def pieces(data, rel):
    """The file as countable pieces: one tag or one line each. Cache-busting numbers and the shared language loader are not content."""
    if data is None: return collections.Counter()
    try: s = data.decode("utf-8")
    except UnicodeDecodeError: s = None
    if s is None or "\0" in s: parts = ["binary " + hashlib.sha256(data).hexdigest()]
    else:
        s = VERSION.sub(r"\1", LOADER.sub("", s)); parts = re.split(r"(?<=>)(?=<)|\n", s) if rel.endswith(".html") else s.split("\n")
    return collections.Counter(hashlib.sha256(x.strip().encode()).hexdigest()[:16] for x in parts if x.strip())


def edit(base, live):
    """What a person changed: pieces that must still be there and pieces that must stay away."""
    return {"add": {k: live[k] for k in live - base}, "drop": {k: live[k] for k in base - live}}


def joined(old, now):
    """An earlier correction that is still waiting, together with what was changed since."""
    out = {"add": dict(old.get("add", {})), "drop": dict(old.get("drop", {}))}
    for k, n in now["add"].items(): out["add"][k] = n; out["drop"].pop(k, None)
    for k, n in now["drop"].items(): out["drop"][k] = n; out["add"].pop(k, None)
    return out


def contains(new, e): return all(new[k] >= n for k, n in e["add"].items()) and all(new[k] <= n for k, n in e["drop"].items())


def decide(base_dir, live_dir, new_dir, superseded=SUPERSEDED):
    gone = json.load(open(superseded, encoding="utf-8")) if os.path.isfile(superseded) else {}
    memory = os.path.join(live_dir, MEMORY); old = json.load(open(memory, encoding="utf-8"))["files"] if os.path.isfile(memory) else {}
    base, live, new = files(base_dir), files(live_dir), files(new_dir); kept, count = {}, collections.Counter()
    if len(base) < 100 or len(live) < 100 or len(new) < 100: raise SystemExit("keep_live_edits: a version is missing or nearly empty (base %d, live %d, new %d)" % (len(base), len(live), len(new)))
    for rel in sorted(live):
        L, N = raw(live_dir, rel), raw(new_dir, rel)
        if N == L: count["same"] += 1; continue
        if N is None: kept[rel] = {"why": "live only"}; count["kept: live only"] += 1; continue
        if gone.get(rel, {}).get("live") == hashlib.sha256(L).hexdigest(): count["new: src corrects live on purpose"] += 1; continue
        B, l, n = raw(base_dir, rel), pieces(L, rel), pieces(N, rel)
        e = joined(old[rel], edit(pieces(B, rel), l)) if rel in old and "add" in old[rel] else edit(pieces(B, rel), l)
        if B is None and rel not in old: kept[rel] = dict(e, why="added on live, src has a different version"); count["kept: added on live"] += 1
        elif not e["add"] and not e["drop"]: count["new: not edited on live"] += 1
        elif contains(n, e): count["new: src already has the edit"] += 1
        else: kept[rel] = dict(e, why="edited on live, src lacks the edit"); count["kept: edit missing in src"] += 1
    count["new: first time"] = len(new - live)
    return kept, dict(count)


def main(argv=None):
    p = argparse.ArgumentParser(); [p.add_argument(x, required=True) for x in ("--base", "--live", "--new")]; p.add_argument("--check", action="store_true"); a = p.parse_args(argv)
    kept, count = decide(a.base, a.live, a.new)
    if not a.check:
        for rel in kept:
            to = os.path.join(a.new, *rel.split("/")); os.makedirs(os.path.dirname(to), exist_ok=True); shutil.copyfile(os.path.join(a.live, *rel.split("/")), to)
        os.makedirs(os.path.join(a.new, "ops"), exist_ok=True)
        with open(os.path.join(a.new, MEMORY), "w", encoding="utf-8") as f: json.dump({"note": "Corrections made on live that src does not have yet. Written by tools/keep_live_edits.py.", "files": kept}, f, ensure_ascii=False, indent=0, sort_keys=True)
    print("keep_live_edits", json.dumps(count, ensure_ascii=False, sort_keys=True)); [print("  KEEP", rel, "-", kept[rel]["why"]) for rel in list(kept)[:60]]
    if len(kept) > 60: print("  ... and %d more" % (len(kept) - 60))
    return 0


if __name__ == "__main__": sys.exit(main())

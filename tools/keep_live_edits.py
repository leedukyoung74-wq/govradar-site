#!/usr/bin/env python3
"""Never let a full publish wipe out what was corrected directly on the published site.

A full publish replaces public/ and functions/ with freshly generated files. Between two publishes people also correct the live branch
directly (80 commits between 2026-12-01 and 2026-12-25). For every file this compares three versions:

    base   what the last full publish generated        live   what is published now        new   what is about to be published

    live == base, still generated         nobody touched it by hand                  -> publish the new file
    live == base, no longer generated     src dropped it on purpose                  -> not copied back (publish_cf.sh stops on every deletion until a person allows it)
    live edited, new contains the edit    the correction is already in src           -> publish the new file
    base has it, live and new do not      taken down on live, src does not make it   -> remembered, so a later publish cannot bring it back
    live edited, new lacks the edit       the correction would be lost               -> KEEP the live file and report it
    only on live                          a file added on live                       -> KEEP the live file and report it
    base and new have it, live does not   a file taken down on live                  -> LEAVE IT OUT and report it
    listed in ops/live_edits_superseded.json with this exact live content            -> src corrects it on purpose, publish the new file

"Contains the edit" is judged by place, never by counting: the change stands between the same neighbours as often as it was made and the old
piece no longer stands there, or it stands next to one of its neighbours and the old pieces are gone from the new file. The same value somewhere
else in the file does not count. When this cannot be shown, the live file wins.
What is kept is remembered in ops/kept_live.json on the live branch, so the next publish still knows about it.
Nothing is downloaded, pushed or deleted here, except files left out of the new folder.

    python3 tools/keep_live_edits.py --base DIR [--base DIR2] --live DIR --new DIR [--check]        each DIR holds public/ and functions/
Two bases: the last publish as it was, and the same with the language step applied (it was run on live by hand on 2026-12-25)."""
import argparse, collections, difflib, hashlib, json, os, re, shutil, sys
ROOTS = ("public", "functions"); MEMORY = os.path.join("ops", "kept_live.json")
SUPERSEDED = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ops", "live_edits_superseded.json")
LOADER = re.compile(r'<script defer src="/assets/wmm-lang\.js(?:\?v=\w+)?"></script>\n?'); VERSION = re.compile(r"(/assets/[\w.-]+)\?v=[0-9a-f]{8}\b")
START, END = "^", "$"


def files(root):
    """Every file under public/ and functions/. A symbolic link stops the publish: its target may lie outside the folder and must never be copied into what is published."""
    out = set()
    for top in ROOTS:
        for d, ds, fs in os.walk(os.path.join(root, top)):
            for n in ds + fs:
                if os.path.islink(os.path.join(d, n)): raise SystemExit("keep_live_edits: symbolic link in %s: %s" % (root, os.path.relpath(os.path.join(d, n), root)))
            out |= {os.path.relpath(os.path.join(d, f), root).replace(os.sep, "/") for f in fs}
    return out


def raw(root, rel):
    p = os.path.join(root, *rel.split("/")); top = os.path.realpath(root)
    if os.path.islink(p) or os.path.commonpath([top, os.path.realpath(p)]) != top: raise SystemExit("keep_live_edits: %s leaves its folder" % rel)
    if not os.path.isfile(p): return None
    with open(p, "rb") as f: return f.read()


def pieces(data, rel):
    """The file as an ordered list of pieces: one tag or one line each. Cache-busting numbers and the shared language loader are not content."""
    try: s = data.decode("utf-8")
    except UnicodeDecodeError: s = None
    if s is None or "\0" in s: parts = ["binary " + hashlib.sha256(data).hexdigest()]
    else:
        s = VERSION.sub(r"\1", LOADER.sub("", s)); parts = re.split(r"(?<=>)(?=<)|\n", s) if rel.endswith(".html") else s.split("\n")
    return [hashlib.sha256(x.strip().encode()).hexdigest()[:16] for x in parts if x.strip()]


def edit(base, live):
    """What a person changed, each change with its neighbours: [before, old pieces, new pieces, after]."""
    out, B, L = [], [START] + base + [END], [START] + live + [END]
    for tag, a, b, c, d in difflib.SequenceMatcher(None, B, L, autojunk=False).get_opcodes():
        if tag != "equal": out.append([L[c - 1], B[a:b], L[c:d], L[d]])
    return out


def places(seq, run):
    n = len(run); return sum(seq[i:i + n] == run for i in range(len(seq) - n + 1))


def contains(new, live, changes):
    """True only when every change stands in the new file at its own place: between both neighbours, or next to one of them with the old pieces gone from the new file.
    The same value standing somewhere else in the file is not the correction."""
    N = [START] + new + [END]; need = collections.Counter(json.dumps(c) for c in changes); b = collections.Counter(new)
    for k, n in need.items():
        before, old, now, after = json.loads(k); gone = not any(b[x] for x in old)
        if places(N, [before] + now + [after]) >= n and not (old and places(N, [before] + old + [after])): continue
        if now and gone and (places(N, [before] + now) >= n or places(N, now + [after]) >= n): continue      # one neighbour was rewritten in src as well
        if not now and gone: continue                                                                      # a removed piece that is nowhere in the new file
        return False
    return True


def still_there(live, change):
    """The remembered change as it stands on live now, or None when live no longer has it. Neighbours that changed are read again: the correction itself is what is protected."""
    L = [START] + live + [END]; before, old, now, after = change
    if places(L, [before] + now + [after]): return change
    if not now: return change if not any(x in live for x in old) else None
    at = [i for i in range(1, len(L) - len(now)) if L[i:i + len(now)] == now]
    return [L[at[0] - 1], old, now, L[at[0] + len(now)]] if len(at) == 1 else None      # in several places it cannot be told apart: the live file is then compared from its base again


def decide(bases, live_dir, new_dir, superseded=SUPERSEDED):
    """-> (kept: {file: record}, left_out: files taken down on live, count)"""
    bases = [bases] if isinstance(bases, str) else list(bases); gone = json.load(open(superseded, encoding="utf-8")) if os.path.isfile(superseded) else {}
    memory = os.path.join(live_dir, MEMORY); old = json.load(open(memory, encoding="utf-8"))["files"] if os.path.isfile(memory) else {}
    base, live, new = files(bases[0]), files(live_dir), files(new_dir); kept, count = {}, collections.Counter()
    if len(base) < 100 or len(live) < 100 or len(new) < 100: raise SystemExit("keep_live_edits: a version is missing or nearly empty (base %d, live %d, new %d)" % (len(base), len(live), len(new)))
    for rel in sorted(live):
        L, N = raw(live_dir, rel), raw(new_dir, rel); B = [b for b in (raw(d, rel) for d in bases) if b is not None]; was = old.get(rel)
        if N == L and not was: count["same"] += 1; continue
        if N is not None and gone.get(rel, {}).get("live") == hashlib.sha256(L).hexdigest(): count["new: src corrects live on purpose"] += 1; continue
        l = pieces(L, rel); n = None if N is None else pieces(N, rel)
        if was and "whole" in was or not B and not (was and "edits" in was):                           # a file that exists only because someone added it on live
            if n == l: count["new: src already has the edit"] += 1; continue
            kept[rel] = {"why": "added on live", "whole": hashlib.sha256(L).hexdigest()}; count["kept: added on live"] += 1; continue
        now = [] if L in B else min((edit(pieces(b, rel), l) for b in B), key=len) if B else []
        kept_before = [c for c in (still_there(l, c) for c in (was or {}).get("edits", [])) if c]; changes = [c for c in kept_before if c not in now] + now
        if not changes:
            count["dropped in src" if N is None else "new: not edited on live"] += 1; continue
        if N is not None and contains(n, l, changes): count["new: src already has the edit"] += 1; continue
        if N is not None: changes = [c for c in changes if not contains(n, l, [c])]      # remember only what src still lacks: a change src took over is src's from now on
        kept[rel] = {"why": "edited on live, no longer generated" if N is None else "edited on live, src lacks the edit", "edits": changes}; count["kept: edit missing in src"] += 1
    out = {}; down = {r for r, x in old.items() if x.get("why") == "taken down on live"}
    for rel in sorted((new | base | down) - live):
        if (rel in base or rel in down) and gone.get(rel, {}).get("live") != "absent":      # stays remembered while src does not generate it, so a later publish cannot bring it back without a person's word
            out[rel] = {"why": "taken down on live"}; count["left out: taken down on live" if rel in new else "remembered: taken down on live, not generated now"] += 1
        elif rel in new: count["new: first time"] += 1
    return kept, out, dict(count)


def main(argv=None):
    p = argparse.ArgumentParser(); p.add_argument("--base", required=True, action="append"); [p.add_argument(x, required=True) for x in ("--live", "--new")]; p.add_argument("--check", action="store_true"); a = p.parse_args(argv)
    kept, out, count = decide(a.base, a.live, a.new)
    if not a.check:
        for rel in kept:
            to = os.path.join(a.new, *rel.split("/")); os.makedirs(os.path.dirname(to), exist_ok=True); shutil.copyfile(os.path.join(a.live, *rel.split("/")), to)
        for rel in out:
            if os.path.isfile(os.path.join(a.new, *rel.split("/"))): os.remove(os.path.join(a.new, *rel.split("/")))
        os.makedirs(os.path.join(a.new, "ops"), exist_ok=True)
        with open(os.path.join(a.new, MEMORY), "w", encoding="utf-8") as f: json.dump({"note": "Corrections made on live that src does not have yet. Written by tools/keep_live_edits.py.", "files": dict(kept, **out)}, f, ensure_ascii=False, indent=0, sort_keys=True)
    print("keep_live_edits", json.dumps(count, ensure_ascii=False, sort_keys=True)); rows = [("KEEP", r, kept[r]) for r in kept] + [("LEAVE OUT", r, out[r]) for r in out]; [print("  %s %s - %s" % (w, r, x["why"])) for w, r, x in rows[:60]]
    if len(rows) > 60: print("  ... and %d more" % (len(rows) - 60))
    return 0


if __name__ == "__main__": sys.exit(main())

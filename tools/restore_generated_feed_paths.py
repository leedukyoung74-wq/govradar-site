"""Restore only generated feed changes after a concurrent remote update.

Used on a disposable CI checkout after resetting to the latest data branch.
No network or commit/push. Conflicting non-derived paths cause HOLD.
"""
import argparse
import re
import subprocess
from pathlib import Path

def restore(root, generated, *, daily=False):
    root=Path(root).resolve()
    if not isinstance(generated,str) or not re.fullmatch(r"[0-9a-f]{40}",generated):
        raise ValueError("invalid generated commit")
    def git(*args):
        return subprocess.check_output(["git","--literal-pathspecs","-C",str(root),*args])
    def same(left,right,path):
        rc=subprocess.run(["git","--literal-pathspecs","-C",str(root),"diff","--quiet",left,right,"--",path]).returncode
        if rc not in (0,1):
            raise ValueError("cannot compare feed path")
        return rc==0
    if git("status","--porcelain","--untracked-files=no"):
        raise ValueError("data checkout has tracked changes")
    ancestry=git("rev-list","--parents","-n","1",generated).decode().split()
    if len(ancestry)!=2 or ancestry[0]!=generated:
        raise ValueError("generated commit must have exactly one parent")
    base=ancestry[1]
    if subprocess.run(["git","-C",str(root),"merge-base","--is-ancestor",base,"HEAD"]).returncode!=0:
        raise ValueError("generated base is not an ancestor of current checkout")
    untracked=set(git("ls-files","--others","-z","--","feeds/").split(b"\0"))
    changed=git("diff","--no-renames","--name-only","-z",base,generated,"--","feeds/").split(b"\0")
    planned=[]
    conflicts=[]
    for raw in changed:
        if not raw: continue
        path=raw.decode("utf-8")
        if not path.startswith("feeds/") or any(part in ("",".","..") for part in path.split("/")):
            raise ValueError("invalid feed path")
        if daily and path=="feeds/today.json":
            continue  # rebuild from merged official sources instead
        if same(generated,"HEAD",path):
            continue
        if not same(base,"HEAD",path):
            conflicts.append(path)
        else:
            raw_path=path.encode("utf-8")
            if any(other and (other==raw_path or other.startswith(raw_path+b"/") or raw_path.startswith(other+b"/")) for other in untracked):
                conflicts.append(path)
                continue
            if any(parent.is_symlink() for parent in (root/path).parents if parent!=root and root in parent.parents):
                conflicts.append(path)
                continue
            planned.append(path)
    if conflicts:
        raise ValueError("concurrent generated feed conflict: "+", ".join(conflicts))
    for path in planned:
        git("restore","--source="+generated,"--staged","--worktree","--",path)
    return planned

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root")
    p.add_argument("generated")
    p.add_argument("--daily",action="store_true")
    a=p.parse_args()
    try:
        print("Restored generated feed paths:",len(restore(a.root,a.generated,daily=a.daily)))
    except (OSError,ValueError,subprocess.CalledProcessError) as exc:
        print("HOLD concurrent feed restoration:",str(exc))
        raise SystemExit(2)

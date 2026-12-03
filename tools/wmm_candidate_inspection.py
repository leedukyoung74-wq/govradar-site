"""Standalone Python candidate inspection. No file writes or native queue integration."""
import ast
import difflib
import hashlib
import re

MAX_BYTES=128_000
MAX_CHANGED_LINES=200
PATH=re.compile(r"(?:tools|src)/[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*\.py")
SHA=re.compile(r"[0-9a-f]{64}")
def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def inspect_candidate(path, baseline, candidate, *, allowed_paths, expected_baseline_sha256):
    """Inspect text only. A successful result is not approval or sandbox execution."""
    if (not isinstance(path,str) or not PATH.fullmatch(path)
            or not isinstance(allowed_paths,(list,tuple))
            or any(not isinstance(p,str) or not PATH.fullmatch(p) for p in allowed_paths)
            or path not in allowed_paths):
        raise ValueError("path outside approved Python source scope")
    if not isinstance(expected_baseline_sha256,str) or not SHA.fullmatch(expected_baseline_sha256):
        raise ValueError("invalid baseline hash")
    for text in (baseline,candidate):
        if not isinstance(text,str) or not text.strip() or len(text.encode("utf-8"))>MAX_BYTES or "\x00" in text:
            raise ValueError("invalid source text")
    if digest(baseline)!=expected_baseline_sha256:
        raise ValueError("baseline hash mismatch")
    # ast.parse alone accepts invalid top-level return/break/nonlocal.
    # Compile only; never execute the resulting code object.
    compile(baseline,path,"exec",dont_inherit=True)
    compile(candidate,path,"exec",dont_inherit=True)
    before=ast.parse(baseline,filename=path)
    after=ast.parse(candidate,filename=path)
    if ast.dump(before,include_attributes=False)==ast.dump(after,include_attributes=False):
        raise ValueError("no structural AST change")
    def physical_lines(text):
        return text.replace("\r\n","\n").replace("\r","\n").split("\n")
    lines=list(difflib.unified_diff(physical_lines(baseline),physical_lines(candidate),
                                    fromfile="a/"+path,tofile="b/"+path,lineterm=""))
    # Skip only the two diff header lines, not source lines resembling headers.
    changed=sum(line.startswith(("+","-")) for line in lines[2:])
    if not 0<changed<=MAX_CHANGED_LINES:
        raise ValueError("change size outside limit")
    def symbols(tree):
        return {node.name for node in tree.body if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef))}
    removed=sorted(symbols(before)-symbols(after))
    def interfaces(tree):
        result={}
        for node in tree.body:
            if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):
                result.setdefault(node.name,[]).append((type(node).__name__,ast.dump(node.args,include_attributes=False)))
            elif isinstance(node,ast.ClassDef):
                result.setdefault(node.name,[]).append(("ClassDef",None))
        return result
    old,new=interfaces(before),interfaces(after)
    changed_interfaces=sorted(name for name in old.keys() & new.keys() if old[name]!=new[name])
    return {"status":"HOLD_SYMBOL_REMOVAL" if removed else
                     "HOLD_INTERFACE_CHANGE" if changed_interfaces else "STATIC_CANDIDATE_INSPECTED",
            "path":path,"baseline_sha256":digest(baseline),"candidate_sha256":digest(candidate),
            "diff_sha256":digest("\n".join(lines)),"changed_lines":changed,
            "removed_top_level_symbols":removed,"changed_top_level_interfaces":changed_interfaces,
            "compiled_without_execution":True,"diff":"\n".join(lines),
            "independent_review_verified":False,"tests_executed":False,
            "apply_authorized":False,"native_queue_attached":False}

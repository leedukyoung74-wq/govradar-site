"""Canonical geography registry validation for the WMM industry layer.
New reviewed entries automatically expand the scope; no fixed region quota.
Discovery and legal-status verification are separate from registry admission.
"""
import json,re
from pathlib import Path

def scope(root):
    root=Path(root)/"src"
    national=json.loads((root/"countries_meta.json").read_text(encoding="utf-8"))
    regions=json.loads((root/"regions.json").read_text(encoding="utf-8"))
    codes={r["iso"] for r in national}
    if len(national)!=193 or len(codes)!=193: raise ValueError("sovereign scope mismatch")
    seen=set(codes)
    for r in regions:
        code=r.get("iso",""); parent=r.get("parent","")
        if (code in seen or parent not in codes or not re.fullmatch(re.escape(parent)+r"-[A-Z0-9]{2,12}",code)
            or r.get("type") not in {"auto","special","sar","dev","terr","defacto"}
            or not isinstance(r.get("ko"),str) or not r["ko"].strip()
            or not isinstance(r.get("en"),str) or not r["en"].strip()):
            raise ValueError("invalid or duplicate regional registry entry: "+str(code))
        seen.add(code)
    return national,regions

def counts(national,regions,sectors=40,fields=25):
    total=len(national)+len(regions)
    return {"countries":len(national),"regions":len(regions),"geographies":total,
            "industry_count":sectors,"target_routes":total*sectors,"target_fields":total*sectors*fields,
            "region_scope":"DYNAMIC_REGISTERED_REGIONS"}

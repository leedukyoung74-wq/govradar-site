"""Canonical public news directory: publisher links only, no member data.
No article ingestion, content replication, live probe or credibility claim."""
import json
from pathlib import Path
from country_news_sources import load_directory, safe_url
from news_supplemental_sources import load as load_supplement
from wmm_geography_scope import scope
def make(root):
    root=Path(root)
    national,coverage=load_directory(root)
    supplement=load_supplement(root)
    region=json.loads((root/"src/territory_official_sources.json").read_text(encoding="utf-8"))["territories"]
    _, regions=scope(root)
    expected={r["iso"] for r in regions}
    if len(national)!=193 or set(region)-expected or set(national)&expected:
        raise ValueError("country/region catalogue mismatch")
    out={}
    for code,rows in national.items():
        out[code]={"kind":"country","publishers":[{"name":r["name_en"],"ko":r["name_ko"],"type":r["publisher_type"],"url":r["url"]} for r in rows]}
    for code in sorted(expected):
        r=region.get(code,{})
        out[code]={"kind":"region","publishers":[{"name":x["name"],"ko":x["name"],"type":"regional_publisher_candidate","url":x["url"]} for x in r.get("news_media",[])]}
    for code,r in out.items():
        r["supplemental"]=[{"name":x["name"],"type":x["scope"],"url":x["url"]} for x in supplement.get(code,[])]
        if any(not safe_url(x["url"]) for x in r["publishers"]+r["supplemental"]):
            raise ValueError("unsafe public link "+code)
    return {"schema":1,"status":"REFERENCE_LINKS_NOT_FACT_CHECKED","countries":out}

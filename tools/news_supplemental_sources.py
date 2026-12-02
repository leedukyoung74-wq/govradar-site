"""Supplemental publisher/official references, kept out of domestic publisher counts."""
import json
from pathlib import Path
from country_news_sources import safe_url
SCOPES={"external_country_specialist","diaspora_specialist","official_statement","aggregator_not_independent","publisher_identity_only","regional_external_publisher","regional_news_association","country_focused_unverified_publisher"}
def load(root):
    root=Path(root)
    d=json.loads((root/"src/news_supplemental_sources.json").read_text(encoding="utf-8"))
    codes={x["iso"] for f in ("countries_meta.json","regions.json") for x in json.loads((root/"src"/f).read_text(encoding="utf-8"))}
    if d.get("schema")!=1 or set(d["entries"])-codes:
        raise ValueError("invalid supplemental source scope")
    for code,rows in d["entries"].items():
        seen=set()
        for r in rows:
            if r["scope"] not in SCOPES or not safe_url(r["url"]) or r["access"]!="not_live_feed_verified" or not r["name"].strip() or r["url"] in seen:
                raise ValueError("invalid supplemental source "+code)
            seen.add(r["url"])
    return d["entries"]

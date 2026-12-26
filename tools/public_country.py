"""What the public country file (data/c/<ISO>.json) shows of a full country record. One rule, used by the build that writes the
file and by country_overlay.py when it asks "is this row already public as it is?". Moved here unchanged from build.py (2026-12-26):
the overlay used to compare the full record with the public file, so member-only fields made every real row look different."""
MEMBER_ONLY = ("why", "target", "basis", "fit", "history", "guide")
FIRST = (("agenda", 3), ("projects", 2), ("tenders", 2), ("oda", 2), ("krwins", 2), ("krsupport", 2))


def strip(o):
    if isinstance(o, dict): return {k: strip(v) for k, v in o.items() if k not in MEMBER_ONLY}
    if isinstance(o, list): return [strip(v) for v in o]
    return o


def shorten(block, open_first=None):
    """One language block, already stripped. Tender order depends on today's date, so only the build passes open_first."""
    if open_first and isinstance(block.get("tenders"), list): block["tenders"] = sorted(block["tenders"], key=open_first)
    for k, n in FIRST:
        if isinstance(block.get(k), list): block[k] = block[k][:n]
    if isinstance(block.get("gov"), dict) and isinstance(block["gov"].get("notices"), list): block["gov"]["notices"] = block["gov"]["notices"][:2]
    return block


def public_view(d, open_first=None):
    c = strip(d)
    for x in [c] + [v for v in ([c.get("en")] + list((c.get("i18n") or {}).values())) if isinstance(v, dict)]: shorten(x, open_first)
    return c

"""Review-only recovery routes for known failed collectors.

No network operations, no substitution and no authorization from HTTP status.
The public registry remains unchanged until access, scope, reuse and live
record identity are independently approved.
"""
from urllib.parse import urlsplit

ROUTES = {
    "NAT-CA-CANADABUYS": {
        "primary": "https://canadabuys.canada.ca/opendata/pub/openTenderNotice-ouvertAvisAppelOffres.csv",
        "action": "VERIFY_AUTHORIZED_FILE_ACCESS",
        "references": [
            ("https://open.canada.ca/data/en/dataset/6abd20d4-7a1c-4b38-baa2-9525d0bb2fd2", "CATALOG_SAME_HOST_NOT_ALTERNATE"),
            ("https://donnees-data.tpsgc-pwgsc.gc.ca/ba2/ac-cb/soutien-support-eng.html", "SCHEMA_REFERENCE"),
            ("https://donnees-data.tpsgc-pwgsc.gc.ca/ba2/ac-cb/achatscanada-canadabuys-dd.xml", "DATA_DICTIONARY_NOT_RETRIEVED"),
            ("https://canadabuys.canada.ca/en/support/following-saved-search-or-tender-notice", "OFFICIAL_SUBSCRIPTION_INSTRUCTIONS_NOT_FEED")],
    },
    "INT-ADB": {
        "primary": "https://www.adb.org/projects/tenders",
        "action": "REVIEW_RECORD_TYPE_AND_ACCESS",
        "references": [
            ("https://www.adb.org/business/opportunities-outreach", "PROJECT_PROCUREMENT_DIRECTORY"),
            ("https://www.adb.org/business/how-to/what-consultant-management-system", "CONSULTING_ONLY"),
            ("https://www.adb.org/business/institutional-procurement/notices", "CORPORATE_ONLY"),
            ("https://data.adb.org/terms-use-data", "DATA_LIBRARY_TERMS_NOT_NOTICE_LICENSE"),
            ("https://data.adb.org/dataset/operational-procurement-database", "HISTORICAL_AWARDS_NOT_OPEN_TENDERS")],
    },
    "INT-AFDB": {
        "primary": "https://www.afdb.org/en/projects-and-operations/procurement",
        "action": "VERIFY_OFFICIAL_RSS_ENDPOINT_AND_PERMISSION",
        "references": [
            ("https://www.afdb.org/en/rss-feeds", "RSS_DIRECTORY_NOT_VERIFIED_ENDPOINT"),
            ("https://www.afdb.org/en/documents/category/specific-procurement-notices", "SPECIFIC_NOTICE_DIRECTORY"),
            ("https://www.afdb.org/en/documents/category/general-procurement-notices", "GENERAL_NOTICE_NOT_OPEN_BID"),
            ("https://www.afdb.org/en/newsletter", "OFFICIAL_ALERT_SUBSCRIPTION_NOT_FEED")],
    },
    "INT-UNGM": {
        "primary": "https://www.ungm.org/Public/Notice",
        "action": "REQUIRE_WRITTEN_REUSE_AND_API_SCOPE_PERMISSION",
        "references": [
            ("https://developer.ungm.org/Article/SearchNotices", "AGENCY_SCOPED_API_NOT_PUBLIC_COLLECTOR"),
            ("https://www.ungm.org/Public/Pages/Terms", "COMMERCIAL_REUSE_RESTRICTION")],
    },
    "INT-UNDP": {
        "primary": "https://procurement-notices.undp.org",
        "action": "REVIEW_AUTHORIZED_SUPPLIER_ACCESS_AND_REUSE",
        "references": [
            ("https://www.undp.org/procurement/quantum-etendering-guidance", "SUPPLIER_GUIDANCE_NOT_PUBLIC_API"),
            ("https://help.ungm.org/hc/en-us/articles/20272518655644-The-e-procurement-portal-Quantum", "INTEGRATION_SCOPE_REFERENCE")],
    },
}

def build_recovery_review(registry):
    if not isinstance(registry, list):
        raise ValueError("registry must be a list")
    by_id = {}
    for row in registry:
        if row["id"] in by_id:
            raise ValueError("duplicate source ID")
        by_id[row["id"]] = row
    out = []
    for sid, route in sorted(ROUTES.items()):
        row = by_id.get(sid)
        if row is None or row.get("url") != route["primary"]:
            raise ValueError("registry identity changed: " + sid)
        refs = []
        for url, kind in route["references"]:
            p = urlsplit(url)
            if p.scheme != "https" or not p.hostname or p.username or p.password or p.query or p.fragment:
                raise ValueError("unsafe reference")
            refs.append({"url":url,"kind":kind,"network_allowed":False,
                         "automatic_substitution_allowed":False,"publication_approved":False})
        out.append({"source_id":sid,"recorded_collect":row.get("collect","UNKNOWN"),
                    "recorded_checked":row.get("checked",""),"recorded_robots":row.get("robots","unknown"),
                    "action":route["action"],"references":refs,
                    "live_feed_verified":False,"production_import":False,
                    "publication_approved":False})
    return {"schema":"wmm.failed_source_recovery_review.v1","sources":out,
            "network_requests":0,"automatic_substitutions":0,"publication_approved":False}

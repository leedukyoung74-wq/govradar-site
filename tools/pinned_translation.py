"""Pinned translation protection. Legacy translations can fill an empty locale but cannot replace an existing one."""
def approved_translation(record, translation, *, locale=None):
    if not isinstance(record, dict) or not isinstance(translation, dict):
        return None
    if "_wmm_pin" not in translation:
        # Existing locale data comes from the authoritative export. An unpinned
        # legacy file has no evidence that it matches the current source date.
        existing = record.get("i18n")
        if locale and isinstance(existing, dict) and existing.get(locale):
            return None
        return translation
    pin = translation["_wmm_pin"]
    if not isinstance(pin, dict):
        return None
    if (pin.get("iso") != record.get("iso") or pin.get("updated") != record.get("updated")
            or pin.get("en") != record.get("en")):
        return None
    payload = translation.get("translation")
    return payload if isinstance(payload, dict) else None

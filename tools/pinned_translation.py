"""Pinned translation protection. Legacy unpinned translations retain prior behavior."""
def approved_translation(record, translation):
    if not isinstance(record, dict) or not isinstance(translation, dict):
        return None
    if "_wmm_pin" not in translation:
        return translation
    pin = translation["_wmm_pin"]
    if not isinstance(pin, dict):
        return None
    if (pin.get("iso") != record.get("iso") or pin.get("updated") != record.get("updated")
            or pin.get("en") != record.get("en")):
        return None
    payload = translation.get("translation")
    return payload if isinstance(payload, dict) else None

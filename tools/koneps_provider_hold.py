"""Cross-run KONEPS hold policy; no credentials, network, or guessed reset time."""
HOLD_CODES = {'20', '22', '23', '29', '30', '31'}
HOLD_HTTP = {401, 403, 429}
SOURCE = 'KONEPS (Korea)'


def provider_hold(code=None, http=None):
    if str(code) in HOLD_CODES:
        return 'provider_code_' + str(code)
    if type(http) is int and http in HOLD_HTTP:
        return 'http_' + str(http)
    return ''


def previous_hold(status, status_read_ok):
    """Only an explicitly reviewed status reset can release a stored hold."""
    if not status_read_ok or not isinstance(status, dict):
        return 'status_unreadable'
    if SOURCE not in status:
        return ''
    entry = status[SOURCE]
    if not isinstance(entry, dict):
        return 'status_invalid'
    value = entry.get('provider_hold', '')
    if value == '':
        return ''
    allowed = {'provider_code_' + c for c in HOLD_CODES} | {'http_' + str(c) for c in HOLD_HTTP} | {'status_unreadable', 'status_invalid'}
    return value if isinstance(value, str) and value in allowed else 'status_invalid'

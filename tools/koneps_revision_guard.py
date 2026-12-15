"""Pure KONEPS validation and revision selection; no network or credentials."""
import datetime
import re
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit

SOURCE = 'KONEPS (Korea)'


def revision(raw):
    s = str(raw if raw is not None else '').strip()
    return int(s) if re.fullmatch(r'[0-9]{1,9}', s) else None


def identity(row):
    return str(row.get('bidNtceNo') or '').strip() if isinstance(row, dict) else ''


def sid_parts(sid):
    no, sep, order = str(sid or '').rpartition('-')
    return (no, revision(order)) if sep and no else ('', None)


def deadline(raw):
    m = re.fullmatch(r'(\d{4})-?(\d{2})-?(\d{2})[ T]?(\d{2}):?(\d{2})(?::?(\d{2}))?', str(raw or '').strip())
    if not m:
        return ''
    try:
        at = datetime.datetime(int(m[1]), int(m[2]), int(m[3]), int(m[4]), int(m[5]), int(m[6] or 0))
    except ValueError:
        return ''
    return at.strftime('%Y-%m-%dT%H:%M:%S') + '+09:00'


def amount(row):
    best = 0
    for k in ('presmptPrce', 'asignBdgtAmt'):
        raw = str(row.get(k) or '0').strip()
        if not re.fullmatch(r'(?:[0-9]{1,20}|[0-9]{1,3}(?:,[0-9]{3}){1,6})(?:\.[0-9]{1,6})?', raw):
            continue
        try:
            best = max(best, int(Decimal(raw.replace(',', ''))))
        except (InvalidOperation, ValueError, OverflowError):
            continue
    return best


def official_url(raw):
    if not isinstance(raw, str) or any(ord(c) < 33 for c in raw) or '\\' in raw:
        return False
    try:
        p = urlsplit(raw)
        host = p.hostname or ''
        return p.scheme == 'https' and p.username is None and p.password is None and p.port in (None, 443) and not p.fragment and (host == 'g2b.go.kr' or host.endswith('.g2b.go.kr'))
    except ValueError:
        return False


class RevisionIndex:
    """Caller owns synchronization. Select raw latest revision BEFORE eligibility filters."""
    def __init__(self):
        self.best = {}
        self.observed = set()
        self.invalid = set()
        self.conflicts = set()

    def add(self, cat, row):
        no = identity(row)
        if not no:
            return 'missing-id'
        self.observed.add(no)
        n = revision(row.get('bidNtceOrd'))
        if n is None:
            self.invalid.add(no)
            return 'bad-order'
        old = self.best.get(no)
        if old is None or n > old[0]:
            self.best[no] = (n, cat, row)
            self.conflicts.discard(no)
            return 'older-order' if old is not None else ''
        if n < old[0]:
            return 'older-order'
        if (cat, row) != old[1:]:
            self.conflicts.add(no)
            return 'conflicting-order'
        return 'duplicate-order'

    def selected(self):
        return [(cat, row) for no, (_, cat, row) in sorted(self.best.items())
                if no not in self.invalid and no not in self.conflicts]


def reject_cached_regression(got, prior):
    """Do not promote a search result older than a previously observed revision."""
    highest = {}
    for x in prior:
        if x.get('source') != SOURCE:
            continue
        no, n = sid_parts(x.get('sid'))
        if no and n is not None:
            highest[no] = max(highest.get(no, -1), n)
    out = []
    for x in got:
        no, n = sid_parts(x.get('sid'))
        if no and n is not None and n >= highest.get(no, -1):
            out.append(x)
    return out


def allow_prior(x, observed):
    """Observed raw ID blocks old cache even when newest row is closed/invalid/filtered."""
    no, n = sid_parts(x.get('sid'))
    return bool(no and n is not None and no not in observed)

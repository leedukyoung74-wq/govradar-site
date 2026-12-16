"""Honor exact-host cooldown in existing World Bank daily collectors.

The committed weekly state is read-only here. A separate runner-local file
shares daily HTTP 429/Retry-After observations between sequential collectors.
It does not claim a successful sample or publish country content.
"""
import datetime as dt
import json
import os
from pathlib import Path
from urllib.parse import urlsplit
from email.utils import parsedate_to_datetime

import source_health as sh
import source_health_state as state

HOST = "search.worldbank.org"
SCHEMA = "wmm.runner_host_cooldown.v1"


class HostDeferred(RuntimeError):
    pass


def relevant(url):
    return urlsplit(url).hostname == HOST


def local_deadline(path):
    if not path.exists():
        return None
    if path.stat().st_size > 4096:
        raise ValueError("runner cooldown file too large")
    d = json.loads(path.read_text(encoding="utf-8"))
    if set(d) != {"schema", "host", "defer_until"} or d["schema"] != SCHEMA or d["host"] != HOST:
        raise ValueError("invalid runner cooldown")
    return state.clock(d["defer_until"])


def configured():
    repo = os.environ.get("WMM_SOURCE_STATE_REPO")
    local = os.environ.get("WMM_SOURCE_RUN_COOLDOWN")
    if bool(repo) != bool(local):
        raise ValueError("incomplete host guard configuration")
    return (Path(repo), Path(local)) if repo else None


def before_request(url, now=None):
    if not relevant(url):
        return
    cfg = configured()
    if not cfg:
        return
    repo, local = cfg
    now = now or dt.datetime.now(sh.UTC)
    previous = state.read_committed(repo)["report"]
    committed = sh.host_defer_until(previous["sources"], url, now)
    observed = local_deadline(local)
    if committed or (observed and observed > now):
        raise HostDeferred("World Bank host cooldown active; no request")


def observe_http_error(url, error, now=None):
    if not relevant(url) or not (error.code == 429 or (error.code == 503 and error.headers and error.headers.get("Retry-After"))):
        return
    cfg = configured()
    if not cfg:
        return
    _, path = cfg
    now = now or dt.datetime.now(sh.UTC)
    until = now + dt.timedelta(days=1)
    h = error.headers.get("Retry-After") if error.headers else None
    if h:
        try:
            seconds = int(h)
            if seconds >= 0:
                until = max(until, now + dt.timedelta(seconds=seconds))
        except (ValueError, OverflowError):
            try:
                until = max(until, parsedate_to_datetime(h))
            except (ValueError, TypeError, OverflowError):
                pass
    old = local_deadline(path)
    if old:
        until = max(until, old)
    sh.atomic_write(path, {"schema": SCHEMA, "host": HOST, "defer_until": sh.stamp(until)})

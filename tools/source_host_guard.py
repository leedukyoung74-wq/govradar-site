"""Honor exact-host cooldown in existing World Bank daily collectors.

The committed weekly state is read-only here. A separate runner-local file
shares daily HTTP 429/Retry-After observations between sequential collectors.
Daily observations can be persisted as a conservative cooldown, without
claiming a successful sample or publishing country content.
"""
import argparse
import copy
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


def load_local(path):
    if not path.exists():
        return None
    if path.stat().st_size > 4096:
        raise ValueError("runner cooldown file too large")
    d = json.loads(path.read_text(encoding="utf-8"))
    if set(d) != {"schema", "host", "defer_until", "observed_at"} or d["schema"] != SCHEMA or d["host"] != HOST:
        raise ValueError("invalid runner cooldown")
    if state.clock(d["defer_until"]) < state.clock(d["observed_at"]) + dt.timedelta(days=1):
        raise ValueError("invalid runner cooldown interval")
    return d


def local_deadline(path):
    d = load_local(path)
    return state.clock(d["defer_until"]) if d else None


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
    sh.atomic_write(path, {"schema": SCHEMA, "host": HOST, "defer_until": sh.stamp(until), "observed_at": sh.stamp(now)})


def persist_local(repo, path, now=None):
    """Convert real daily HTTP limit observation into a scoped state transition.

    No synthetic sample success or checked_at advancement. A non-fast-forward
    state conflict fails closed, rather than discarding the observation silently.
    """
    observation = load_local(path)
    if observation is None:
        return "NO_DAILY_COOLDOWN_OBSERVED"
    now = now or dt.datetime.now(sh.UTC)
    observed = state.clock(observation["observed_at"])
    until = state.clock(observation["defer_until"])
    if observed > now or observed < now - dt.timedelta(hours=2):
        raise ValueError("daily observation outside this run")
    if until <= now:
        return "DAILY_COOLDOWN_EXPIRED"
    # Read latest remote state, not a potentially stale checkout.
    state.git(repo, "fetch", "-q", "origin", "refs/heads/data:refs/remotes/origin/data")
    previous = state.read_committed(repo, "refs/remotes/origin/data")
    old = previous["report"]
    if now <= state.clock(old["generated_at"]):
        raise ValueError("non-monotonic daily observation")
    existing = sh.host_defer_until(old["sources"], sh.PILOT[0][1], now)
    if existing and state.clock(existing) >= until:
        return "DAILY_COOLDOWN_ALREADY_COVERED"
    report = copy.deepcopy(old)
    report["generated_at"] = sh.stamp(now)
    report["network_enabled"] = False  # this step does not make an API request
    for spec in sh.PILOT:
        if relevant(spec[1]):
            row = sh.deferred_row(spec, old["sources"][spec[0]], sh.stamp(until))
            row["cooldown_origin"] = "DAILY_HTTP_ERROR"
            row["cooldown_observed_at"] = observation["observed_at"]
            report["sources"][spec[0]] = row
    candidate = state.envelope(report, previous["sha256"])
    return state.publish(repo, candidate)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("data_branch", type=Path)
    p.add_argument("--cooldown", type=Path, required=True)
    a = p.parse_args()
    print("SOURCE_HOST_COOLDOWN=" + persist_local(a.data_branch, a.cooldown))


if __name__ == "__main__":
    main()

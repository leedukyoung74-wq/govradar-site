"""Durable KONEPS run reservation on existing data branch; no provider calls.
A missing or uncertain marker is HOLD. No automatic initialization or reset.
"""
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

MARKER = 'control/koneps_run_guard.json'
STATUS = 'feeds/sources_status.json'
SOURCE = 'KONEPS (Korea)'
SCHEMA = 'wmm.koneps.run_guard.v1'


def identity(run, attempt):
    if not all(isinstance(x, str) and re.fullmatch(r'[1-9][0-9]{0,19}', x) for x in (run, attempt)):
        raise ValueError('invalid_run_identity')
    return run + ':' + attempt


def authorized_token(env):
    try:
        token = identity(env.get('GITHUB_RUN_ID'), env.get('GITHUB_RUN_ATTEMPT'))
    except ValueError:
        return ''
    return token if env.get('WMM_KONEPS_RESERVED') == token else ''


def ready(marker):
    return isinstance(marker, dict) and set(marker) == {'schema', 'state'} and marker.get('schema') == SCHEMA and marker.get('state') == 'READY'


def reserved(token):
    return {'schema': SCHEMA, 'state': 'IN_FLIGHT', 'run': token}


def releasable(marker, status, token):
    if marker != reserved(token) or not isinstance(status, dict):
        return False
    s = status.get(SOURCE)
    if not isinstance(s, dict):
        return False
    n = s.get('scan_attempts')
    return (s.get('guard_run') == token and s.get('state') in ('SUCCESS', 'EMPTY_SUCCESS')
            and type(n) is int and n > 0 and type(s.get('requests')) is int and s['requests'] == n
            and type(s.get('failed')) is int and s['failed'] == 0
            and s.get('coverage_partial', False) is False and s.get('provider_hold', '') == '')


def git(repo, *args):
    r = subprocess.run(['git', '-C', str(repo), *args], check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=45)
    return r.stdout.strip()


def read_json(path):
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError, UnicodeError):
        return None


def transact(repo, action, token):
    """Use a fresh detached worktree and one non-force push; races fail closed.
    The existing publication checkout is never reset or modified.
    """
    if action not in ('reserve', 'release') or not re.fullmatch(r'[1-9][0-9]{0,19}:[1-9][0-9]{0,19}', token):
        raise ValueError('invalid_action_or_token')
    repo = Path(repo).resolve()
    git(repo, 'fetch', '--no-tags', 'origin', 'refs/heads/data:refs/remotes/origin/data')
    base = git(repo, 'rev-parse', 'refs/remotes/origin/data')
    with tempfile.TemporaryDirectory(prefix='wmm-koneps-') as tmp:
        wt = Path(tmp) / 'worktree'
        git(repo, 'worktree', 'add', '--detach', str(wt), base)
        try:
            path = wt / MARKER
            marker = read_json(path)
            if action == 'reserve':
                status = read_json(wt / STATUS)
                if not isinstance(status, dict):
                    return False
                prior = status.get(SOURCE, {})
                if not ready(marker) or not isinstance(prior, dict) or prior.get('provider_hold', '') != '':
                    return False
                value = reserved(token)
            else:
                if not releasable(marker, read_json(wt / STATUS), token):
                    return False
                value = {'schema': SCHEMA, 'state': 'READY'}
            path.write_text(json.dumps(value, sort_keys=True) + '\n', encoding='utf-8')
            git(wt, 'add', '--', MARKER)
            git(wt, '-c', 'user.name=WMM guard', '-c', 'user.email=guard@users.noreply.github.com', 'commit', '-m', 'KONEPS run guard ' + action)
            git(wt, 'push', 'origin', 'HEAD:refs/heads/data')
            return True
        finally:
            git(repo, 'worktree', 'remove', '--force', str(wt))


def main():
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument('action', choices=['reserve', 'release'])
    p.add_argument('repo', type=Path)
    a = p.parse_args()
    try:
        token = identity(os.environ.get('GITHUB_RUN_ID'), os.environ.get('GITHUB_RUN_ATTEMPT'))
        ok = transact(a.repo, a.action, token)
    except (OSError, ValueError, subprocess.SubprocessError):
        ok = False
    # Never output exception text, remote URLs or credential material.
    print('KONEPS_GUARD_' + a.action.upper() + '=' + ('PASS' if ok else 'HOLD'))
    if a.action == 'reserve' and os.environ.get('GITHUB_ENV'):
        with open(os.environ['GITHUB_ENV'], 'a', encoding='utf-8') as out:
            out.write('WMM_KONEPS_RESERVED=' + (token if ok else 'HOLD') + '\n')
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())

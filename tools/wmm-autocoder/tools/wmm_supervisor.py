#!/usr/bin/env python3
"""Bounded, opt-in crash supervisor for WMM's local worker (NO DEPLOY).

Only unexpected process exits are restarted. A successful stop or explicit
worker HOLD exit never triggers restart. A live competing worker or modified
Git repository identity blocks every launch. Not a Windows service.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from contextlib import contextmanager

from wmm_local_autocoder import (
    Blocked, assert_current_repo_binding, db_connect, json_dump,
    single_runner_lock, worker_lock_held, mark_interrupted_holds, now,
)

MAX_LAUNCHES = 3
RETRY_BACKOFF_SECONDS = (5, 15)


def read_pc_config(state: Path) -> tuple[Path, bool]:
    """Read an existing, user-approved local repo selection; never guess one."""
    path = state / 'pc-config.json'
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 5000:
        raise Blocked('SUPERVISOR_APPROVED_PC_CONFIG_REQUIRED')
    try:
        data = json.loads(path.read_text(encoding='utf-8-sig'))
    except (UnicodeError, ValueError, OSError) as exc:
        raise Blocked('SUPERVISOR_CONFIG_INVALID') from exc
    if not isinstance(data, dict):
        raise Blocked('SUPERVISOR_CONFIG_NOT_OBJECT')
    root = data.get('repo')
    mode = data.get('mode')
    if not isinstance(root, str) or not root or mode not in ('local_inbox_only', 'github_approved_issues'):
        raise Blocked('SUPERVISOR_APPROVED_CONFIG_INCOMPLETE')
    repo = Path(root).expanduser().resolve(strict=True)
    if not repo.is_dir() or not (repo / '.git').exists():
        raise Blocked('SUPERVISOR_GIT_REPOSITORY_MISSING')
    return repo, mode == 'local_inbox_only'


@contextmanager
def exclusive_supervisor_lock(state: Path):
    """Never permit two supervisors to race on the same approved state."""
    # Separate lease from the worker lease. The worker itself always owns its
    # worker.lock. Supervisor only inspects that lock before each launch.
    state.mkdir(parents=True, exist_ok=True)
    f = (state / 'supervisor.lock')
    if f.is_symlink():
        raise Blocked('SUPERVISOR_LOCK_SYMLINK_DENIED')
    with f.open('a+b') as fp:
        if os.name == 'nt':
            import msvcrt
            if fp.seek(0, os.SEEK_END) == 0:
                fp.write(b'0')
                fp.flush()
            fp.seek(0)
            try:
                msvcrt.locking(fp.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise Blocked('ANOTHER_SUPERVISOR_RUNNING') from exc
        else:
            import fcntl
            try:
                fcntl.flock(fp.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                raise Blocked('ANOTHER_SUPERVISOR_RUNNING') from exc
        try:
            yield
        finally:
            if os.name == 'nt':
                fp.seek(0)
                msvcrt.locking(fp.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(fp.fileno(), fcntl.LOCK_UN)


def assert_safe_launch(state: Path, repo: Path) -> None:
    """Fail closed before EACH launch/restart. No legacy auto-adoption."""
    if worker_lock_held(state):
        raise Blocked('SUPERVISOR_COMPETING_WORKER_ACTIVE')
    db = db_connect(state)
    try:
        assert_current_repo_binding(db, repo)
    finally:
        db.close()


def stop_active_child_tree(child, *, windows=None, run=subprocess.run) -> None:
    """Do not leave a live Python grandchild after the PowerShell parent stops.

    On Windows taskkill /T targets the complete child tree. Terminating only
    powershell.exe can orphan its Python worker and retain the Git queue lease.
    A failed /T request is a HOLD, not a confirmed successful operator stop.
    """
    # A successful shell exit does not ensure all its Python descendants
    # exited. Closing the owned Job also cleans them up when parent is gone.
    if getattr(child, '_wmm_job_owned', False):
        child.close_job()
        try:
            child.wait(timeout=15)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise Blocked('WINDOWS_JOB_CHILD_WAIT_UNCERTAIN') from exc
        if child.poll() is None:
            raise Blocked('WINDOWS_JOB_CHILD_STILL_ALIVE')
        return
    if child.poll() is not None:
        return
    if windows is None:
        windows = os.name == 'nt'
    if windows:
        pid = getattr(child, 'pid', None)
        if type(pid) is not int or pid <= 0:
            raise Blocked('CHILD_PROCESS_TREE_PID_UNAVAILABLE')
        try:
            result = run(['taskkill', '/PID', str(pid), '/T', '/F'],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         timeout=15, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise Blocked('CHILD_PROCESS_TREE_KILL_FAILED') from exc
        if result.returncode != 0:
            raise Blocked('CHILD_PROCESS_TREE_KILL_FAILED')
        try:
            child.wait(timeout=15)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise Blocked('CHILD_PROCESS_TREE_WAIT_UNCERTAIN') from exc
        if child.poll() is None:
            raise Blocked('CHILD_PROCESS_TREE_STILL_ALIVE')
        return
    # Synthetic/Linux tests and other local environments: no PowerShell child.
    try:
        child.terminate()
        try:
            child.wait(timeout=10)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait(timeout=5)
    except (OSError, subprocess.TimeoutExpired, RuntimeError) as exc:
        raise Blocked('CHILD_PROCESS_TERMINATION_UNCERTAIN') from exc
    if child.poll() is None:
        raise Blocked('CHILD_PROCESS_STILL_ALIVE')


# An unclean prior supervisor run is NOT proof that its child tree exited.
# A second supervisor might otherwise launch a duplicate worker after reboot.
# These states persist across independent launches (including Windows login).
PRIOR_HOLD_STATES = frozenset({
    'WORKER_LAUNCH_INTENT', 'WORKER_CHILD_ACTIVE', 'UNEXPECTED_EXIT_RESTART_PENDING',
    'HOLD_RESTART_BUDGET_EXHAUSTED', 'HOLD_WORKER_EXIT_2_NO_RETRY',
    'HOLD_UNKNOWN_CHILD_EXIT_NO_RETRY', 'HOLD_CHILD_SHUTDOWN_UNCERTAIN',
    'HOLD_SUPERVISOR_UNEXPECTED', 'HOLD_SUPERVISOR_SAFETY_GATE',
    'HOLD_PREVIOUS_SESSION_UNACKNOWLEDGED',
})
PRIOR_CLEAN_STATES = frozenset({
    'STOPPED_CLEAN_NO_RESTART', 'STOPPED_BY_OPERATOR',
    'ACKNOWLEDGED_PRIOR_SESSION_HOLD',
})


def prior_supervisor_status(state: Path) -> dict | None:
    path = state / 'supervisor_status.json'
    if not path.exists() and not path.is_symlink():
        return None
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 16384:
        raise Blocked('SUPERVISOR_PRIOR_STATUS_UNSAFE_OR_OVERSIZED')
    try:
        result = json.loads(path.read_text(encoding='utf-8-sig'))
    except (UnicodeError, ValueError, OSError) as exc:
        raise Blocked('SUPERVISOR_PRIOR_STATUS_CORRUPT') from exc
    if (not isinstance(result, dict) or
            result.get('schema') != 'WMM_LOCAL_SUPERVISOR_V1' or
            not isinstance(result.get('status'), str) or
            result['status'] not in PRIOR_HOLD_STATES | PRIOR_CLEAN_STATES):
        raise Blocked('SUPERVISOR_PRIOR_STATUS_UNKNOWN')
    return result


def assert_previous_session_clear(state: Path) -> None:
    old = prior_supervisor_status(state)
    if old is not None and old['status'] in PRIOR_HOLD_STATES:
        raise Blocked('SUPERVISOR_PRIOR_SESSION_REQUIRES_ACK:' + old['status'])


def acknowledge_prior_session(state: Path) -> dict:
    """Explicit operator-only reset; quarantine running tasks, never replay them.

    Called only by --acknowledge-prior-session --confirm REVIEWED. It neither
    starts a worker nor modifies files in a Git worktree, nor downloads models.
    """
    with exclusive_supervisor_lock(state):
        repo, _ = read_pc_config(state)
        # Require the original repo binding AND absence of a running worker.
        assert_safe_launch(state, repo)
        old = prior_supervisor_status(state)
        if old is None or old['status'] not in PRIOR_HOLD_STATES:
            raise Blocked('SUPERVISOR_NO_PRIOR_HOLD_TO_ACKNOWLEDGE')
        db = db_connect(state)
        try:
            # The interrupted work may have edited an isolated worktree.
            # Quarantine it, even when the prior supervisor itself disappeared.
            held = mark_interrupted_holds(db)
        finally:
            db.close()
        receipt = {
            'schema': 'WMM_LOCAL_SUPERVISOR_ACK_V1',
            'prior_status': old['status'],
            'quarantined_running_orders': held,
            'acknowledged_at_utc': now(),
            'replayed_orders': 0,
            'worker_started': False,
            'production_deployed': False,
            'native_turnkey_attached': False,
        }
        json_dump(state / 'supervisor_ack.json', receipt)
        json_dump(state / 'supervisor_status.json', {
            'schema': 'WMM_LOCAL_SUPERVISOR_V1',
            'attempts': 0, 'restart_count': 0,
            'status': 'ACKNOWLEDGED_PRIOR_SESSION_HOLD',
            'acknowledged_at_utc': receipt['acknowledged_at_utc'],
            'quarantined_running_orders': held,
            'production_deployed': False,
            'native_turnkey_attached': False,
        })
        return receipt


def supervise(state: Path, *, spawn, sleep=time.sleep, verify=assert_safe_launch) -> dict:
    """Monitor a foreground child until exit; bounded crash-only retries.

    `spawn` is a no-arg callable returning a child with wait(), intended for
    Windows PowerShell worker invocation. No hidden startup registrations.
    """
    repo, approved_mode = read_pc_config(state)
    result = {'schema':'WMM_LOCAL_SUPERVISOR_V1', 'attempts':0,
              'restart_count':0, 'production_deployed':False,
              'native_turnkey_attached':False, 'status':'NOT_STARTED'}
    with exclusive_supervisor_lock(state):
        active_child = None
        try:
            # An earlier abrupt parent death must not be cleared by a reboot.
            # A user must explicitly acknowledge and quarantine prior RUNNING work.
            assert_previous_session_clear(state)
            for attempt in range(MAX_LAUNCHES):
                # Never allow an operator/other process to change repo or
                # queue mode between successive crash-recovery attempts.
                current_repo, current_mode = read_pc_config(state)
                if current_repo != repo or current_mode != approved_mode:
                    raise Blocked('SUPERVISOR_PC_CONFIG_CHANGED_DURING_RUN')
                verify(state, repo)
                # Durably record launch intent BEFORE spawning any process.
                # Without this, a hard-killed supervisor in the tiny window
                # after Popen but before WORKER_CHILD_ACTIVE could leave a
                # live unrecorded worker, then launch its duplicate on reboot.
                # A stale intent is always a manual-review HOLD, never replay.
                result['attempts'] = attempt + 1
                result['status'] = 'WORKER_LAUNCH_INTENT'
                result['launch_intent_at_utc'] = now()
                json_dump(state/'supervisor_status.json', result)
                child = spawn()
                active_child = child
                result['status'] = 'WORKER_CHILD_ACTIVE'
                json_dump(state/'supervisor_status.json', result)
                code = child.wait()
                active_child = None
                if code == 0:
                    result['status'] = 'STOPPED_CLEAN_NO_RESTART'
                    break
                if code == 2:
                    # Approval, identity, config and safety holds must not
                    # become restart storms or automatic repeated work.
                    result['status'] = 'HOLD_WORKER_EXIT_2_NO_RETRY'
                    break
                if code != 1:
                    # Exit codes 3, 4, 3221225477, etc have unknown meaning.
                    # Only a specifically classified exit 1 is retryable.
                    result['status'] = 'HOLD_UNKNOWN_CHILD_EXIT_NO_RETRY'
                    result['last_worker_exit_code'] = code
                    break
                result['last_unexpected_exit_code'] = code
                if attempt + 1 == MAX_LAUNCHES:
                    result['status'] = 'HOLD_RESTART_BUDGET_EXHAUSTED'
                    break
                result['restart_count'] = attempt + 1
                result['status'] = 'UNEXPECTED_EXIT_RESTART_PENDING'
                json_dump(state/'supervisor_status.json', result)
                sleep(RETRY_BACKOFF_SECONDS[attempt])
        except KeyboardInterrupt:
            result['status'] = 'STOPPED_BY_OPERATOR'
        except (Blocked, OSError, ValueError) as exc:
            reason = str(exc)[:120] if isinstance(exc, Blocked) else type(exc).__name__
            # A second login-start must not overwrite this persistent HOLD
            # with an ordinary one that would become eligible on next start.
            result['status'] = ('HOLD_PREVIOUS_SESSION_UNACKNOWLEDGED'
                                if isinstance(exc, Blocked) and
                                reason.startswith('SUPERVISOR_PRIOR_')
                                else 'HOLD_SUPERVISOR_SAFETY_GATE')
            result['reason_code'] = reason
        except Exception as exc:
            # Unexpected supervisor exceptions are held and never retried.
            result['status'] = 'HOLD_SUPERVISOR_UNEXPECTED'
            result['reason_code'] = type(exc).__name__
        finally:
            if active_child is not None:
                try:
                    stop_active_child_tree(active_child)
                except (Blocked, OSError, ValueError) as exc:
                    result['status'] = 'HOLD_CHILD_SHUTDOWN_UNCERTAIN'
                    result['reason_code'] = (str(exc)[:120] if isinstance(exc, Blocked)
                                             else type(exc).__name__)
            json_dump(state/'supervisor_status.json', result)
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--state', type=Path,
                        default=Path(os.environ.get('LOCALAPPDATA') or Path.home())/'WMM'/'LocalAutoCoder')
    parser.add_argument('--start-script', type=Path,
                        default=Path(__file__).resolve().parents[1]/'scripts'/'START_WMM_AUTOCODER.ps1')
    parser.add_argument('--acknowledge-prior-session', action='store_true',
                        help='operator-only: quarantine RUNNING work after checking old session')
    parser.add_argument('--confirm', default='',
                        help='must be REVIEWED for explicit hold acknowledgement')
    args = parser.parse_args(argv)
    state = args.state.resolve()
    script = args.start_script.resolve()
    if args.acknowledge_prior_session:
        if args.confirm != 'REVIEWED':
            print('HOLD: SUPERVISOR_EXPLICIT_REVIEW_CONFIRMATION_REQUIRED', file=sys.stderr)
            return 2
        try:
            receipt = acknowledge_prior_session(state)
        except (Blocked, OSError, ValueError) as exc:
            print('HOLD:', type(exc).__name__, str(exc)[:120], file=sys.stderr)
            return 2
        print(json.dumps(receipt, ensure_ascii=False, sort_keys=True))
        return 0
    if os.name != 'nt':
        print('HOLD: SUPERVISOR_WINDOWS_ONLY', file=sys.stderr)
        return 2
    if not script.is_file() or script.is_symlink():
        print('HOLD: SUPERVISOR_START_SCRIPT_MISSING', file=sys.stderr)
        return 2
    try:
        repo, inbox_only = read_pc_config(state)
        def spawn():
            current_repo, current_inbox = read_pc_config(state)
            if current_repo != repo or current_inbox != inbox_only:
                raise Blocked('SUPERVISOR_PC_CONFIG_CHANGED_DURING_RUN')
            cmd = ['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass',
                   '-File', str(script), '-RepoPath', str(repo)]
            if inbox_only:
                cmd.append('-LocalInboxOnly')
            # The OS job is a kill-on-close envelope: if this supervisor
            # dies after assignment, Windows tears down its worker family.
            from wmm_windows_job import spawn_guarded_windows_child
            return spawn_guarded_windows_child(cmd, cwd=str(script.parent.parent))
        result = supervise(state, spawn=spawn)
    except (Blocked, OSError, ValueError) as exc:
        print('HOLD:', type(exc).__name__, str(exc)[:120], file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0 if result['status'].startswith('STOPPED_') else 2


if __name__ == '__main__':
    raise SystemExit(main())

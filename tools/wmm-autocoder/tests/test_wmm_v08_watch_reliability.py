"""v0.8 operational regression tests: no false healthy and bounded retries.

Synthetic network failures; no live GitHub or Ollama traffic and no publishing.
"""
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
import time as system_time
from types import SimpleNamespace
from unittest.mock import patch
from urllib import error

SOURCE = Path(__file__).resolve().parents[1] / 'tools' / 'wmm_local_autocoder.py'
spec = importlib.util.spec_from_file_location('wmm_v08_watch_reliability', SOURCE)
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)
REMOTE = 'leedukyoung74-wq/govradar-site'


def git(repo, *args):
    return subprocess.run(['git', *args], cwd=repo, check=True,
                          text=True, capture_output=True).stdout.strip()


class BackoffTests(unittest.TestCase):
    def test_initial_poll_is_due_for_arbitrary_negative_monotonic_origin(self):
        b = M.RemotePollBackoff()
        self.assertTrue(b.due(-10**10))
        self.assertTrue(b.due(-1.0))
        self.assertEqual(b.remaining(-10**10), 0)
        # After the first real request, the configured backoff still applies.
        self.assertEqual(b.record(False, -1000.0), 240)
        self.assertFalse(b.due(-760.001))
        self.assertTrue(b.due(-760.0))

    def test_initial_remaining_is_zero_without_prior_poll(self):
        b = M.RemotePollBackoff()
        self.assertEqual(b.remaining(0.0), 0)
        self.assertTrue(b.due(0.0))

    def test_first_failure_waits_at_least_four_minutes(self):
        b = M.RemotePollBackoff()
        self.assertTrue(b.due(0.0))
        self.assertEqual(b.record(False, 10.0), 240)
        self.assertFalse(b.due(249.9))
        self.assertEqual(b.remaining(249.9), 1)
        self.assertTrue(b.due(250.0))

    def test_repeated_failures_exponentially_backoff_but_cap(self):
        b = M.RemotePollBackoff()
        for count in range(1, 9):
            delay = b.record(False, count * 10000.0)
            self.assertEqual(delay, min(3840, 240 * (2 ** (count - 1))))
        self.assertEqual(b.consecutive_failures, 8)

    def test_success_resets_failure_count_and_interval(self):
        b = M.RemotePollBackoff()
        b.record(False, 0)
        b.record(False, 240)
        self.assertEqual(b.record(True, 999), 240)
        self.assertEqual(b.consecutive_failures, 0)
        self.assertFalse(b.due(1238.999))
        self.assertTrue(b.due(1239))
        self.assertEqual(b.record(False, 1240), 240)

    def test_invalid_backoff_rejected(self):
        for base, high in [(0, 10), (240, 100), (-2, 0)]:
            with self.subTest(base=base, high=high):
                with self.assertRaises(ValueError):
                    M.RemotePollBackoff(base, high)


class WatchAndHealthTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.repo = self.root / 'repo'
        self.repo.mkdir()
        git(self.repo, 'init', '-q')
        (self.repo / 'tools').mkdir()
        (self.repo / 'tools' / 'readme.md').write_text('safe', encoding='utf-8')
        git(self.repo, 'add', '.')
        git(self.repo, '-c', 'user.name=QA', '-c', 'user.email=qa@example.invalid',
            'commit', '-qm', 'initial')
        git(self.repo, 'remote', 'add', 'origin', 'https://github.com/' + REMOTE + '.git')
        self.state = self.root / 'state'
        binding_db = M.db_connect(self.state)
        try:
            M.ensure_state_repo_binding(binding_db, self.repo, self.state)
        finally:
            binding_db.close()
        self.args = ['watch', '--repo', str(self.repo), '--state', str(self.state),
                     '--interval', '30', '--github-repo', REMOTE]

    def tearDown(self):
        self.temp.cleanup()

    def check_health(self):
        return json.loads((self.state / 'health.json').read_text(encoding='utf-8'))

    @staticmethod
    def stopped_watch_clock():
        # Do not patch the globally shared time.sleep module attribute.
        # subprocess uses that SAME module for process.wait(), so a global
        # KeyboardInterrupt injection can kill unrelated Git checks.
        def stop_at_watch_sleep(_seconds):
            raise KeyboardInterrupt()
        return SimpleNamespace(monotonic=system_time.monotonic,
                               time=system_time.time,
                               sleep=stop_at_watch_sleep)

    def test_watch_failing_github_remains_alive_but_marks_intake_hold(self):
        with patch.object(M, 'ingest_github_issues', side_effect=M.Blocked('rate-limited')) as intake, \
             patch.object(M, 'time', self.stopped_watch_clock()):
            result = M.main(self.args)
        self.assertEqual(result, 0)
        intake.assert_called_once()
        health = self.check_health()
        self.assertEqual(health['worker_state'], 'STOPPED')
        self.assertEqual(health['remote_poll_status'], 'HOLD')
        self.assertIn('rate-limited', health['remote_error'])
        self.assertGreaterEqual(health['remote_next_poll_seconds'], 1)

    def test_watch_clock_does_not_patch_subprocess_global_sleep(self):
        original=system_time.sleep
        with patch.object(M, 'time', self.stopped_watch_clock()):
            # subprocess uses the real global time module for wait(); watch
            # injection must be limited to the WMM worker module only.
            self.assertIs(system_time.sleep, original)
            self.assertIs(subprocess.time.sleep, original)
            subprocess.run(['git', '--version'], cwd=self.repo, check=True,
                           capture_output=True, text=True, timeout=5)

    def test_watch_successful_github_intake_then_manual_stop(self):
        with patch.object(M, 'ingest_github_issues', return_value={'queued': 0, 'conflicts': 0}) as intake, \
             patch.object(M, 'time', self.stopped_watch_clock()):
            result = M.main(self.args)
        self.assertEqual(result, 0)
        intake.assert_called_once()
        health = self.check_health()
        self.assertEqual(health['worker_state'], 'STOPPED')
        self.assertEqual(health['remote_poll_status'], 'OK')
        self.assertIsNone(health['remote_error'])

    def test_unexpected_watch_exception_records_failed_not_stopped(self):
        with patch.object(M, 'ingest_local_inbox', side_effect=RuntimeError('synthetic crash')):
            with self.assertRaisesRegex(RuntimeError, 'synthetic crash'):
                M.main(self.args)
        health = self.check_health()
        self.assertEqual(health['worker_state'], 'FAILED')
        self.assertIn('WORKER_EXCEPTION:RuntimeError', health['remote_error'])

    def test_health_command_fails_when_github_intake_is_on_hold(self):
        db = M.db_connect(self.state)
        try:
            M.write_health(db, self.state, 'RUNNING', issue_source=REMOTE,
                           remote_poll_status='HOLD', remote_error='API_RATE_LIMIT')
        finally:
            db.close()
        self.assertEqual(M.main(['health', '--repo', str(self.repo), '--state', str(self.state)]), 2)

    def test_health_command_fails_before_first_github_poll(self):
        db = M.db_connect(self.state)
        try:
            M.write_health(db, self.state, 'RUNNING', issue_source=REMOTE,
                           remote_poll_status='NOT_YET_POLLED')
        finally:
            db.close()
        self.assertEqual(M.main(['health', '--repo', str(self.repo), '--state', str(self.state)]), 2)

    def test_health_command_still_passes_local_inbox_only_running(self):
        db = M.db_connect(self.state)
        try:
            M.write_health(db, self.state, 'RUNNING')
        finally:
            db.close()
        with M.single_runner_lock(self.state):
            self.assertEqual(M.main(['health', '--repo', str(self.repo), '--state', str(self.state)]), 0)

    def test_health_command_passes_when_heartbeat_and_gh_intake_ok(self):
        db = M.db_connect(self.state)
        try:
            M.write_health(db, self.state, 'RUNNING', issue_source=REMOTE,
                           remote_poll_status='OK', remote_checked_at=M.now())
        finally:
            db.close()
        with M.single_runner_lock(self.state):
            self.assertEqual(M.main(['health', '--repo', str(self.repo), '--state', str(self.state)]), 0)


class HTTPFailureDiagnostics(unittest.TestCase):
    def test_http_403_and_429_are_diagnosed_not_treated_as_success(self):
        class Opener:
            def __init__(self, status): self.status = status
            def open(self, req, timeout):
                raise error.HTTPError(req.full_url, self.status, 'failure', {}, None)
        for status in (403, 429, 502):
            with self.subTest(status=status), \
                 patch.object(M.request, 'build_opener', return_value=Opener(status)):
                with self.assertRaisesRegex(M.Blocked, 'GITHUB_HTTP_STATUS_' + str(status)):
                    M.fetch_github_json('https://api.github.com/repos/a/b/issues/1')

    def test_http_non_status_network_errors_still_fail_closed(self):
        class Opener:
            def open(self, req, timeout): raise error.URLError('offline')
        with patch.object(M.request, 'build_opener', return_value=Opener()):
            with self.assertRaisesRegex(M.Blocked, 'GITHUB_ISSUE_FETCH_FAILED'):
                M.fetch_github_json('https://api.github.com/repos/a/b/issues/1')

    def test_backoff_fails_closed_without_unlimited_retry(self):
        b = M.RemotePollBackoff()
        t = 0.0
        attempts = []
        for _ in range(100):  # simulated loop ticks every 30 seconds
            if b.due(t):
                attempts.append(t)
                b.record(False, t)
            t += 30
        # Within 50 minutes, retries must not fire every single 30-second tick.
        self.assertLess(len(attempts), 9)
        self.assertGreaterEqual(len(attempts), 4)


if __name__ == '__main__':
    unittest.main()

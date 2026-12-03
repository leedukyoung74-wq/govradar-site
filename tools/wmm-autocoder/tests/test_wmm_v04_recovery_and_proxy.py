"""v0.4 offline network/privacy, source gate, and crash-recovery tests.

All HTTP traffic is loopback to a SYNTHETIC Ollama stand-in; this never
proves real PC models are installed, nor communicates externally.
"""
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
from urllib import request
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / 'tools/wmm_local_autocoder.py'
spec = importlib.util.spec_from_file_location('wmm_v04_recovery', SOURCE)
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


def git(repo, *args):
    return subprocess.run(['git', *args], cwd=repo, check=True,
                          capture_output=True, text=True).stdout.strip()


class TestHTTPHandler(BaseHTTPRequestHandler):
    """Synthetic local Ollama response provider and redirect fixture."""
    mode = 'ok'

    def log_message(self, *args):
        return

    def do_GET(self):
        if self.mode == 'redirect':
            self.send_response(302)
            self.send_header('Location', 'https://example.com/never-visit')
            self.end_headers()
            return
        if self.mode == 'huge':
            blob = b'x' * 1000
        else:
            blob = json.dumps({"models":[{"name":M.CODER,"digest":"a"*64},{"name":M.REVIEWER,"digest":"b"*64}]}).encode()
        self.send_response(200)
        self.send_header('Content-Length', str(len(blob)))
        self.end_headers()
        self.wfile.write(blob)

    def do_POST(self):
        request_body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        if self.path == '/api/show':
            data=request_body
            blob=json.dumps({"details":{"family":"qwen2" if data["model"]==M.CODER else "granite","format":"gguf"},"license":"Apache License Version 2.0, January 2004 TERMS AND CONDITIONS FOR USE "+("fixture "*200)}).encode()
            self.send_response(200)
            self.send_header('Content-Length',str(len(blob)))
            self.end_headers()
            self.wfile.write(blob)
            return
        if request_body['model'] == M.CODER:
            output = {'summary': 'approved code change',
                      'edits': [{'path': 'tools/demo.py', 'content': 'VALUE = 42\n'}]}
        else:
            output = {'approved': True, 'reason': 'Independent synthetic review'}
        blob = json.dumps({'model':request_body['model'],'done': True, 'response': json.dumps(output)}).encode()
        self.send_response(200)
        self.send_header('Content-Length', str(len(blob)))
        self.end_headers()
        self.wfile.write(blob)


class V04SecurityAndRecovery(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.repo = root / 'repo'
        self.repo.mkdir()
        git(self.repo, 'init', '-q')
        (self.repo / 'tools').mkdir()
        (self.repo / 'tools/demo.py').write_text('VALUE = 1\n', encoding='utf-8')
        git(self.repo, 'add', '.')
        git(self.repo, '-c', 'user.name=QA', '-c', 'user.email=qa@localhost',
            'commit', '-qm', 'seed')
        self.state = root / 'state'
        self.order = {'id': 'WMM-RECOVERY-001',
                      'instruction': 'Replace VALUE 1 by VALUE 42 without changing other files.',
                      'allowed_files': ['tools/demo.py'], 'test_mode': 'static'}

    def tearDown(self):
        git(self.repo, 'worktree', 'prune')
        self.tmp.cleanup()

    def _server(self, mode='ok'):
        class Handler(TestHTTPHandler):
            pass
        Handler.mode = mode
        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join, timeout=3)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return 'http://127.0.0.1:' + str(server.server_port)

    def _completed_crashed_row(self, task=None):
        order = task or self.order
        db = M.db_connect(self.state)
        self.assertEqual(M.submit(db, order), 'QUEUED')
        claimed = M.claim(db)
        self.assertEqual(claimed[0], order['id'])
        base_url = self._server()
        with patch.object(M, 'API', base_url):
            report = M.execute(order, self.repo, self.state)
        self.assertEqual(report['status'], 'LOCAL_REVIEWED_STATIC_ONLY', report)
        self.assertEqual(report['model_backend'], 'ollama_local')
        self.assertEqual(db.execute('SELECT state FROM orders').fetchone()[0], 'RUNNING')
        self.assertEqual(M.mark_interrupted_holds(db), 1)
        return db, report

    def test_local_model_calls_never_use_environment_proxy(self):
        url = self._server()
        with patch.dict(os.environ, {'HTTP_PROXY': 'http://127.0.0.1:9',
                                     'HTTPS_PROXY': 'http://127.0.0.1:9',
                                     'NO_PROXY': ''}), patch.object(M, 'API', url):
            self.assertIn(M.CODER, M.available_models())
            self.assertIn(M.REVIEWER, M.available_models())
        # A proxy handler with {} is intentionally installed by the reader.

    def test_loopback_302_cannot_redirect_source_to_external_host(self):
        url = self._server('redirect')
        req = request.Request(url + '/api/tags', method='GET')
        with self.assertRaisesRegex(M.Blocked, 'OLLAMA_REDIRECT_DENIED'):
            M._read_local_ollama(req, timeout=3, limit=1000)

    def test_windows_device_filenames_rejected_before_git(self):
        for name in ('tools/CON.py', 'tools/nul.js', 'tests/LPT1.py',
                     'src/AUX/foo.py', 'tools/dir./code.py', 'web/COM9.html'):
            with self.subTest(name=name), self.assertRaisesRegex(
                    M.Blocked, 'WINDOWS_DEVICE_OR_ALIAS_PATH'):
                M.relative_path(name)

    def test_windows_case_insensitive_alias_in_allowlist_denied(self):
        data = {**self.order, 'allowed_files': ['tools/demo.py', 'tools/DEMO.py']}
        with self.assertRaisesRegex(M.Blocked, 'DUPLICATE_ALLOWED_FILES'):
            M.validate_order(data)

    def test_nonlocal_model_endpoint_refused_without_network(self):
        req = request.Request('http://example.com/api/generate', data=b'{}', method='POST')
        with patch.object(M.request, 'build_opener') as opener:
            with self.assertRaisesRegex(M.Blocked, 'OLLAMA_NONLOCAL_ENDPOINT'):
                M._read_local_ollama(req, timeout=2, limit=1000)
            opener.assert_not_called()

    def test_oversize_model_response_is_not_truncated_into_success(self):
        url = self._server('huge')
        req = request.Request(url + '/api/tags', method='GET')
        with self.assertRaisesRegex(M.Blocked, 'OLLAMA_RESPONSE_TOO_LARGE'):
            M._read_local_ollama(req, timeout=3, limit=100)

    def test_empty_reviewer_reason_fails_closed(self):
        def models(model, prompt, schema):
            return ({'summary': 'code', 'edits': [{'path': 'tools/demo.py', 'content': 'VALUE=42\n'}]}
                    if model == M.CODER else {'approved': True, 'reason': '   '})
        result = M.execute(self.order, self.repo, self.state,
                           model_call=models, require_models=False)
        self.assertEqual(result['status'], 'HOLD')
        self.assertEqual(result['block_reason'], 'REVIEW_REASON_EMPTY')

    def test_NUL_source_cannot_be_staged(self):
        def models(model, prompt, schema):
            return {'summary': 'unsafe', 'edits': [
                {'path': 'tools/demo.py', 'content': 'VALUE=42\x00\n'}]}
        result = M.execute(self.order, self.repo, self.state,
                           model_call=models, require_models=False)
        self.assertEqual(result['status'], 'HOLD')
        self.assertEqual(result['block_reason'], 'NUL_BYTE_IN_SOURCE')

    def test_resume_proven_ended_job_without_replaying_model(self):
        db, report = self._completed_crashed_row()
        try:
            with patch.object(M, 'ollama_json') as model:
                recovered = M.recover_verified_completions(db, self.repo, self.state)
            self.assertEqual(recovered, {'recovered': 1, 'held': 0})
            model.assert_not_called()
            self.assertEqual(db.execute('SELECT state FROM orders').fetchone()[0],
                             'LOCAL_REVIEWED_STATIC_ONLY')
            self.assertEqual(M.recover_verified_completions(db, self.repo, self.state),
                             {'recovered': 0, 'held': 0})
            self.assertEqual(M.audit_local_commit(self.repo, self.state,
                                                  self.order['id'])['result'], 'LOCAL_COMMIT_VERIFIED')
        finally:
            db.close()

    def test_interrupted_job_without_complete_report_remains_hold(self):
        db = M.db_connect(self.state)
        try:
            M.submit(db, self.order)
            M.claim(db)
            M.mark_interrupted_holds(db)
            self.assertEqual(M.recover_verified_completions(db, self.repo, self.state),
                             {'recovered': 0, 'held': 1})
            self.assertEqual(db.execute('SELECT state FROM orders').fetchone()[0], 'HOLD_INTERRUPTED')
        finally:
            db.close()

    def test_interrupted_job_with_tampered_diff_stays_hold(self):
        db, report = self._completed_crashed_row()
        try:
            loc = self.state / 'reports' / (self.order['id'] + '.json')
            altered = json.loads(loc.read_text(encoding='utf-8'))
            altered['diff_sha256'] = '0' * 64
            loc.write_text(json.dumps(altered), encoding='utf-8')
            self.assertEqual(M.recover_verified_completions(db, self.repo, self.state),
                             {'recovered': 0, 'held': 1})
            self.assertEqual(db.execute('SELECT state FROM orders').fetchone()[0], 'HOLD_INTERRUPTED')
        finally:
            db.close()

    def test_github_recovery_requires_live_approval(self):
        gh_order = {**self.order, 'id': 'GH-000487'}
        db, report = self._completed_crashed_row(gh_order)
        try:
            # This stand-in represents the PRECOMMIT approval check that
            # would be mandatory for any real GitHub task.
            loc = self.state / 'reports' / 'GH-000487.json'
            stored = json.loads(loc.read_text(encoding='utf-8'))
            stored['source_revalidated_before_commit'] = True
            loc.write_text(json.dumps(stored), encoding='utf-8')
            with patch.object(M, 'verify_live_issue', side_effect=M.Blocked('REVOKED')):
                self.assertEqual(M.recover_verified_completions(db, self.repo, self.state,
                                                                'owner/repo'),
                                 {'recovered': 0, 'held': 1})
            self.assertEqual(db.execute('SELECT state FROM orders').fetchone()[0], 'HOLD_INTERRUPTED')
        finally:
            db.close()

    def test_github_recovery_cannot_use_missing_precommit_approval(self):
        gh_order = {**self.order, 'id': 'GH-000487'}
        db, report = self._completed_crashed_row(gh_order)
        try:
            with patch.object(M, 'verify_live_issue') as verify:
                self.assertEqual(M.recover_verified_completions(db, self.repo, self.state,
                                                                'owner/repo'),
                                 {'recovered': 0, 'held': 1})
                verify.assert_not_called()
        finally:
            db.close()

    def test_remote_poll_failure_is_visible_as_degraded_health(self):
        db = M.db_connect(self.state)
        try:
            payload = M.write_health(db, self.state, 'RUNNING',
                                     issue_source='owner/repo', remote_poll_status='HOLD',
                                     remote_checked_at='2026-12-03T00:00:00Z',
                                     remote_error='GITHUB_ISSUE_FETCH_FAILED')
            self.assertEqual(payload['worker_state'], 'RUNNING')
            self.assertEqual(payload['remote_poll_status'], 'HOLD')
            self.assertIn('GITHUB_ISSUE_FETCH_FAILED', payload['remote_error'])
            self.assertFalse(payload['production_published'])
        finally:
            db.close()


if __name__ == '__main__':
    unittest.main()

"""v0.10: invalid JavaScript cannot pass the local static-only review gate."""
import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('wmm_v010_syntax', HERE / 'tools' / 'wmm_local_autocoder.py')
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


class SourceSyntaxGate(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.repo = self.home / 'repo'
        self.repo.mkdir()
        self.state = self.home / 'state'
        (self.repo / 'src').mkdir()
        (self.repo / 'src' / 'example.js').write_text('export const result = 4;\n', encoding='utf-8')
        subprocess.run(['git', 'init', '-q'], cwd=self.repo, check=True)
        subprocess.run(['git', 'add', 'src/example.js'], cwd=self.repo, check=True)
        subprocess.run(['git', '-c', 'user.name=Test', '-c', 'user.email=test@example.org',
                        'commit', '-qm', 'baseline'], cwd=self.repo, check=True)
        self.order = {'id': 'WMM-JS-SYNTAX-01', 'instruction': 'Replace example JavaScript source carefully',
                      'allowed_files': ['src/example.js'], 'test_mode': 'static'}

    @staticmethod
    def fake_model_with(content):
        def model(name, prompt, schema):
            if name == M.CODER:
                return {'summary': 'edited', 'edits': [{'path': 'src/example.js', 'content': content}]}
            return {'approved': True, 'reason': 'This looks syntactically valid to the reviewer.'}
        return model

    def test_invalid_js_is_held_despite_reviewer_approval(self):
        result = M.execute(self.order, self.repo, self.state,
                           model_call=self.fake_model_with('function () {\n'), require_models=False)
        self.assertEqual(result['status'], 'HOLD')
        self.assertIn(result['block_reason'].split(':')[0],
                      ('JAVASCRIPT_SYNTAX_ERROR', 'JAVASCRIPT_PARSER_UNAVAILABLE'))
        self.assertNotIn('commit', result)

    def test_valid_js_commits_only_if_a_parser_is_available(self):
        result = M.execute(self.order, self.repo, self.state,
                           model_call=self.fake_model_with('export const answer = 2 + 2;\n'), require_models=False)
        if M.shutil.which('node'):
            self.assertEqual(result['status'], 'LOCAL_REVIEWED_STATIC_ONLY', result.get('block_reason'))
            self.assertEqual(result['source_syntax_checks'], {'src/example.js': 'node_check_module'})
            self.assertRegex(result['commit'], r'^[0-9a-f]{40}$')
            M.audit_local_commit(self.repo, self.state, self.order['id'])
        else:
            self.assertEqual(result['status'], 'HOLD')
            self.assertEqual(result['block_reason'], 'JAVASCRIPT_PARSER_UNAVAILABLE')

    def test_ts_tsx_jsx_fail_closed_without_verified_parser(self):
        for suffix in ('.ts', '.tsx', '.jsx'):
            with self.subTest(extension=suffix):
                name = 'src/example' + suffix
                (self.repo / name).write_text('const count = 1;\n', encoding='utf-8')
                with self.assertRaisesRegex(M.Blocked, 'JSX_TYPESCRIPT_PARSER_NOT_CONFIGURED'):
                    M.verify_source_syntax(self.repo, name)

    def test_missing_node_is_not_static_success(self):
        with patch.object(M.shutil, 'which', return_value=None):
            with self.assertRaisesRegex(M.Blocked, 'JAVASCRIPT_PARSER_UNAVAILABLE'):
                M.verify_source_syntax(self.repo, 'src/example.js')

    def test_code_is_stdin_and_no_node_options_in_environment(self):
        seen = {}
        def runner(command, **kwargs):
            seen['command'] = command
            seen['kwargs'] = kwargs
            return subprocess.CompletedProcess(command, 0, '', '')
        with patch.object(M.shutil, 'which', return_value='/trusted/bin/node'):
            with patch.dict(os.environ, {'NODE_OPTIONS': '--require evil.js',
                                         'NODE_PATH': '/evil/modules', 'SECRET_TOKEN': 'private'}):
                with patch.object(M.subprocess, 'run', side_effect=runner):
                    self.assertEqual(M.verify_source_syntax(self.repo, 'src/example.js'), 'node_check_module')
        self.assertEqual(seen['command'], ['/trusted/bin/node', '--check', '--input-type=module'])
        self.assertIn('export const result', seen['kwargs']['input'])
        self.assertNotIn('NODE_OPTIONS', seen['kwargs']['env'])
        self.assertNotIn('NODE_PATH', seen['kwargs']['env'])
        self.assertNotIn('SECRET_TOKEN', seen['kwargs']['env'])
        self.assertLessEqual(seen['kwargs']['timeout'], 30)

    def test_node_parser_failure_is_hold_with_no_source_excerpt(self):
        with patch.object(M.shutil, 'which', return_value='/trusted/bin/node'):
            with patch.object(M.subprocess, 'run', return_value=subprocess.CompletedProcess(
                    ['node'], 1, '', 'SECRET source data leak!')):
                with self.assertRaisesRegex(M.Blocked, '^JAVASCRIPT_SYNTAX_ERROR:src/example.js$') as caught:
                    M.verify_source_syntax(self.repo, 'src/example.js')
                self.assertNotIn('SECRET source', str(caught.exception))

    def test_node_timeout_is_not_a_pass(self):
        with patch.object(M.shutil, 'which', return_value='/trusted/bin/node'):
            with patch.object(M.subprocess, 'run', side_effect=subprocess.TimeoutExpired(['node'], 20)):
                with self.assertRaisesRegex(M.Blocked, 'JAVASCRIPT_PARSER_TIMEOUT'):
                    M.verify_source_syntax(self.repo, 'src/example.js')

    def test_markdown_does_not_claim_to_be_parser_validated(self):
        (self.repo / 'src' / 'notes.md').write_text('# A note\n')
        self.assertEqual(M.verify_source_syntax(self.repo, 'src/notes.md'), 'content_diff_only_no_parser')


if __name__ == '__main__':
    unittest.main()

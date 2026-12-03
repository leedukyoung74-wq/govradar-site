"""Windows-only opt-in model helper integration tests with a fake .cmd Ollama.

This file is invoked directly by the Windows GitHub Actions runner. It must
NEVER install Ollama, pull remote models, or access the real user's PC.
"""
import os
from pathlib import Path
import subprocess
import tempfile


def run_case(installed, expected_pull, fail_pull=False):
    script = Path(__file__).resolve().parents[1] / 'scripts' / 'ENSURE_FREE_OLLAMA_MODELS.ps1'
    with tempfile.TemporaryDirectory(prefix='wmm-model-stub-') as td:
        root = Path(td)
        db = root / 'models.txt'
        db.write_text(''.join(x + '\n' for x in installed), encoding='utf-8')
        pulls = root / 'pulls.txt'
        pulls.write_text('', encoding='utf-8')
        stub = root / 'ollama-mock.cmd'
        stub.write_text('''@echo off\r\nsetlocal\r\nif /I "%~1"=="list" (\r\n  echo NAME ID SIZE MODIFIED\r\n  for /f "usebackq delims=" %%%%m in ("%~dp0models.txt") do echo %%%%m abc 1GB today\r\n  exit /b 0\r\n)\r\nif /I "%~1"=="pull" (\r\n  echo %~2>>"%~dp0pulls.txt"\r\n  if exist "%~dp0fail.txt" exit /b 12\r\n  echo %~2>>"%~dp0models.txt"\r\n  exit /b 0\r\n)\r\nexit /b 5\r\n'''.replace('%%%%','%%'), encoding='utf-8')
        if fail_pull:
            (root / 'fail.txt').write_text('yes')
        p = subprocess.run(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass',
                            '-File', str(script), '-OllamaCommand', str(stub)],
                           capture_output=True, text=True, timeout=45)
        actual_pull = [x.strip() for x in pulls.read_text(encoding='utf-8').splitlines() if x.strip()]
        assert actual_pull == expected_pull, (installed, p.stdout, p.stderr, actual_pull, expected_pull)
        assert (p.returncode != 0) == fail_pull, (installed, p.returncode, p.stdout, p.stderr)
        if not fail_pull:
            assert 'LOCAL_MODELS_READY' in p.stdout, (p.stdout,p.stderr)


if __name__ == '__main__':
    if os.name != 'nt':
        raise SystemExit('Windows-only fixture; run under windows-latest')
    coder='qwen2.5-coder:1.5b'
    reviewer='granite3.3:2b'
    run_case([coder,reviewer],[])
    run_case([coder],[reviewer])
    run_case([],[coder,reviewer])
    run_case([],[coder], fail_pull=True)
    print('WINDOWS_MODEL_INSTALL_STUB_4_OF_4_PASS: no real downloads')

"""No real model downloads in CI. Windows behavior tested by a mock Ollama."""
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
PS=(ROOT/'scripts'/'START_WMM_AUTOCODER.ps1').read_text(encoding='utf-8')
HELPER=(ROOT/'scripts'/'ENSURE_FREE_OLLAMA_MODELS.ps1').read_text(encoding='utf-8')

class ModelInstallContract(unittest.TestCase):
    def test_install_uses_reusable_existing_models(self):
        self.assertIn('ENSURE_FREE_OLLAMA_MODELS.ps1', PS)
        self.assertNotIn("& ollama pull 'qwen2.5-coder:1.5b'", PS)
        self.assertNotIn("& ollama pull 'granite3.3:2b'", PS)

    def test_required_models_match_engine(self):
        from importlib import util
        spec=util.spec_from_file_location('wmm_engine_model_contract', ROOT/'tools'/'wmm_local_autocoder.py')
        module=util.module_from_spec(spec); spec.loader.exec_module(module)
        self.assertIn(module.CODER, HELPER)
        self.assertIn(module.REVIEWER, HELPER)

    def test_verified_local_presence_before_success(self):
        self.assertIn('$present.Contains($model)', HELPER)
        self.assertIn('Get-LocalModelNames', HELPER)
        self.assertIn('MODEL_NOT_PRESENT_AFTER_PULL', HELPER)
        self.assertIn('OLLAMA_LOCAL_LIST_FAILED', HELPER)
        self.assertIn('FREE_MODEL_PULL_FAILED', HELPER)

    def test_no_external_paid_api_or_autostart(self):
        low=HELPER.lower()
        self.assertNotIn('https://', low)
        self.assertNotIn('schtasks', low)
        self.assertNotIn('git push', low)

    def test_pilot_checks_official_branch_and_origin_before_download(self):
        self.assertIn('PILOT_REQUIRES_SRC_BRANCH', PS)
        self.assertIn('PILOT_ORIGIN_MISMATCH', PS)
        self.assertIn('leedukyoung74-wq/govradar-site', PS)
        self.assertLess(PS.index('PILOT_REQUIRES_SRC_BRANCH'), PS.index('if ($InstallFreeModels)'))
        self.assertLess(PS.index('PILOT_ORIGIN_MISMATCH'), PS.index('if ($InstallFreeModels)'))

    def test_verify_each_pull_before_attempting_next(self):
        self.assertIn('$present = Get-LocalModelNames', HELPER)
        self.assertLess(HELPER.index('MODEL_NOT_PRESENT_AFTER_PULL'),
                        HELPER.index('$verified = Get-LocalModelNames'))

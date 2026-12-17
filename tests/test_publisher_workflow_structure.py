"""Regression guard for reusable publisher workflow text (no secrets or network)."""
from pathlib import Path
import re
import unittest


class PublisherWorkflowStructureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = (Path(__file__).resolve().parents[1] /
                        ".github" / "workflows" / "publish.yml").read_text(encoding="utf-8")

    def test_single_ordered_step_sequence(self):
        names = re.findall(r"^      - name: (.+)$", self.workflow, re.M)
        self.assertEqual(len(names), 8)
        for actual, prefix in zip(names, (
            "Validate inputs", "Prepare", "Restore data", "Build", "Publish (",
            "Verify live content", "Roll back ONLY", "Status summary",
        )):
            self.assertTrue(actual.startswith(prefix), actual)
        self.assertEqual(self.workflow.count("      - name: Build"), 1)
        self.assertNotIn("\n /tmp/setup.log", self.workflow)

    def test_restore_has_only_bounded_allowlisted_diagnostics(self):
        restore = self.workflow.split("      - name: Restore data", 1)[1].split(
            "      - name: Build", 1)[0]
        lines = [line.strip() for line in restore.splitlines()
                 if line.strip().startswith("grep -E ")]
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith("grep -E '^country_overlay: BLOCKED_ROW "))
        self.assertTrue(lines[0].endswith("$' /tmp/setup.log | tail -50 || true"))
        self.assertNotIn("tail -3 /tmp/setup.log", restore)
        self.assertNotIn("tail -20 /tmp/setup.log", restore)
        self.assertIn('echo "::error::복원 실패"; exit 1;', restore)

    def test_pinned_workflow_retains_existing_safety_contract(self):
        for required in (
            "workflow_call:", "dry_run: { type: boolean, default: true",
            "environment: govradar-publish", "cancel-in-progress: false",
            "PUBLISH_DRY_RUN=", "Verify live content",
            "Roll back ONLY our own commit", "grep -qE \"FAILED|PARTIAL\"",
        ):
            self.assertIn(required, self.workflow)
        self.assertNotIn("workflow_dispatch:", self.workflow)
        self.assertNotIn("schedule:", self.workflow)


if __name__ == "__main__":
    unittest.main()

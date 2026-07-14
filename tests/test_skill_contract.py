import unittest
from pathlib import Path


SKILL_FILE = Path(__file__).resolve().parents[1] / "SKILL.md"


class SkillContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = SKILL_FILE.read_text(encoding="utf-8")

    def test_frontmatter_is_discoverable(self):
        self.assertIn("name: codex-task-watchdog", self.text)
        self.assertRegex(self.text, r"description: Use when .*(stuck|stalled|卡住)")

    def test_requires_three_evidence_sources(self):
        for required in (
            "list_threads",
            "read_thread",
            "session",
            "watchdog_policy.py",
        ):
            self.assertIn(required, self.text)

    def test_has_timing_and_recovery_thresholds(self):
        for required in (
            "8 minutes",
            "12 minutes",
            "20 minutes",
            "5 minutes",
            "three tasks per run",
        ):
            self.assertIn(required, self.text)
        self.assertNotIn("two nudges per hour", self.text)

    def test_running_operations_fail_closed(self):
        self.assertIn("running tool", self.text)
        self.assertIn("do not nudge", self.text)
        self.assertIn("missing or conflicting", self.text)

    def test_nudge_is_marked_and_scope_preserving(self):
        self.assertIn("[codex-task-watchdog:nudge]", self.text)
        self.assertIn("Do not expand scope", self.text)
        self.assertIn("Do not rerun costly", self.text)

    def test_pause_resume_preserves_original_task(self):
        for required in (
            "[codex-task-watchdog:pause]",
            "[codex-task-watchdog:resume]",
            "native interrupt",
            "manual pause",
            "same task",
            "same path",
            "same model",
            "inspect the last tool or command result",
        ):
            self.assertIn(required, self.text)

    def test_unacknowledged_manual_pause_is_renudged(self):
        for required in (
            "every 5 minutes",
            "`renudge`",
            "仍未检测到停止或实质进展",
            "Each renudge writes a new `[codex-task-watchdog:pause]` marker",
        ):
            self.assertIn(required, self.text)

    def test_lifecycle_and_cleanup_actions_are_explicitly_forbidden(self):
        forbidden_tools = (
            "create_thread",
            "fork_thread",
            "handoff_thread",
            "set_thread_archived",
        )
        for tool in forbidden_tools:
            self.assertRegex(self.text, rf"NEVER call[^\n]*{tool}")
        self.assertIn("NEVER delete or compress sessions", self.text)
        self.assertIn("NEVER restart or kill Codex", self.text)

    def test_no_action_is_silent(self):
        self.assertIn("If no task qualifies, finish silently", self.text)


if __name__ == "__main__":
    unittest.main()

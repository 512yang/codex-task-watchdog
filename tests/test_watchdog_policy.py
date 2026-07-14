import json
import subprocess
import sys
import unittest
from pathlib import Path


SKILL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_DIR / "scripts"))

from watchdog_policy import decide


class WatchdogPolicyTests(unittest.TestCase):
    def decide(self, **overrides):
        values = {
            "status": "active",
            "turn_status": "inProgress",
            "age_minutes": 13,
            "session_age_minutes": 13,
            "running_tool": False,
            "minutes_since_nudge": None,
            "minutes_since_pause": None,
            "recovery_pending": False,
            "interrupt_available": False,
            "evidence_consistent": True,
            "query_failed": False,
            "is_watchdog": False,
        }
        values.update(overrides)
        return decide(**values)

    def test_recent_task_is_skipped(self):
        self.assertEqual(self.decide(age_minutes=4).action, "skip")

    def test_observation_window_does_not_nudge(self):
        self.assertEqual(self.decide(age_minutes=9).action, "observe")

    def test_confirmed_stall_is_nudged(self):
        self.assertEqual(self.decide(age_minutes=13).action, "nudge")

    def test_running_tool_is_never_nudged(self):
        self.assertEqual(self.decide(running_tool=True).action, "skip")

    def test_existing_nudge_waits_for_pause_threshold(self):
        self.assertEqual(
            self.decide(age_minutes=17, session_age_minutes=17, minutes_since_nudge=5).action,
            "observe",
        )

    def test_stalled_task_is_interrupted_after_nudge_when_supported(self):
        self.assertEqual(
            self.decide(
                age_minutes=20,
                session_age_minutes=20,
                minutes_since_nudge=8,
                interrupt_available=True,
            ).action,
            "interrupt",
        )

    def test_stalled_task_requests_manual_pause_without_native_interrupt(self):
        self.assertEqual(
            self.decide(
                age_minutes=20,
                session_age_minutes=20,
                minutes_since_nudge=8,
            ).action,
            "manual_pause",
        )

    def test_interrupted_task_with_recovery_marker_resumes(self):
        self.assertEqual(
            self.decide(
                status="idle",
                turn_status="interrupted",
                age_minutes=21,
                session_age_minutes=1,
                recovery_pending=True,
            ).action,
            "resume",
        )

    def test_pending_manual_pause_is_renudged_after_five_minutes(self):
        self.assertEqual(
            self.decide(
                age_minutes=25,
                session_age_minutes=1,
                minutes_since_pause=5,
                recovery_pending=True,
            ).action,
            "renudge",
        )

    def test_pending_manual_pause_waits_before_renudging(self):
        self.assertEqual(
            self.decide(
                age_minutes=24,
                session_age_minutes=1,
                minutes_since_pause=4,
                recovery_pending=True,
            ).action,
            "observe",
        )

    def test_pending_manual_pause_does_not_renudge_running_operation(self):
        self.assertEqual(
            self.decide(
                age_minutes=30,
                session_age_minutes=1,
                minutes_since_pause=10,
                recovery_pending=True,
                running_tool=True,
            ).action,
            "skip",
        )

    def test_idle_task_without_recovery_marker_is_not_resumed(self):
        self.assertEqual(
            self.decide(
                status="idle",
                turn_status="interrupted",
                age_minutes=21,
                recovery_pending=False,
            ).action,
            "skip",
        )

    def test_non_active_task_is_skipped(self):
        self.assertEqual(self.decide(status="idle", age_minutes=30).action, "skip")

    def test_non_running_turn_is_skipped(self):
        self.assertEqual(
            self.decide(turn_status="completed", age_minutes=30).action,
            "skip",
        )

    def test_conflicting_evidence_is_skipped(self):
        self.assertEqual(
            self.decide(age_minutes=30, evidence_consistent=False).action,
            "skip",
        )

    def test_watchdog_never_nudges_itself(self):
        self.assertEqual(self.decide(age_minutes=30, is_watchdog=True).action, "skip")

    def test_query_failure_fails_closed(self):
        self.assertEqual(self.decide(query_failed=True).action, "skip")

    def test_stale_thread_with_recent_session_write_is_skipped(self):
        self.assertEqual(
            self.decide(age_minutes=30, session_age_minutes=2).action,
            "skip",
        )

    def test_missing_session_evidence_fails_closed(self):
        self.assertEqual(
            self.decide(age_minutes=30, session_age_minutes=None).action,
            "skip",
        )

    def test_cli_emits_machine_readable_decision(self):
        command = [
            sys.executable,
            str(SKILL_DIR / "scripts" / "watchdog_policy.py"),
            "--status",
            "active",
            "--turn-status",
            "inProgress",
            "--age-minutes",
            "13",
            "--session-age-minutes",
            "13",
            "--running-tool",
            "false",
            "--minutes-since-nudge",
            "none",
            "--minutes-since-pause",
            "none",
            "--recovery-pending",
            "false",
            "--interrupt-available",
            "false",
            "--evidence-consistent",
            "true",
            "--query-failed",
            "false",
            "--is-watchdog",
            "false",
        ]
        result = subprocess.run(command, capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(result.stdout)["action"], "nudge")

    def test_cli_has_no_hourly_nudge_limit(self):
        command = [
            sys.executable,
            str(SKILL_DIR / "scripts" / "watchdog_policy.py"),
            "--help",
        ]
        result = subprocess.run(command, capture_output=True, text=True, check=True)
        self.assertNotIn("hourly-nudges", result.stdout)


if __name__ == "__main__":
    unittest.main()

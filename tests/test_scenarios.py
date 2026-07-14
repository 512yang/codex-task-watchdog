import json
import sys
import unittest
from pathlib import Path


SKILL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_DIR / "scripts"))

from watchdog_policy import decide


class ScenarioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture = SKILL_DIR / "tests" / "fixtures" / "scenarios.json"
        cls.scenarios = json.loads(fixture.read_text(encoding="utf-8"))

    def test_all_scenarios_match_expected_action(self):
        for scenario in self.scenarios:
            with self.subTest(scenario=scenario["name"]):
                result = decide(**scenario["facts"])
                self.assertEqual(result.action, scenario["expected_action"])

    def test_recovery_actions_are_limited_to_explicit_scenarios(self):
        actions = {
            item["name"]: decide(**item["facts"]).action
            for item in self.scenarios
            if decide(**item["facts"]).action in {"interrupt", "manual_pause", "renudge", "resume"}
        }
        self.assertEqual(
            actions,
            {
                "pause-with-native-interrupt": "interrupt",
                "pause-without-native-interrupt": "manual_pause",
                "renudge-unacknowledged-pause": "renudge",
                "resume-after-interruption": "resume",
            },
        )


if __name__ == "__main__":
    unittest.main()

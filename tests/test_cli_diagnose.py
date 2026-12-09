"""The diagnose command prints the temporal diagnostics of a scenario."""

from __future__ import annotations

import json
import subprocess
import sys
import unittest

from rbco.graphs.diagnostics import summarize_temporal_graph
from rbco.scenarios import build_scenario


def run_cli(*arguments: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "rbco", *arguments],
        capture_output=True,
        text=True,
        timeout=120,
    )


class TestDiagnoseCommand(unittest.TestCase):
    def test_text_output_names_horizon_and_coordinates(self):
        expected = summarize_temporal_graph(
            build_scenario("chain", seed=0).graph
        )
        completed = run_cli("diagnose", "chain", "--seed", "0")

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("family chain seed 0", completed.stdout)
        self.assertIn(f"horizon {expected.horizon}", completed.stdout)
        self.assertIn(
            f"coordinates {expected.coordinate_count}",
            completed.stdout,
        )
        self.assertIn("review flags", completed.stdout)

    def test_json_output_matches_the_diagnostics_object(self):
        expected = summarize_temporal_graph(
            build_scenario("mesh", seed=1).graph
        )
        completed = run_cli("diagnose", "mesh", "--seed", "1", "--json")

        self.assertEqual(completed.returncode, 0, completed.stderr)
        payload = json.loads(completed.stdout)

        self.assertEqual(payload["family"], "mesh")
        self.assertEqual(payload["seed"], 1)
        self.assertEqual(payload["diagnostics"], expected.as_dict())

    def test_an_unknown_family_exits_two(self):
        completed = run_cli("diagnose", "torus")

        self.assertEqual(completed.returncode, 2)
        self.assertTrue(completed.stderr.startswith("ERROR "))

    def test_a_non_integer_seed_is_a_usage_error(self):
        completed = run_cli("diagnose", "chain", "--seed", "half")

        self.assertEqual(completed.returncode, 2)


if __name__ == "__main__":
    unittest.main()

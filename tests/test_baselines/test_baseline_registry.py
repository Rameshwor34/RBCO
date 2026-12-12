"""The registry must distinguish implemented baselines from missing ones."""

from __future__ import annotations

import subprocess
import sys
import unittest

from rbco.baselines.centrality_hardening import BRIEF_LABELS, BRIEF_TO_NAME
from rbco.baselines import sample_average_cvar_schedule, static_robust_schedule


class TestBaselineRegistry(unittest.TestCase):
    def test_cli_labels_every_brief_baseline_as_implemented(self):
        process = subprocess.run(
            [sys.executable, "-m", "rbco", "baselines"],
            cwd=".",
            text=True,
            capture_output=True,
        )

        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertRegex(process.stdout, r"(?m)^B4\s+sample-average-cvar")
        self.assertRegex(process.stdout, r"(?m)^B5\s+static-robust")

    def test_every_brief_label_maps_to_a_stored_method_name(self):
        self.assertEqual(len(BRIEF_LABELS), 6)
        self.assertEqual(BRIEF_TO_NAME["B4"], "sample-average-cvar")
        self.assertEqual(BRIEF_TO_NAME["B5"], "static-robust")

    def test_b4_implementation_is_exported(self):
        self.assertTrue(callable(sample_average_cvar_schedule))
        self.assertTrue(callable(static_robust_schedule))

    def test_implemented_labels_keep_their_method_names(self):
        self.assertEqual(BRIEF_TO_NAME["B1"], "static")
        self.assertEqual(BRIEF_TO_NAME["B2"], "centrality-hardening")
        self.assertEqual(BRIEF_TO_NAME["B3"], "greedy")
        self.assertEqual(BRIEF_TO_NAME["B6"], "risk-agnostic")


if __name__ == "__main__":
    unittest.main()

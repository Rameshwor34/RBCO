"""The registry must distinguish implemented baselines from missing ones."""

from __future__ import annotations

import subprocess
import sys
import unittest

from rbco.baselines.centrality_hardening import BRIEF_LABELS, BRIEF_TO_NAME
from rbco.baselines import comparison


class TestBaselineRegistry(unittest.TestCase):
    def test_cli_labels_missing_b4_and_b5_as_not_implemented(self):
        process = subprocess.run(
            [sys.executable, "-m", "rbco", "baselines"],
            cwd=".",
            text=True,
            capture_output=True,
        )

        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertRegex(process.stdout, r"(?m)^B4\s+NOT IMPLEMENTED")
        self.assertRegex(process.stdout, r"(?m)^B5\s+NOT IMPLEMENTED")
        self.assertNotRegex(process.stdout, r"(?m)^sample-average\s")
        self.assertNotRegex(process.stdout, r"(?m)^static-robust\s")

    def test_registry_has_no_method_name_for_unimplemented_baselines(self):
        self.assertEqual(len(BRIEF_LABELS), 6)
        self.assertIsNone(BRIEF_TO_NAME["B4"])
        self.assertIsNone(BRIEF_TO_NAME["B5"])

    def test_misleading_b4_stub_is_not_exported_or_defined(self):
        self.assertFalse(hasattr(comparison, "sample_average_schedule"))

    def test_implemented_labels_keep_their_method_names(self):
        self.assertEqual(BRIEF_TO_NAME["B1"], "static")
        self.assertEqual(BRIEF_TO_NAME["B2"], "centrality-hardening")
        self.assertEqual(BRIEF_TO_NAME["B3"], "greedy")
        self.assertEqual(BRIEF_TO_NAME["B6"], "risk-agnostic")


if __name__ == "__main__":
    unittest.main()

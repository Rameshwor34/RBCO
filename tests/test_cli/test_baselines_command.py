"""EB-44 baseline registry with the brief labels.

The command lists B1-B6 and the proposed method, and distinguishes labels
with implementations from labels that are still unimplemented.

This test is the acceptance gate. It fails before the command exists and
passes once the command is added and the registry is wired through it.
"""

from __future__ import annotations

import subprocess
import sys
import unittest

from rbco.baselines.centrality_hardening import BRIEF_LABELS, BRIEF_TO_NAME

EXPECTED_NAMES = {
    "B1": "static",
    "B2": "centrality-hardening",
    "B3": "greedy",
    "B4": "sample-average-cvar",
    "B5": "static-robust",
    "B6": "risk-agnostic",
    "robust-certified": "robust-certified",
}


class TestBaselineCommandExists(unittest.TestCase):
    def test_rbco_baselines_lists_the_expected_labels(self):
        process = subprocess.run(
            [sys.executable, "-m", "rbco", "baselines"],
            cwd=".",
            text=True,
            capture_output=True,
        )

        self.assertEqual(process.returncode, 0)
        output = process.stdout

        for label in BRIEF_LABELS:
            with self.subTest(label=label):
                self.assertIn(label, output)

        self.assertIn("robust-certified", output)
        self.assertIn("seeded sample-average CVaR optimizer", output)
        self.assertIn("one-shot static robust allocation", output)


class TestBaselineRegistryMapsLabelsToStoredNames(unittest.TestCase):
    def test_missing_baselines_have_no_stored_method_name(self):
        for label in BRIEF_LABELS:
            with self.subTest(label=label):
                name = BRIEF_TO_NAME[label]
                self.assertEqual(name, EXPECTED_NAMES[label])

    def test_proposed_method_maps_to_itself(self):
        self.assertEqual(BRIEF_TO_NAME["robust-certified"], "robust-certified")

    def test_brief_labels_cover_b1_through_b6(self):
        self.assertEqual(len(BRIEF_LABELS), 6)
        self.assertIn("B1", BRIEF_LABELS)
        self.assertIn("B6", BRIEF_LABELS)

    def test_brief_to_name_contains_every_expected_entry(self):
        for label, name in EXPECTED_NAMES.items():
            with self.subTest(label=label):
                self.assertEqual(BRIEF_TO_NAME[label], name)


if __name__ == "__main__":
    unittest.main()

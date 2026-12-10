"""EB-44 baseline registry with the brief labels.

The backlog item wants a `rbco baselines` command that lists B1-B6 and the
proposed method, and verifies that every brief label maps to a stored method
name that actually exists in the tree.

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
    "B4": "sample-average",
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


class TestBaselineRegistryMapsLabelsToStoredNames(unittest.TestCase):
    def test_every_brief_label_maps_to_a_stored_name(self):
        for label in BRIEF_LABELS:
            with self.subTest(label=label):
                name = BRIEF_TO_NAME[label]
                self.assertIn(name, EXPECTED_NAMES.values())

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

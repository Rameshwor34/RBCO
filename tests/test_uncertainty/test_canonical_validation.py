"""Report every defect in a canonical uncertainty file."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from rbco.scenarios import build_scenario
from rbco.uncertainty import validate_canonical_json
from rbco.uncertainty.serialization import (
    SCHEMA_VERSION,
    to_canonical_dict,
    to_canonical_json,
)


def run_cli(*arguments: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "rbco", *arguments],
        capture_output=True,
        text=True,
        timeout=120,
    )


class TestCanonicalValidation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.uncertainty = build_scenario("chain", seed=0).uncertainty
        cls.payload = to_canonical_dict(cls.uncertainty)

    def _report(self, payload):
        return validate_canonical_json(json.dumps(payload))

    def test_a_canonical_set_is_valid(self):
        report = validate_canonical_json(to_canonical_json(self.uncertainty))

        self.assertTrue(report.ok, report.issues)
        self.assertEqual(
            report.coordinate_count,
            len(self.uncertainty.coordinates),
        )

    def test_an_unknown_schema_is_reported(self):
        payload = dict(self.payload, schema="rbco.uncertainty.budgeted.v99")
        report = self._report(payload)

        self.assertEqual(report.issues[0].field, "schema")
        self.assertIn("v99", report.issues[0].message)

    def test_a_missing_field_is_reported(self):
        payload = dict(self.payload)
        del payload["gamma_u"]
        report = self._report(payload)

        self.assertEqual(len(report.issues), 1)
        self.assertEqual(report.issues[0].field, "gamma_u")
        self.assertIn("missing", report.issues[0].message)

    def test_an_unexpected_field_is_reported(self):
        payload = dict(self.payload, extra=1)
        report = self._report(payload)

        self.assertEqual(len(report.issues), 1)
        self.assertIn("unexpected", report.issues[0].message)

    def test_a_duplicate_coordinate_is_reported(self):
        payload = json.loads(to_canonical_json(self.uncertainty))
        payload["coordinates"][1] = dict(payload["coordinates"][0])
        report = self._report(payload)

        messages = [issue.message for issue in report.issues]
        self.assertTrue(any("duplicate coordinate" in text for text in messages))

    def test_a_probability_outside_the_unit_interval_is_reported(self):
        payload = json.loads(to_canonical_json(self.uncertainty))
        payload["upper_probabilities"][0] = {
            "numerator": 3,
            "denominator": 2,
        }
        report = self._report(payload)

        messages = [issue.message for issue in report.issues]
        self.assertTrue(any("must lie in [0, 1]" in text for text in messages))

    def test_a_length_mismatch_is_reported(self):
        payload = json.loads(to_canonical_json(self.uncertainty))
        payload["nominal_probabilities"].pop()
        report = self._report(payload)

        messages = [issue.message for issue in report.issues]
        self.assertTrue(
            any("one entry per coordinate" in text for text in messages)
        )

    def test_invalid_json_is_reported_not_raised(self):
        report = validate_canonical_json("{nope")

        self.assertEqual(report.issues[0].field, "json")
        self.assertEqual(report.issues[0].location, "document")

    def test_every_defect_is_reported_together(self):
        payload = json.loads(to_canonical_json(self.uncertainty))
        payload["schema"] = "other"
        payload["upper_probabilities"][0] = "high"
        report = self._report(payload)

        fields = {issue.field for issue in report.issues}
        self.assertIn("schema", fields)
        self.assertIn("fraction", fields)

    def test_the_command_passes_a_canonical_file(self):
        with tempfile.TemporaryDirectory() as name:
            path = Path(name) / "uncertainty.json"
            path.write_text(to_canonical_json(self.uncertainty), encoding="utf-8")
            completed = run_cli("validate-uncertainty", "--file", str(path))

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(
            completed.stdout.strip(),
            f"coordinates {len(self.uncertainty.coordinates)} valid",
        )

    def test_the_command_exits_four_on_a_doctored_file(self):
        payload = json.loads(to_canonical_json(self.uncertainty))
        payload["schema"] = "other"

        with tempfile.TemporaryDirectory() as name:
            path = Path(name) / "uncertainty.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            completed = run_cli("validate-uncertainty", "--file", str(path))

        self.assertEqual(completed.returncode, 4, completed.stderr)
        self.assertIn("ISSUE document: schema:", completed.stdout)

    def test_the_command_reports_a_missing_file(self):
        completed = run_cli(
            "validate-uncertainty",
            "--file",
            str(Path(tempfile.gettempdir()) / "rbco-absent.json"),
        )

        self.assertEqual(completed.returncode, 2)
        self.assertTrue(completed.stderr.startswith("ERROR "))


if __name__ == "__main__":
    unittest.main()

"""Results validation: every problem is found, with its row number.

The fixture writes a valid file through the real runner, then breaks one
thing at a time in a copy. A check that only tested the healthy file would
not show that the check can fail.
"""

from __future__ import annotations

import csv
from fractions import Fraction
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from rbco.experiments import (
    RESULTS_NAME,
    GridConfig,
    execute,
    read_results,
    validate_results,
)


class TestValidation(unittest.TestCase):

    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.run = Path(self._temporary.name) / "run"
        execute(
            GridConfig(
                families=("chain",),
                seeds=(0,),
                family_parameters={"chain": {"length": 2}},
                absolute_tolerance=Fraction(1, 64),
            ),
            self.run,
        )
        self.path = self.run / RESULTS_NAME
        self.fieldnames = list(read_results(self.path)[0])

    def tearDown(self):
        self._temporary.cleanup()

    def _write(self, rows, fieldnames=None):
        with self.path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=fieldnames or self.fieldnames,
            )
            writer.writeheader()

            if fieldnames is None:
                writer.writerows(rows)
            else:
                for row in rows:
                    writer.writerow(row)

    def _rows(self):
        return [dict(row) for row in read_results(self.path)]

    def test_a_valid_run_is_valid(self):
        report = validate_results(self.path)

        self.assertTrue(report.ok, report.issues)
        self.assertEqual(report.rows, 7)

    def test_a_missing_file_is_an_error(self):
        with self.assertRaises(FileNotFoundError):
            validate_results(self.run / "absent.csv")

    def test_a_wrong_header_is_reported_without_rows(self):
        self._write([], fieldnames=["family", "method"])
        report = validate_results(self.path)

        self.assertFalse(report.ok)
        self.assertEqual(report.rows, 0)
        self.assertEqual(report.issues[0].row, None)
        self.assertEqual(report.issues[0].field, "header")

    def test_a_non_rational_risk_is_reported_with_its_row(self):
        rows = self._rows()
        rows[1]["nominal_risk"] = "half"
        self._write(rows)
        report = validate_results(self.path)

        self.assertEqual(len(report.issues), 1)
        self.assertEqual(report.issues[0].row, 2)
        self.assertEqual(report.issues[0].field, "nominal_risk")
        self.assertIn("not a rational", report.issues[0].message)

    def test_a_probability_outside_the_unit_interval_is_reported(self):
        rows = self._rows()
        rows[0]["upper_bound"] = "5/4"
        self._write(rows)
        report = validate_results(self.path)

        self.assertEqual(len(report.issues), 1)
        self.assertIn("outside [0, 1]", report.issues[0].message)

    def test_an_unknown_status_is_reported(self):
        rows = self._rows()
        rows[0]["status"] = "probably_fine"
        self._write(rows)
        report = validate_results(self.path)

        self.assertEqual(len(report.issues), 1)
        self.assertEqual(report.issues[0].field, "status")

    def test_a_duplicate_row_is_reported(self):
        rows = self._rows()
        rows.append(dict(rows[0]))
        self._write(rows)
        report = validate_results(self.path)

        self.assertEqual(len(report.issues), 1)
        self.assertEqual(report.issues[0].field, "method")
        self.assertEqual(report.issues[0].row, 8)
        self.assertIn("duplicate row", report.issues[0].message)

    def test_a_bad_grant_list_is_reported(self):
        rows = self._rows()
        rows[0]["grants_per_transition"] = "[1, -2]"
        self._write(rows)
        report = validate_results(self.path)

        self.assertEqual(len(report.issues), 1)
        self.assertIn(
            "nonnegative integers",
            report.issues[0].message,
        )

    def test_every_problem_is_reported_in_one_pass(self):
        rows = self._rows()
        rows[0]["status"] = "wrong"
        rows[2]["lower_bound"] = "x/y"
        rows[4]["parameters"] = "[]"
        self._write(rows)
        report = validate_results(self.path)

        self.assertEqual(
            [(issue.row, issue.field) for issue in report.issues],
            [(1, "status"), (3, "lower_bound"), (5, "parameters")],
        )

    def test_b4_selection_seed_and_evidence_label_are_validated(self):
        rows = self._rows()
        b4 = next(row for row in rows if row["method"] == "sample-average-cvar")
        b4["selection_seed"] = "not-a-seed"
        self._write(rows)
        report = validate_results(self.path)
        self.assertEqual(
            [(issue.row, issue.field) for issue in report.issues],
            [(4, "selection_seed")],
        )

        rows = self._rows()
        b4 = next(row for row in rows if row["method"] == "sample-average-cvar")
        b4["selection_seed"] = "0"
        rows[0]["risk_evidence_class"] = "simulation_estimate"
        self._write(rows)
        report = validate_results(self.path)
        self.assertEqual(
            [(issue.row, issue.field) for issue in report.issues],
            [(1, "risk_evidence_class")],
        )

    def test_the_command_exits_four_on_issues_and_zero_when_valid(self):
        healthy = subprocess.run(
            [
                sys.executable,
                "-m",
                "rbco",
                "validate",
                "--run",
                str(self.run),
            ],
            capture_output=True,
            text=True,
            timeout=120,
        )
        self.assertEqual(healthy.returncode, 0, healthy.stderr)
        self.assertIn("rows 7 valid", healthy.stdout)

        rows = self._rows()
        rows[0]["status"] = "wrong"
        self._write(rows)

        broken = subprocess.run(
            [
                sys.executable,
                "-m",
                "rbco",
                "validate",
                "--run",
                str(self.run),
            ],
            capture_output=True,
            text=True,
            timeout=120,
        )
        self.assertEqual(broken.returncode, 4, broken.stderr)
        self.assertIn("ISSUE row 1: status", broken.stdout)

    def test_the_command_reports_a_missing_file_as_an_error(self):
        completed = subprocess.run(
            [
                sys.executable,
                "-m",
                "rbco",
                "validate",
                "--run",
                str(Path(self._temporary.name) / "absent"),
            ],
            capture_output=True,
            text=True,
            timeout=120,
        )

        self.assertEqual(completed.returncode, 2)
        self.assertTrue(completed.stderr.startswith("ERROR "))


if __name__ == "__main__":
    unittest.main()

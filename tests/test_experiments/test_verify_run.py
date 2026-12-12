"""Whole-run verification: every cell must reproduce."""

from __future__ import annotations

import csv
from fractions import Fraction
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from rbco.baselines.registered import REGISTERED_METHOD_ORDER
from rbco.experiments import (
    RESULTS_NAME,
    GridConfig,
    execute,
    verify_run,
)


def run_cli(*arguments: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "rbco", *arguments],
        capture_output=True,
        text=True,
        timeout=600,
    )


class TestVerifyRun(unittest.TestCase):
    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.run = Path(self._temporary.name) / "run"
        execute(GridConfig(families=("chain",), seeds=(0,)), self.run)

    def tearDown(self):
        self._temporary.cleanup()

    def _edit_first_row(self, field: str, value: str | None = None):
        path = self.run / RESULTS_NAME

        with path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            fieldnames = list(reader.fieldnames)
            rows = list(reader)

        if value is None:
            stored = Fraction(rows[0][field])
            shifted = stored + Fraction(1, 1000)
            value = f"{shifted.numerator}/{shifted.denominator}"

        rows[0][field] = value

        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

        return rows[0]

    def test_an_honest_run_verifies(self):
        report = verify_run(self.run)

        self.assertTrue(report.matches, report.mismatched_cells)
        self.assertEqual(len(report.cells), 1)
        self.assertEqual(
            len(report.cells[0].methods),
            len(REGISTERED_METHOD_ORDER),
        )
        self.assertEqual(report.recorded_commit, report.current_commit)

    def test_an_edited_value_is_named_by_cell_method_and_field(self):
        row = self._edit_first_row("upper_bound")
        report = verify_run(self.run)

        self.assertFalse(report.matches)

        mismatch = report.mismatched_cells[0].mismatches[0]
        self.assertEqual(mismatch.method, row["method"])
        self.assertEqual(mismatch.field, "upper_bound")
        self.assertEqual(mismatch.stored, row["upper_bound"])
        self.assertEqual(
            report.mismatched_cells[0].fingerprint,
            row["cell_fingerprint"],
        )

    def test_the_command_exits_zero_on_an_honest_run(self):
        completed = run_cli("verify", "--run", str(self.run))

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("cells total=1 verified=1 mismatched=0", completed.stdout)
        self.assertIn("recorded commit", completed.stdout)
        self.assertIn("current commit", completed.stdout)

    def test_the_command_exits_three_on_an_edited_run(self):
        row = self._edit_first_row("lower_bound")
        completed = run_cli("verify", "--run", str(self.run))

        self.assertEqual(completed.returncode, 3, completed.stderr)
        self.assertIn("cells total=1 verified=0 mismatched=1", completed.stdout)
        self.assertIn(f"cell={row['cell_fingerprint']}", completed.stdout)
        self.assertIn(f"method={row['method']}", completed.stdout)
        self.assertIn("field=lower_bound", completed.stdout)

    def test_a_missing_run_is_an_error(self):
        completed = run_cli(
            "verify",
            "--run",
            str(Path(self._temporary.name) / "absent"),
        )

        self.assertEqual(completed.returncode, 2)
        self.assertTrue(completed.stderr.startswith("ERROR "))


if __name__ == "__main__":
    unittest.main()

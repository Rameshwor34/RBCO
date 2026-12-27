"""Replay: a stored row reproduces, or the difference is named.

The fixtures run a real two-cell grid once, then either replay it as stored
or edit one stored value and check that the replay points at the edited row
and field. The edit goes through the CSV, not through an in-memory object,
because that is the only path a reader's tampering can take.
"""

from __future__ import annotations

import csv
from fractions import Fraction
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

from rbco.experiments import (
    RESULTS_NAME,
    GridConfig,
    execute,
    replay_cell,
    read_results,
)
from rbco.baselines import REGISTERED_METHOD_ORDER


class TestReplay(unittest.TestCase):

    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.run = Path(self._temporary.name) / "run"
        execute(
            GridConfig(
                families=("chain",),
                seeds=(0,),
                family_parameters={"chain": {"length": 3}},
                absolute_tolerance=Fraction(1, 32),
            ),
            self.run,
        )
        self.fingerprint = read_results(self.run / RESULTS_NAME)[0][
            "cell_fingerprint"
        ]

    def tearDown(self):
        self._temporary.cleanup()

    def _rewrite(self, transform):
        path = self.run / RESULTS_NAME
        stored = read_results(path)
        fieldnames = list(stored[0])
        rows = [dict(row) for row in stored]
        rows = transform(rows)

        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

    def test_an_untouched_cell_reproduces(self):
        report = replay_cell(self.run)

        self.assertTrue(report.matches, report.mismatches)
        self.assertEqual(report.family, "chain")
        self.assertEqual(report.seed, 0)
        self.assertEqual(report.methods, REGISTERED_METHOD_ORDER)

    def test_a_named_cell_is_replayed(self):
        report = replay_cell(self.run, self.fingerprint)

        self.assertEqual(report.fingerprint, self.fingerprint)
        self.assertTrue(report.matches)

    def test_an_unknown_fingerprint_is_an_error(self):
        with self.assertRaises(ValueError):
            replay_cell(self.run, "0" * 64)

    def test_a_missing_manifest_is_an_error(self):
        with self.assertRaises(FileNotFoundError):
            replay_cell(Path(self._temporary.name) / "absent")

    def test_an_edited_lower_bound_is_named_by_method_and_field(self):
        def edit(rows):
            for row in rows:
                if row["method"] == "greedy" and row["cell_fingerprint"] == (
                    self.fingerprint
                ):
                    row["lower_bound"] = "1/3"
            return rows

        self._rewrite(edit)
        report = replay_cell(self.run)

        self.assertFalse(report.matches)
        self.assertEqual(len(report.mismatches), 1)
        mismatch = report.mismatches[0]
        self.assertEqual(mismatch.method, "greedy")
        self.assertEqual(mismatch.field, "lower_bound")
        self.assertEqual(mismatch.stored, "1/3")

    def test_an_edited_grant_count_is_detected(self):
        def edit(rows):
            for row in rows:
                row["grants_per_transition"] = "[9, 9]"
            return rows

        self._rewrite(edit)
        report = replay_cell(self.run)

        fields = {mismatch.field for mismatch in report.mismatches}
        self.assertEqual(fields, {"grants_per_transition"})
        self.assertEqual(len(report.mismatches), 7)

    def test_a_missing_method_row_is_reported(self):
        def edit(rows):
            return [row for row in rows if row["method"] != "static"]

        self._rewrite(edit)
        report = replay_cell(self.run)

        self.assertEqual(len(report.mismatches), 1)
        self.assertEqual(report.mismatches[0].field, "method")
        self.assertEqual(report.mismatches[0].stored, "absent")

    def test_an_extra_method_row_is_reported(self):
        def edit(rows):
            extra = dict(rows[0])
            extra["method"] = "not-registered"
            return rows + [extra]

        self._rewrite(edit)
        report = replay_cell(self.run)

        self.assertEqual(len(report.mismatches), 1)
        self.assertEqual(report.mismatches[0].method, "not-registered")
        self.assertEqual(report.mismatches[0].field, "method")
        self.assertEqual(report.mismatches[0].stored, "unexpected")

    def test_a_manifest_method_count_mismatch_is_an_error(self):
        manifest_path = self.run / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["methods"] = list(REGISTERED_METHOD_ORDER[:-1])
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

        with self.assertRaisesRegex(ValueError, "method list differs"):
            replay_cell(self.run)

    def test_the_command_exits_three_on_a_mismatch(self):
        def edit(rows):
            rows[0]["status"] = "bogus"
            return rows

        self._rewrite(edit)
        completed = subprocess.run(
            [
                sys.executable,
                "-m",
                "rbco",
                "replay",
                "--run",
                str(self.run),
            ],
            capture_output=True,
            text=True,
            timeout=300,
        )

        self.assertEqual(completed.returncode, 3, completed.stderr)
        self.assertIn("MISMATCH", completed.stdout)

    def test_the_command_exits_zero_on_a_match(self):
        completed = subprocess.run(
            [
                sys.executable,
                "-m",
                "rbco",
                "replay",
                "--run",
                str(self.run),
            ],
            capture_output=True,
            text=True,
            timeout=300,
        )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("matches", completed.stdout)

    def test_the_command_reports_a_bad_directory_as_an_error(self):
        completed = subprocess.run(
            [
                sys.executable,
                "-m",
                "rbco",
                "replay",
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

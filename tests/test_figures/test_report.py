"""Markdown run report: every method, the run record, and safe cells.

The fixture runs a real grid and then edits a copy in two ways: a method
name that contains a pipe, and a results file without a manifest. The first
checks the escaping, the second checks that a report without a run record
is refused instead of guessed.
"""

from __future__ import annotations

import csv
from fractions import Fraction
from pathlib import Path
import tempfile
import unittest

from rbco.baselines.registered import REGISTERED_METHOD_ORDER
from rbco.experiments import (
    MANIFEST_NAME,
    RESULTS_NAME,
    GridConfig,
    execute,
    read_results,
)
from rbco.figures.report import run_report_markdown, write_run_report


class TestRunReport(unittest.TestCase):

    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.run = Path(self._temporary.name) / "run-a"
        execute(
            GridConfig(
                families=("chain",),
                seeds=(0, 1),
                family_parameters={"chain": {"length": 2}},
                absolute_tolerance=Fraction(1, 64),
            ),
            self.run,
        )
        self.path = self.run / RESULTS_NAME

    def tearDown(self):
        self._temporary.cleanup()

    def _rewrite(self, transform):
        stored = read_results(self.path)
        fieldnames = list(stored[0])
        rows = transform([dict(row) for row in stored])

        with self.path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

    @staticmethod
    def _method_rows(text):
        lines = text.splitlines()
        start = lines.index("| Method | Cells | Mean upper bound | Lower | Upper | Statuses |")
        rows = []
        for line in lines[start + 2:]:
            if not line.startswith("|"):
                break
            rows.append(line)
        return rows

    def test_the_header_names_the_run_and_the_counts(self):
        text = run_report_markdown(self.path)

        self.assertTrue(text.startswith("# Run report: run-a"))
        self.assertIn("- Cells: 2 (declared 2)", text)
        self.assertIn(f"- Rows: {2 * len(REGISTERED_METHOD_ORDER)}", text)
        self.assertIn("nominal 95% percentile bootstrap", text)
        self.assertIn("2000 resamples; base seed 0", text)
        self.assertIn("not a finite-sample coverage guarantee", text)
        self.assertIn("Paired nonparametric comparisons", text)
        self.assertIn("Holm adjusted", text)
        self.assertIn("asymptotic p-value estimates", text)

    def test_the_commit_comes_from_the_manifest(self):
        import json

        manifest = json.loads(
            (self.run / MANIFEST_NAME).read_text(encoding="utf-8")
        )
        text = run_report_markdown(self.path)

        self.assertIn(f"- Commit: {manifest['commit']}", text)

    def test_every_method_has_one_table_row(self):
        text = run_report_markdown(self.path)
        table = self._method_rows(text)
        names = [line.split("|")[1].strip() for line in table]

        self.assertEqual(len(names), len(REGISTERED_METHOD_ORDER))
        self.assertIn("robust-certified", names)
        self.assertEqual(len(set(names)), len(REGISTERED_METHOD_ORDER))

    def test_the_status_column_counts_certificates(self):
        text = run_report_markdown(self.path)

        self.assertIn("epsilon_optimal 2", text)

    def test_a_pipe_in_a_method_name_is_escaped(self):
        def edit(rows):
            for row in rows:
                if row["method"] == "static":
                    row["method"] = "sta|tic"
            return rows

        self._rewrite(edit)
        text = run_report_markdown(self.path)
        rows = [
            line
            for line in self._method_rows(text)
            if line.startswith("| sta\\|")
        ]

        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0].startswith("| sta\\|tic |"))
        self.assertNotIn("| sta|tic |", rows[0])

    def test_a_run_without_the_paired_methods_says_so(self):
        def edit(rows):
            return [row for row in rows if row["method"] != "static"]

        self._rewrite(edit)
        text = run_report_markdown(self.path)

        self.assertIn("No paired comparison", text)
        self.assertIn("static", text)

    def test_a_missing_results_file_is_an_error(self):
        with self.assertRaises(FileNotFoundError):
            run_report_markdown(self.run / "absent.csv")

    def test_a_missing_manifest_is_an_error(self):
        (self.run / MANIFEST_NAME).unlink()

        with self.assertRaises(FileNotFoundError):
            run_report_markdown(self.path)

    def test_the_report_is_written_to_disk(self):
        with tempfile.TemporaryDirectory() as directory:
            path = write_run_report(
                self.path,
                Path(directory) / "nested" / "report.md",
            )
            text = path.read_text(encoding="utf-8")

        self.assertIn("# Run report: run-a", text)


if __name__ == "__main__":
    unittest.main()

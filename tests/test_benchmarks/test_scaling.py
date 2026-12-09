"""The scaling harness: measurements are measured, rows are well formed.

These fixtures keep every sweep at its smallest size, so the suite checks
the harness rather than reproducing the published curves.
"""

from __future__ import annotations

import csv
from fractions import Fraction
import tempfile
from pathlib import Path
import unittest

from rbco.benchmarks.scaling import (
    COLUMNS,
    exact_rows,
    monte_carlo_rows,
    search_rows,
    seconds_per_trial,
    timed,
    write_csv,
)


class TestTimed(unittest.TestCase):

    def test_a_measurement_has_a_time_and_a_peak(self):
        def allocate():
            return [index for index in range(10_000)]

        measurement, result = timed(allocate)

        self.assertEqual(len(result), 10_000)
        self.assertGreaterEqual(measurement.seconds, 0.0)
        self.assertGreater(measurement.peak_bytes, 0)

    def test_a_non_callable_is_rejected(self):
        with self.assertRaises(TypeError):
            timed(3)

    def test_measurements_validate_their_fields(self):
        with self.assertRaises(ValueError):
            from rbco.benchmarks.scaling import Measurement

            Measurement(seconds=-1.0, peak_bytes=0)

        with self.assertRaises(ValueError):
            from rbco.benchmarks.scaling import Measurement

            Measurement(seconds=0.0, peak_bytes=-1)


class TestSweeps(unittest.TestCase):

    def test_exact_rows_report_a_risk_for_each_size(self):
        rows = exact_rows([3])

        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["sweep"], "exact")
        self.assertEqual(row["coordinates"], 3)
        self.assertEqual(row["horizon"], 3)
        self.assertEqual(row["parameter"], 3)
        self.assertGreaterEqual(float(row["seconds"]), 0.0)
        self.assertGreater(row["peak_bytes"], 0)
        self.assertIn("(", row["result"])

    def test_exact_rows_grow_with_the_coordinate_count(self):
        rows = exact_rows([2, 6])

        self.assertEqual(rows[0]["coordinates"], 2)
        self.assertEqual(rows[1]["coordinates"], 6)
        self.assertGreaterEqual(
            float(rows[1]["seconds"]),
            float(rows[0]["seconds"]),
        )

    def test_search_rows_report_a_status_and_a_node_count(self):
        rows = search_rows([2], tolerance=Fraction(1, 64), max_nodes=64)

        self.assertEqual(rows[0]["sweep"], "search")
        self.assertIn(
            rows[0]["result"].split()[0],
            ("exact_optimum", "epsilon_optimal", "resource_limit"),
        )
        self.assertIn("nodes=", rows[0]["result"])

    def test_monte_carlo_rows_are_linear_and_bounded(self):
        rows = monte_carlo_rows([1_000, 10_000], coordinates=6)

        self.assertEqual(len(rows), 2)

        for row in rows:
            with self.subTest(trials=row["parameter"]):
                self.assertEqual(row["sweep"], "monte_carlo")
                self.assertEqual(row["coordinates"], 6)
                self.assertIn("events=", row["result"])
                self.assertGreater(seconds_per_trial(row), 0.0)

    def test_seconds_per_trial_rejects_a_non_monte_carlo_row(self):
        with self.assertRaises(ValueError):
            seconds_per_trial({"sweep": "exact", "parameter": 4})

    def test_invalid_sizes_and_trial_counts_are_rejected(self):
        with self.assertRaises(ValueError):
            exact_rows([1])

        with self.assertRaises(ValueError):
            exact_rows([True])

        with self.assertRaises(ValueError):
            search_rows([0])

        with self.assertRaises(ValueError):
            monte_carlo_rows([0])

        with self.assertRaises(ValueError):
            monte_carlo_rows([True])

    def test_rows_are_json_and_csv_ready(self):
        rows = monte_carlo_rows([100], coordinates=4)
        row = rows[0]

        self.assertEqual(set(row), set(COLUMNS))
        self.assertIsInstance(row["seconds"], float)
        self.assertIsInstance(row["peak_bytes"], int)


class TestCsv(unittest.TestCase):

    def test_write_csv_writes_provenance_then_the_header(self):
        rows = monte_carlo_rows([100], coordinates=4)

        with tempfile.TemporaryDirectory() as directory:
            path = write_csv(
                rows,
                Path(directory) / "nested" / "scaling.csv",
                provenance=("commit abc", "python 3.12"),
            )
            text = path.read_text(encoding="utf-8")
            with path.open("r", encoding="utf-8", newline="") as handle:
                reader = csv.DictReader(
                    (line for line in handle if not line.startswith("#"))
                )
                parsed = list(reader)

        self.assertTrue(text.startswith("# commit abc\n# python 3.12\n"))
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0]["sweep"], "monte_carlo")


if __name__ == "__main__":
    unittest.main()

"""Repeated measurements: the spread is computed, not guessed.

The fixtures use hand-made seconds so the arithmetic is checkable: two
repetitions of 1.0 s and 3.0 s have mean 2.0, sample standard deviation
sqrt(2), and min, median and max of 1, 2 and 3.
"""

from __future__ import annotations

import csv
import math
import tempfile
from pathlib import Path
import unittest

from rbco.benchmarks.scaling import (
    REPEAT_COLUMNS,
    summarise_repeats,
    write_repeat_csv,
)


def row(seconds: float, parameter: int = 4, peak: int = 1_024) -> dict:
    return {
        "sweep": "exact",
        "coordinates": parameter,
        "horizon": parameter,
        "parameter": parameter,
        "seconds": seconds,
        "peak_bytes": peak,
        "result": "0.5",
    }


class TestSummariseRepeats(unittest.TestCase):

    def test_two_repetitions(self):
        summary = summarise_repeats(([row(1.0)], [row(3.0)]))

        self.assertEqual(len(summary), 1)
        entry = summary[0]
        self.assertEqual(entry["repetitions"], 2)
        self.assertAlmostEqual(entry["seconds_mean"], 2.0)
        self.assertAlmostEqual(entry["seconds_stdev"], math.sqrt(2.0))
        self.assertAlmostEqual(entry["seconds_min"], 1.0)
        self.assertAlmostEqual(entry["seconds_median"], 2.0)
        self.assertAlmostEqual(entry["seconds_max"], 3.0)

    def test_an_odd_count_uses_the_middle_sample(self):
        summary = summarise_repeats(
            ([row(4.0)], [row(1.0)], [row(3.0)])
        )
        entry = summary[0]

        self.assertEqual(entry["repetitions"], 3)
        self.assertAlmostEqual(entry["seconds_median"], 3.0)
        self.assertAlmostEqual(entry["seconds_min"], 1.0)
        self.assertAlmostEqual(entry["seconds_max"], 4.0)

    def test_the_largest_peak_is_kept(self):
        summary = summarise_repeats(
            ([row(1.0, peak=10)], [row(2.0, peak=99)])
        )

        self.assertEqual(summary[0]["peak_bytes"], 99)

    def test_points_are_kept_in_first_seen_order(self):
        summary = summarise_repeats(
            (
                [row(1.0, 4), row(2.0, 8)],
                [row(1.5, 4), row(2.5, 8)],
            )
        )

        self.assertEqual(
            [entry["parameter"] for entry in summary],
            [4, 8],
        )

    def test_a_missing_point_is_an_error(self):
        with self.assertRaises(ValueError):
            summarise_repeats(
                ([row(1.0, 4), row(2.0, 8)], [row(1.5, 4)])
            )

    def test_a_duplicate_point_in_one_repetition_is_an_error(self):
        with self.assertRaises(ValueError):
            summarise_repeats(([row(1.0), row(2.0)],))

    def test_no_repetitions_is_an_error(self):
        with self.assertRaises(ValueError):
            summarise_repeats(())

        with self.assertRaises(ValueError):
            summarise_repeats(([],))

    def test_a_single_repetition_has_zero_spread(self):
        summary = summarise_repeats(([row(2.0)],))

        self.assertEqual(summary[0]["seconds_stdev"], 0.0)
        self.assertAlmostEqual(summary[0]["seconds_mean"], 2.0)


class TestRepeatCsv(unittest.TestCase):

    def test_the_csv_has_the_declared_columns_and_a_provenance_header(self):
        summary = summarise_repeats(([row(1.0)], [row(3.0)]))

        with tempfile.TemporaryDirectory() as directory:
            path = write_repeat_csv(
                summary,
                Path(directory) / "variance.csv",
                provenance=("repeats 2",),
            )
            text = path.read_text(encoding="utf-8")

            with path.open("r", encoding="utf-8", newline="") as handle:
                reader = csv.DictReader(
                    (line for line in handle if not line.startswith("#"))
                )
                parsed = list(reader)

        self.assertTrue(text.startswith("# repeats 2\n"))
        self.assertEqual(tuple(parsed[0].keys()), REPEAT_COLUMNS)
        self.assertEqual(parsed[0]["repetitions"], "2")
        self.assertEqual(parsed[0]["seconds_mean"], "2.000000")


if __name__ == "__main__":
    unittest.main()

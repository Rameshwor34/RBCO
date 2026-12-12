"""Statistics over stored rows, with hand-computed expectations.

Each fixture states the arithmetic. The two-sample case is small enough
that the mean, the sample standard deviation and the interval half-width
can be written down by hand, so the implementation is checked against
arithmetic rather than against itself.
"""

from __future__ import annotations

from fractions import Fraction
import math
import tempfile
from pathlib import Path
import unittest

from rbco.experiments import (
    GridConfig,
    effect_size_label,
    holm_adjust,
    execute,
    mean_and_interval,
    normal_quantile,
    paired_comparison,
    paired_nonparametric_tests,
    parse_fraction,
    summarize_methods,
    summarize_run,
)


def row(cell: str, method: str, upper: str, nominal: str = "0/1") -> dict:
    return {
        "cell_fingerprint": cell,
        "family": "chain",
        "seed": "0",
        "parameters": "{}",
        "method": method,
        "nominal_risk": nominal,
        "lower_bound": upper,
        "upper_bound": upper,
        "status": "exact_optimum",
        "grants_per_transition": "[0]",
        "commit": "0" * 40,
        "recorded_at": "2026-12-09T00:00:00+00:00",
    }


class TestNormalQuantile(unittest.TestCase):

    def test_known_values(self):
        self.assertAlmostEqual(normal_quantile(0.975), 1.959964, places=5)
        self.assertAlmostEqual(normal_quantile(0.5), 0.0, places=12)
        self.assertAlmostEqual(normal_quantile(0.025), -1.959964, places=5)

    def test_symmetry(self):
        for probability in (0.01, 0.1, 0.3):
            with self.subTest(probability=probability):
                self.assertAlmostEqual(
                    normal_quantile(probability),
                    -normal_quantile(1.0 - probability),
                    places=8,
                )

    def test_out_of_range_is_rejected(self):
        for probability in (0.0, 1.0, -0.1, 1.5):
            with self.subTest(probability=probability):
                with self.assertRaises(ValueError):
                    normal_quantile(probability)


class TestParseFraction(unittest.TestCase):

    def test_a_pair_is_exact(self):
        self.assertEqual(parse_fraction("3/4"), Fraction(3, 4))
        self.assertEqual(parse_fraction("-1/2"), Fraction(-1, 2))

    def test_bad_pairs_are_rejected(self):
        for text in ("0.5", "1/0", "1/-2", "1/2/3", "a/b", ""):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    parse_fraction(text)

    def test_a_non_string_is_rejected(self):
        with self.assertRaises(TypeError):
            parse_fraction(0.5)


class TestMeanAndInterval(unittest.TestCase):

    def test_two_values(self):
        summary = mean_and_interval([2.0, 4.0], 0.95)

        self.assertEqual(summary.count, 2)
        self.assertAlmostEqual(summary.mean, 3.0)
        self.assertAlmostEqual(summary.stdev, math.sqrt(2.0))
        # z * sd / sqrt(n) = z * sqrt(2) / sqrt(2) = z.
        self.assertAlmostEqual(summary.upper - summary.mean, summary.z)
        self.assertAlmostEqual(summary.lower, 3.0 - summary.z)
        self.assertGreater(summary.z, 1.95)

    def test_one_value_has_a_zero_width_interval(self):
        summary = mean_and_interval([0.5])

        self.assertEqual(summary.count, 1)
        self.assertEqual(summary.stdev, 0.0)
        self.assertEqual(summary.lower, summary.mean)
        self.assertEqual(summary.upper, summary.mean)

    def test_a_narrower_confidence_gives_a_narrower_interval(self):
        wide = mean_and_interval([1.0, 2.0, 4.0], 0.99)
        narrow = mean_and_interval([1.0, 2.0, 4.0], 0.80)

        self.assertAlmostEqual(wide.mean, narrow.mean)
        self.assertGreater(
            wide.upper - wide.lower,
            narrow.upper - narrow.lower,
        )

    def test_empty_input_and_bad_confidence_are_rejected(self):
        with self.assertRaises(ValueError):
            mean_and_interval([])

        for confidence in (0.0, 1.0, 1.5):
            with self.subTest(confidence=confidence):
                with self.assertRaises(ValueError):
                    mean_and_interval([1.0], confidence)


class TestPairedComparison(unittest.TestCase):

    def test_hand_computed_differences(self):
        rows = [
            row("cell-1", "static", "1/1"),
            row("cell-1", "robust-certified", "1/2"),
            row("cell-2", "static", "1/2"),
            row("cell-2", "robust-certified", "1/4"),
        ]

        comparison = paired_comparison(rows, "robust-certified", "static")

        # Differences (control - treatment): 1/2 and 1/4, mean 3/8, and the
        # sample standard deviation of {0.5, 0.25} is 0.25/sqrt(2).
        self.assertEqual(comparison.cells, 2)
        self.assertAlmostEqual(comparison.mean_difference, 0.375)
        sd = 0.25 / math.sqrt(2.0)
        self.assertAlmostEqual(comparison.effect_size, 0.375 / sd)
        self.assertEqual(comparison.treatment_better, 2)
        self.assertEqual(comparison.treatment_worse, 0)
        self.assertEqual(comparison.tied, 0)
        self.assertTrue(comparison.lower <= comparison.mean_difference <= comparison.upper)

    def test_a_worse_treatment_has_a_negative_difference(self):
        rows = [
            row("cell-1", "static", "1/4"),
            row("cell-1", "robust-certified", "1/1"),
        ]

        comparison = paired_comparison(rows, "robust-certified", "static")

        self.assertLess(comparison.mean_difference, 0)
        self.assertEqual(comparison.treatment_worse, 1)
        self.assertEqual(comparison.effect_size, 0.0)

    def test_identical_methods_tie(self):
        rows = [
            row("cell-1", "static", "1/4"),
            row("cell-1", "robust-certified", "1/4"),
        ]

        comparison = paired_comparison(rows, "robust-certified", "static")

        self.assertEqual(comparison.tied, 1)
        self.assertEqual(comparison.mean_difference, 0.0)

    def test_cells_without_both_methods_are_skipped(self):
        rows = [
            row("cell-1", "static", "1/2"),
            row("cell-1", "robust-certified", "1/4"),
            row("cell-2", "static", "1/2"),
        ]

        comparison = paired_comparison(rows, "robust-certified", "static")

        self.assertEqual(comparison.cells, 1)

    def test_no_shared_cell_is_an_error(self):
        with self.assertRaises(ValueError):
            paired_comparison(
                [row("cell-1", "static", "1/2")],
                "robust-certified",
                "static",
            )

    def test_the_metric_must_be_known(self):
        rows = [
            row("cell-1", "static", "1/2"),
            row("cell-1", "robust-certified", "1/4"),
        ]

        with self.assertRaises(ValueError):
            paired_comparison(rows, "robust-certified", "static", "median")

    def test_bootstrap_resamples_paired_differences_and_records_provenance(self):
        rows = [
            row("cell-1", "static", "1/1"),
            row("cell-1", "robust-certified", "1/2"),
            row("cell-2", "static", "1/2"),
            row("cell-2", "robust-certified", "1/4"),
        ]

        comparison = paired_comparison(
            rows,
            "robust-certified",
            "static",
            interval_method="percentile_bootstrap",
            resamples=100,
            seed=19,
        )

        self.assertEqual(comparison.interval_method, "percentile_bootstrap")
        self.assertEqual(comparison.interval_resamples, 100)
        self.assertEqual(comparison.interval_seed, 19)
        self.assertEqual(comparison.interval_status, "computed")
        self.assertLessEqual(comparison.lower, comparison.mean_difference)
        self.assertGreaterEqual(comparison.upper, comparison.mean_difference)


class TestHolmAdjustment(unittest.TestCase):

    def test_known_values_are_adjusted_and_returned_in_input_order(self):
        adjusted = holm_adjust([0.01, 0.04, 0.03])

        self.assertEqual(adjusted, (0.03, 0.06, 0.06))

    def test_empty_family_and_invalid_values(self):
        self.assertEqual(holm_adjust([]), ())
        for values in ((-0.1,), (1.1,), (math.nan,)):
            with self.subTest(values=values):
                with self.assertRaises(ValueError):
                    holm_adjust(values)


class TestPairedNonparametricTests(unittest.TestCase):

    def test_all_pairs_are_paired_adjusted_and_have_rank_effects(self):
        rows = []
        for cell in range(4):
            rows.extend(
                [
                    row(f"cell-{cell}", "static", "1/4"),
                    row(f"cell-{cell}", "robust-certified", "1/2"),
                    row(f"cell-{cell}", "greedy", "3/4"),
                ]
            )

        tests = paired_nonparametric_tests(rows, "upper_bound")

        self.assertEqual(len(tests), 3)
        static_vs_robust = next(
            item for item in tests
            if item.method_a == "static" and item.method_b == "robust-certified"
        )
        self.assertEqual(static_vs_robust.paired_cells, 4)
        self.assertEqual(static_vs_robust.nonzero_pairs, 4)
        self.assertEqual(static_vs_robust.p_value_method, "asymptotic_normal_tie_corrected")
        self.assertAlmostEqual(static_vs_robust.rank_biserial, 1.0)
        self.assertGreaterEqual(
            static_vs_robust.holm_adjusted_p_value,
            static_vs_robust.p_value,
        )

    def test_zero_pairs_are_discarded_and_ties_get_average_ranks(self):
        rows = [
            row("cell-1", "static", "1/2"),
            row("cell-1", "robust-certified", "3/4"),
            row("cell-2", "static", "1/2"),
            row("cell-2", "robust-certified", "3/4"),
            row("cell-3", "static", "1/2"),
            row("cell-3", "robust-certified", "1/4"),
            row("cell-4", "static", "1/2"),
            row("cell-4", "robust-certified", "1/2"),
        ]

        result = paired_nonparametric_tests(rows)[0]

        self.assertEqual(result.paired_cells, 4)
        self.assertEqual(result.nonzero_pairs, 3)
        self.assertAlmostEqual(result.rank_biserial, 1.0 / 3.0)

    def test_all_zero_differences_are_reported_as_degenerate(self):
        rows = [
            row("cell-1", "static", "1/2"),
            row("cell-1", "robust-certified", "1/2"),
            row("cell-2", "static", "1/4"),
            row("cell-2", "robust-certified", "1/4"),
        ]

        result = paired_nonparametric_tests(rows)[0]

        self.assertEqual(result.status, "all_zero_differences")
        self.assertEqual(result.p_value, 1.0)
        self.assertEqual(result.holm_adjusted_p_value, 1.0)
        self.assertEqual(result.rank_biserial, 0.0)


class TestSummarizeMethods(unittest.TestCase):

    def test_one_summary_per_method_in_stored_order(self):
        rows = [
            row("cell-1", "static", "1/2"),
            row("cell-1", "robust-certified", "1/4"),
            row("cell-2", "static", "1/4"),
            row("cell-2", "robust-certified", "1/4"),
        ]

        summaries = summarize_methods(rows)

        self.assertEqual(
            [summary["method"] for summary in summaries],
            ["static", "robust-certified"],
        )
        self.assertEqual(summaries[0]["cells"], 2)
        self.assertAlmostEqual(summaries[0]["mean"], 0.375)
        self.assertAlmostEqual(summaries[1]["mean"], 0.25)

    def test_the_metric_selects_the_stored_column(self):
        rows = [
            dict(row("cell-1", "static", "1/2", nominal="1/4")),
        ]

        summary = summarize_methods(rows, "nominal_risk")[0]

        self.assertEqual(summary["metric"], "nominal_risk")
        self.assertAlmostEqual(summary["mean"], 0.25)

    def test_bootstrap_interval_reports_seed_resamples_and_is_reproducible(self):
        rows = [
            row("cell-1", "static", "1/2"),
            row("cell-1", "robust-certified", "1/4"),
            row("cell-2", "static", "1/3"),
            row("cell-2", "robust-certified", "1/5"),
        ]

        first = summarize_methods(
            rows,
            interval_method="percentile_bootstrap",
            resamples=100,
            seed=17,
        )
        second = summarize_methods(
            rows,
            interval_method="percentile_bootstrap",
            resamples=100,
            seed=17,
        )

        self.assertEqual(first, second)
        self.assertEqual(first[0]["interval_method"], "percentile_bootstrap")
        self.assertEqual(first[0]["interval_resamples"], 100)
        self.assertEqual(first[0]["interval_seed"], 17)
        self.assertEqual(first[0]["interval_status"], "computed")
        self.assertIsNotNone(first[0]["lower"])
        self.assertIsNotNone(first[0]["upper"])

    def test_bootstrap_interval_is_unavailable_for_one_cell(self):
        summary = summarize_methods(
            [row("cell-1", "static", "1/2")],
            interval_method="percentile_bootstrap",
            resamples=100,
        )[0]

        self.assertEqual(summary["interval_status"], "insufficient_sample")
        self.assertIsNone(summary["lower"])
        self.assertIsNone(summary["upper"])


class TestEffectSizeLabel(unittest.TestCase):

    def test_thresholds(self):
        self.assertEqual(effect_size_label(0.1), "negligible")
        self.assertEqual(effect_size_label(0.3), "small")
        self.assertEqual(effect_size_label(-0.6), "medium")
        self.assertEqual(effect_size_label(1.2), "large")


class TestSummarizeRun(unittest.TestCase):

    def test_a_stored_run_summarizes_end_to_end(self):
        with tempfile.TemporaryDirectory() as directory:
            summary = execute(
                GridConfig(
                    families=("chain",),
                    seeds=(0,),
                    family_parameters={"chain": {"length": 2}},
                    absolute_tolerance=Fraction(1, 64),
                ),
                Path(directory) / "run",
            )

            report = summarize_run(str(summary.results_path))

        self.assertEqual(report["metric"], "upper_bound")
        self.assertEqual(len(report["methods"]), 7)
        self.assertEqual(
            [entry["method"] for entry in report["methods"]],
            [
                "static",
                "centrality-hardening",
                "greedy",
                "sample-average-cvar",
                "static-robust",
                "risk-agnostic",
                "robust-certified",
            ],
        )
        self.assertEqual(report["paired"].cells, 1)
        self.assertEqual(report["paired"].control, "static")
        self.assertEqual(
            report["paired"].treatment,
            "robust-certified",
        )


if __name__ == "__main__":
    unittest.main()

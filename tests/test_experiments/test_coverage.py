"""Tests for Student-t, studentized bootstrap, and coverage study."""

from __future__ import annotations

import math
import unittest

from rbco.experiments import (
    bootstrap_interval,
    paired_comparison,
    student_t_interval,
    student_t_quantile,
    studentized_bootstrap_interval,
    summarize_methods,
)
from rbco.experiments.coverage import (
    CoverageDistribution,
    hoeffding_bounded_interval,
    run_coverage_study,
)


class TestStudentTAndBootstrapT(unittest.TestCase):
    def test_student_t_quantile_matches_standard_reference_values(self):
        self.assertAlmostEqual(student_t_quantile(0.975, 1), 12.7062047364, places=7)
        self.assertAlmostEqual(student_t_quantile(0.975, 2), 4.3026527299, places=7)
        self.assertAlmostEqual(student_t_quantile(0.975, 5), 2.5705818366, places=7)
        self.assertAlmostEqual(student_t_quantile(0.975, 29), 2.0452296421, places=7)
        self.assertAlmostEqual(student_t_quantile(0.975, 49), 2.0095752371, places=7)
        self.assertAlmostEqual(student_t_quantile(0.5, 10), 0.0, places=12)
        self.assertAlmostEqual(
            student_t_quantile(0.025, 29),
            -student_t_quantile(0.975, 29),
            places=10,
        )

    def test_student_t_interval_two_values_exact_arithmetic(self):
        interval = student_t_interval([2.0, 4.0], confidence=0.95)
        self.assertEqual(interval.count, 2)
        self.assertEqual(interval.df, 1)
        self.assertAlmostEqual(interval.mean, 3.0)
        self.assertAlmostEqual(interval.stdev, math.sqrt(2.0))
        # t_{1, 0.975} * sd / sqrt(2) == t_{1, 0.975}
        self.assertAlmostEqual(interval.upper - interval.mean, interval.t_critical, places=7)
        self.assertAlmostEqual(interval.lower, 3.0 - interval.t_critical, places=7)

    def test_studentized_bootstrap_handles_constant_and_skewed_samples(self):
        constant = studentized_bootstrap_interval([0.25] * 12, seed=0, resamples=100)
        self.assertEqual(constant.lower, 0.25)
        self.assertEqual(constant.upper, 0.25)

        sample = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.05, 0.12, 0.22, 0.45]
        boot_t = studentized_bootstrap_interval(sample, seed=3, resamples=400)
        pct = bootstrap_interval(sample, seed=3, resamples=400)
        self.assertLess(boot_t.lower, boot_t.mean)
        self.assertGreater(boot_t.upper, boot_t.mean)
        # Skewed right tail causes bootstrap-t upper bound to extend further right
        self.assertGreater(boot_t.upper, pct.upper)

    def test_summarize_and_paired_comparison_accept_new_interval_methods(self):
        rows = [
            {"cell_fingerprint": f"c{i}", "method": "static", "upper_bound": f"{i + 2}/10"}
            for i in range(5)
        ] + [
            {"cell_fingerprint": f"c{i}", "method": "robust-certified", "upper_bound": f"{i + 1}/10"}
            for i in range(5)
        ]
        for method in ("student_t", "studentized_bootstrap"):
            summaries = summarize_methods(rows, interval_method=method, resamples=100, seed=1)
            self.assertEqual(len(summaries), 2)
            self.assertEqual(summaries[0]["interval_method"], method)
            comp = paired_comparison(rows, "robust-certified", "static", interval_method=method, resamples=100, seed=1)
            self.assertEqual(comp.interval_method, method)
            self.assertAlmostEqual(comp.mean_difference, 0.1)


class TestCoverageStudy(unittest.TestCase):
    def test_coverage_study_is_deterministic_and_reveals_hoeffding_vs_nominal_gap(self):
        skewed = CoverageDistribution(
            name="skewed_beta_0.5_5",
            description="Skewed test",
            true_mean=0.5 / 5.5,
            value_span=1.0,
            sampler=lambda rng, n: [rng.betavariate(0.5, 5.0) for _ in range(n)],
        )
        run1 = run_coverage_study(
            sample_sizes=(15,),
            trials=80,
            resamples=120,
            seed=42,
            distributions=(skewed,),
        )
        run2 = run_coverage_study(
            sample_sizes=(15,),
            trials=80,
            resamples=120,
            seed=42,
            distributions=(skewed,),
        )
        self.assertEqual(run1, run2)
        py_run = run_coverage_study(
            sample_sizes=(15,),
            trials=20,
            resamples=40,
            seed=42,
            distributions=(skewed,),
            backend="python",
        )
        self.assertEqual(len(py_run), len(run1))
        by_method = {row.method: row for row in run1}
        self.assertEqual(by_method["hoeffding_bounded"].empirical_coverage, 1.0)
        self.assertGreater(
            by_method["hoeffding_bounded"].mean_width,
            3.0 * by_method["student_t"].mean_width,
        )
        # Left miss vs right miss: right-skewed mean is missed mostly on the upper side
        self.assertGreater(
            by_method["normal_approximation"].right_miss_rate,
            by_method["normal_approximation"].left_miss_rate,
        )

    def test_hoeffding_bounded_interval_width_formula(self):
        lo, hi = hoeffding_bounded_interval([0.2, 0.4, 0.6, 0.8], value_span=1.0, confidence=0.95)
        expected_hw = math.sqrt(math.log(2.0 / 0.05) / 8.0)
        self.assertAlmostEqual((hi - lo) / 2.0, expected_hw, places=10)


if __name__ == "__main__":
    unittest.main()

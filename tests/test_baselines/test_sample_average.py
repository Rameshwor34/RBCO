"""B4 is reproducible and optimized against its declared finite sample."""

from __future__ import annotations

from fractions import Fraction
import unittest

from rbco.baselines import (
    compare_baselines,
    draw_budget_deviations,
    empirical_upper_cvar,
    sample_average_cvar_result,
)
from rbco.risk.exact import evaluate_fixed_tensor_risk_exact
from rbco.risk.robust_certificate import verify_robust_risk_certificate
from tests.test_baselines.test_comparison import GRANT_B, problem


class TestSampleAverageBaseline(unittest.TestCase):
    def test_seeded_cvar_selection_repeats_and_exceeds_static_nominal_risk(self):
        source = problem()
        first = sample_average_cvar_result(
            source,
            sample_count=30,
            seed=11,
            alpha=Fraction(9, 10),
        )
        second = sample_average_cvar_result(
            source,
            sample_count=30,
            seed=11,
            alpha=Fraction(9, 10),
        )

        self.assertEqual(first.schedule, second.schedule)
        self.assertEqual(first.selection_score, second.selection_score)
        self.assertEqual(first.schedule.allocations, (GRANT_B,))
        self.assertEqual(first.name, "sample-average-cvar")
        self.assertEqual(first.selection_objective, "empirical-upper-cvar:9/10")
        self.assertEqual(first.selection_seed, 11)
        self.assertEqual(first.selection_sample_count, 30)
        self.assertEqual(first.selection_alpha, Fraction(9, 10))
        self.assertEqual(first.selection_sampling, "uniform-radial-budget-v1")
        self.assertTrue(first.selection_proven)
        static_nominal = compare_baselines(source).by_name("static").nominal_risk
        self.assertGreater(first.selection_score, static_nominal)
        verify_robust_risk_certificate(first.polynomial, first.certificate)

    def test_sampler_is_seeded_and_respects_the_budget(self):
        source = problem()
        first = draw_budget_deviations(source, sample_count=12, seed=5)
        second = draw_budget_deviations(source, sample_count=12, seed=5)
        self.assertEqual(first, second)
        for point in first:
            self.assertEqual(len(point), len(source.uncertainty.coordinates))
            self.assertTrue(all(Fraction(0) <= value <= Fraction(1) for value in point))
            self.assertLessEqual(
                sum(point, Fraction(0)),
                source.uncertainty.exact_gamma_u,
            )

    def test_empirical_cvar_uses_fractional_tail_mass(self):
        self.assertEqual(
            empirical_upper_cvar(
                (Fraction(0), Fraction(1, 5), Fraction(9, 10), Fraction(1)),
                Fraction(5, 8),
            ),
            Fraction(29, 30),
        )
        self.assertEqual(
            empirical_upper_cvar(
                (Fraction(0), Fraction(1, 5), Fraction(9, 10), Fraction(1)),
                Fraction(0),
            ),
            Fraction(21, 40),
        )

    def test_sample_objective_matches_independent_fixed_tensor_evaluator(self):
        source = problem()
        samples = draw_budget_deviations(source, sample_count=12, seed=7)
        result = sample_average_cvar_result(
            source,
            sample_count=12,
            seed=7,
            alpha=Fraction(3, 4),
        )
        nominal = source.uncertainty.nominal_probabilities
        upper = source.uncertainty.upper_probabilities
        direct = []
        for point in samples:
            deviations = dict(zip(source.uncertainty.coordinates, point))
            probabilities = {
                coordinate: Fraction.from_float(nominal[coordinate])
                + (
                    Fraction.from_float(upper[coordinate])
                    - Fraction.from_float(nominal[coordinate])
                ) * deviations[coordinate]
                for coordinate in source.uncertainty.coordinates
            }
            direct.append(
                evaluate_fixed_tensor_risk_exact(
                    source.graph,
                    result.schedule,
                    source.protected_node_ids,
                    probabilities,
                    source.initial_compromised_node_ids,
                )
            )
        self.assertEqual(
            result.selection_score,
            empirical_upper_cvar(tuple(direct), Fraction(3, 4)),
        )

    def test_invalid_sampling_and_enumeration_parameters_are_rejected(self):
        source = problem()
        with self.assertRaises(ValueError):
            draw_budget_deviations(source, sample_count=0, seed=0)
        with self.assertRaises(TypeError):
            draw_budget_deviations(source, sample_count=2, seed=True)
        with self.assertRaises(ValueError):
            empirical_upper_cvar((), Fraction(0))
        with self.assertRaises(ValueError):
            empirical_upper_cvar((Fraction(1),), Fraction(1))
        with self.assertRaises(ValueError):
            sample_average_cvar_result(source, sample_count=1, max_schedules=1)


if __name__ == "__main__":
    unittest.main()

"""Regression tests for exact deviation-budget arithmetic."""

from __future__ import annotations

from fractions import Fraction
import unittest

from rbco.uncertainty.budget import (
    box_budget_infeasible,
    budget_exceeded,
    deviation_budget_sum,
    exact_fraction,
    require_deviation_budget,
)


class TestExactFraction(unittest.TestCase):
    def test_rationals_are_preserved_without_float_round_trip(self):
        huge = Fraction(10**400, 3)
        self.assertEqual(exact_fraction(huge, "huge"), huge)

        tiny = Fraction(1, 10**400)
        self.assertEqual(exact_fraction(tiny, "tiny"), tiny)
        self.assertNotEqual(float(tiny), tiny)

    def test_fractions_are_not_rounded_to_dyadic_values(self):
        third = Fraction(1, 3)
        converted = exact_fraction(0.1 + 0.2, "sum")
        self.assertEqual(converted, Fraction.from_float(0.1 + 0.2))
        self.assertNotEqual(
            exact_fraction(1 / 3, "float-third"),
            Fraction(1, 3),
        )
        # Fraction input keeps the exact third.
        self.assertEqual(exact_fraction(third, "third"), third)
        self.assertGreater(converted, Fraction(3, 10))

    def test_integers_are_exact(self):
        self.assertEqual(exact_fraction(2, "two"), Fraction(2))
        self.assertEqual(exact_fraction(Fraction(7, 5)), Fraction(7, 5))

    def test_booleans_and_non_reals_are_rejected(self):
        for value in (True, False, "0.5", None, [0.5]):
            with self.subTest(value=value):
                with self.assertRaises(TypeError):
                    exact_fraction(value, "value")

    def test_non_finite_values_are_rejected(self):
        for value in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    exact_fraction(value, "value")


class TestDeviationBudgetSum(unittest.TestCase):
    def test_exact_sum_detects_float_rounding_excess(self):
        total = deviation_budget_sum(
            (Fraction(1, 2), Fraction(1, 2**55))
        )
        self.assertEqual(total, Fraction(1, 2) + Fraction(1, 2**55))
        self.assertGreater(total, Fraction(1, 2))

    def test_binary_float_sum_matches_its_exact_rational_values(self):
        total = deviation_budget_sum((0.5, 2.0**-55))
        self.assertEqual(total, Fraction(1, 2) + Fraction(1, 2**55))

    def test_empty_sum_is_zero(self):
        self.assertEqual(deviation_budget_sum(()), Fraction(0))

    def test_tiny_rationals_do_not_underflow(self):
        total = deviation_budget_sum((Fraction(1, 10**400),))
        self.assertGreater(total, 0)
        self.assertLess(total, Fraction(1, 10**399))

    def test_non_finite_entries_are_rejected(self):
        with self.assertRaises(ValueError):
            deviation_budget_sum((Fraction(1, 2), float("nan")))


class TestBudgetComparison(unittest.TestCase):
    def test_equality_is_feasible(self):
        self.assertFalse(budget_exceeded(Fraction(1, 2), Fraction(1, 2)))
        self.assertFalse(budget_exceeded(Fraction(0), 0.0))

    def test_strict_excess_is_detected(self):
        self.assertTrue(
            budget_exceeded(
                Fraction(1, 2) + Fraction(1, 2**55),
                Fraction(1, 2),
            )
        )
        # The same case built from normalized binary floats.
        self.assertTrue(budget_exceeded(deviation_budget_sum((0.5, 2.0**-55)), 0.5))

    def test_zero_budget_only_allows_zero_deviations(self):
        self.assertTrue(box_budget_infeasible((Fraction(1, 1000),), 0))
        self.assertFalse(
            box_budget_infeasible(
                (Fraction(0), Fraction(0)),
                Fraction(0),
            )
        )


class TestBoxBudgetInfeasible(unittest.TestCase):
    def test_box_at_the_budget_boundary_is_feasible(self):
        self.assertFalse(
            box_budget_infeasible(
                (Fraction(1, 2), Fraction(0)),
                Fraction(1, 2),
            )
        )

    def test_box_exceeding_the_budget_is_infeasible(self):
        self.assertTrue(
            box_budget_infeasible(
                (Fraction(1, 2), Fraction(1, 2**55)),
                Fraction(1, 2),
            )
        )

    def test_empty_box_is_feasible(self):
        self.assertFalse(box_budget_infeasible((), Fraction(0)))


class TestRequireDeviationBudget(unittest.TestCase):
    def test_returns_the_exact_total(self):
        total = require_deviation_budget(
            (Fraction(1, 4), Fraction(1, 4)),
            Fraction(1, 2),
        )
        self.assertEqual(total, Fraction(1, 2))

    def test_raises_on_excess_with_exact_values(self):
        with self.assertRaisesRegex(ValueError, "exceeds gamma_u"):
            require_deviation_budget(
                (Fraction(1, 2), Fraction(1, 2**55)),
                Fraction(1, 2),
            )

    def test_custom_context_is_reported(self):
        with self.assertRaisesRegex(ValueError, "witness"):
            require_deviation_budget(
                (Fraction(1),),
                Fraction(1, 2),
                context="The certificate witness",
            )


if __name__ == "__main__":
    unittest.main()

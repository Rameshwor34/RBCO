"""Cross-module tests for RBCO's single exact conversion rule.

RBCO previously carried four near-identical private converters. They are
now one function in :mod:`rbco.exact`. These tests check the conversion
semantics and, more importantly, that every module really shares the same
implementation, so exactness boundaries cannot drift apart again.
"""

from __future__ import annotations

from fractions import Fraction
import unittest

import rbco.exact
from rbco.exact import exact_fraction, exact_probability
from rbco.risk import bernstein, exact as risk_exact, robust_optimizer
import rbco.risk.robust_objective as robust_objective
from rbco.uncertainty import budget as uncertainty_budget
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)


class TestExactConversionRule(unittest.TestCase):
    def test_rationals_are_preserved_without_round_trip(self):
        self.assertEqual(exact_fraction(Fraction(1, 3)), Fraction(1, 3))
        self.assertEqual(exact_fraction(7), Fraction(7))
        self.assertEqual(
            exact_fraction(Fraction(10**400, 3)),
            Fraction(10**400, 3),
        )

    def test_floats_are_their_exact_binary_value(self):
        self.assertEqual(exact_fraction(0.5), Fraction(1, 2))
        self.assertEqual(
            exact_fraction(0.1),
            Fraction.from_float(0.1),
        )
        self.assertNotEqual(exact_fraction(0.1), Fraction(1, 10))

    def test_non_finite_and_boolean_values_are_rejected(self):
        for value in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    exact_fraction(value)
        for value in (True, False, "0.5", None):
            with self.subTest(value=value):
                with self.assertRaises(TypeError):
                    exact_fraction(value)

    def test_probability_range_is_enforced(self):
        self.assertEqual(exact_probability(1), Fraction(1))

        for value in (Fraction(-1, 2), Fraction(3, 2)):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    exact_probability(value)

    def test_errors_name_the_field(self):
        with self.assertRaisesRegex(TypeError, "deviation"):
            exact_fraction(True, "deviation")
        with self.assertRaisesRegex(ValueError, "budget must be finite"):
            exact_fraction(float("nan"), "budget")


class TestSharedImplementation(unittest.TestCase):
    def test_every_module_uses_the_same_converter(self):
        self.assertIs(
            uncertainty_budget.exact_fraction,
            rbco.exact.exact_fraction,
        )
        self.assertIs(
            robust_objective._as_fraction,
            rbco.exact.exact_fraction,
        )
        self.assertIs(
            bernstein._as_fraction,
            rbco.exact.exact_fraction,
        )
        self.assertIs(
            robust_optimizer._as_fraction,
            rbco.exact.exact_fraction,
        )

    def test_risk_probability_conversion_matches_the_shared_rule(self):
        coordinate = EdgeTimeCoordinate("edge", 0)

        for value in (Fraction(1, 3), 0.1, 0, 1, Fraction(3, 4)):
            with self.subTest(value=value):
                self.assertEqual(
                    risk_exact._probability_as_fraction(value, coordinate),
                    exact_fraction(value),
                )


class TestUncertaintySetBoundary(unittest.TestCase):
    def test_stored_probabilities_are_binary_floats(self):
        coordinate = EdgeTimeCoordinate("edge", 0)
        uncertainty = BudgetedProbabilityUncertaintySet(
            {coordinate: Fraction(1, 3)},
            {coordinate: Fraction(2, 3)},
            Fraction(1, 2),
        )

        stored = uncertainty.nominal_probabilities[coordinate]
        self.assertIsInstance(stored, float)
        self.assertEqual(
            exact_fraction(stored),
            Fraction.from_float(float(Fraction(1, 3))),
        )
        self.assertNotEqual(exact_fraction(stored), Fraction(1, 3))

    def test_budget_keeps_the_callers_rational_value(self):
        coordinate = EdgeTimeCoordinate("edge", 0)
        uncertainty = BudgetedProbabilityUncertaintySet(
            {coordinate: 0.0},
            {coordinate: 1.0},
            Fraction(1, 3),
        )

        self.assertIsInstance(uncertainty.gamma_u, float)
        self.assertEqual(uncertainty.exact_gamma_u, Fraction(1, 3))
        # The float budget is the nearest double, which is strictly smaller
        # than one third; an exactly-boundary rational must still be allowed.
        self.assertLess(
            Fraction.from_float(uncertainty.gamma_u),
            Fraction(1, 3),
        )
        uncertainty.materialize_probabilities(
            {coordinate: Fraction(1, 3)}
        )


if __name__ == "__main__":
    unittest.main()

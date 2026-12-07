"""Boundary and degenerate uncertainty-set cases."""

from __future__ import annotations

from fractions import Fraction
import unittest

from rbco.uncertainty import serialization
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)

FIRST = EdgeTimeCoordinate("first", 0)
SECOND = EdgeTimeCoordinate("second", 1)


class TestDegenerateSets(unittest.TestCase):
    def test_empty_set_is_valid_and_has_zero_budget(self):
        empty = BudgetedProbabilityUncertaintySet({}, {}, 0)

        self.assertEqual(empty.size, 0)
        self.assertEqual(empty.coordinates, ())
        self.assertEqual(empty.materialize_probabilities({}), {})
        self.assertEqual(empty.exact_gamma_u, Fraction(0))

    def test_empty_set_rejects_a_positive_budget(self):
        with self.assertRaisesRegex(ValueError, "0 <= gamma_u <= N"):
            BudgetedProbabilityUncertaintySet({}, {}, 1)

    def test_zero_budget_admits_only_zero_deviations(self):
        uncertainty = BudgetedProbabilityUncertaintySet(
            {FIRST: 0.25, SECOND: 0.5},
            {FIRST: 0.75, SECOND: 0.5},
            0.0,
        )

        probabilities = uncertainty.materialize_probabilities(
            {FIRST: 0.0, SECOND: 0.0}
        )
        self.assertEqual(probabilities[FIRST], 0.25)
        self.assertEqual(probabilities[SECOND], 0.5)

        with self.assertRaisesRegex(ValueError, "exceeds gamma_u"):
            uncertainty.materialize_probabilities(
                {FIRST: Fraction(1, 1000), SECOND: 0.0}
            )

    def test_full_budget_admits_every_unit_vector(self):
        uncertainty = BudgetedProbabilityUncertaintySet(
            {FIRST: 0.0, SECOND: 0.0},
            {FIRST: 1.0, SECOND: 1.0},
            2.0,
        )

        probabilities = uncertainty.materialize_probabilities(
            {FIRST: 1.0, SECOND: 1.0}
        )
        self.assertEqual(probabilities[FIRST], 1.0)
        self.assertEqual(probabilities[SECOND], 1.0)

    def test_zero_width_intervals_ignore_deviations(self):
        uncertainty = BudgetedProbabilityUncertaintySet(
            {FIRST: 0.4, SECOND: 0.6},
            {FIRST: 0.4, SECOND: 0.6},
            2.0,
        )

        for deviation in (0.0, 0.5, 1.0):
            probabilities = uncertainty.materialize_probabilities(
                {FIRST: deviation, SECOND: 1.0 - deviation}
            )
            self.assertEqual(probabilities[FIRST], 0.4)
            self.assertEqual(probabilities[SECOND], 0.6)

    def test_certain_and_impossible_probabilities(self):
        uncertainty = BudgetedProbabilityUncertaintySet(
            {FIRST: 1.0, SECOND: 0.0},
            {FIRST: 1.0, SECOND: 0.0},
            0.0,
        )
        probabilities = uncertainty.materialize_probabilities(
            {FIRST: 0.0, SECOND: 0.0}
        )

        self.assertEqual(probabilities[FIRST], 1.0)
        self.assertEqual(probabilities[SECOND], 0.0)

    def test_budget_one_is_feasible_with_one_saturated_coordinate(self):
        uncertainty = BudgetedProbabilityUncertaintySet(
            {FIRST: 0.0, SECOND: 0.0},
            {FIRST: 1.0, SECOND: 1.0},
            1.0,
        )
        probabilities = uncertainty.materialize_probabilities(
            {FIRST: 1.0, SECOND: 0.0}
        )

        self.assertEqual(probabilities[FIRST], 1.0)
        self.assertEqual(probabilities[SECOND], 0.0)

    def test_deviations_must_cover_the_exact_domain(self):
        uncertainty = BudgetedProbabilityUncertaintySet(
            {FIRST: 0.0},
            {FIRST: 1.0},
            1.0,
        )

        with self.assertRaisesRegex(ValueError, "Missing coordinates"):
            uncertainty.materialize_probabilities({})

        with self.assertRaisesRegex(ValueError, "unexpected coordinates"):
            uncertainty.materialize_probabilities(
                {FIRST: 0.0, SECOND: 0.0}
            )

    def test_degenerate_sets_serialize_and_round_trip(self):
        for uncertainty in (
            BudgetedProbabilityUncertaintySet({}, {}, 0),
            BudgetedProbabilityUncertaintySet(
                {FIRST: 0.5},
                {FIRST: 0.5},
                0,
            ),
            BudgetedProbabilityUncertaintySet(
                {FIRST: 1.0},
                {FIRST: 1.0},
                1.0,
            ),
        ):
            with self.subTest(size=uncertainty.size):
                restored = serialization.from_canonical_json(
                    serialization.to_canonical_json(uncertainty)
                )
                self.assertEqual(
                    serialization.to_canonical_dict(restored),
                    serialization.to_canonical_dict(uncertainty),
                )


if __name__ == "__main__":
    unittest.main()

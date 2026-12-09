"""The deviation plan is exact, admissible, and deterministic."""

from __future__ import annotations

from fractions import Fraction
import unittest

from rbco.scenarios import chain_scenario
from rbco.uncertainty.plan import deviation_plan
from rbco.uncertainty.types import EdgeTimeCoordinate


def coordinates(count: int) -> tuple[EdgeTimeCoordinate, ...]:
    return tuple(
        EdgeTimeCoordinate(f"e{index}->x", index)
        for index in range(count)
    )


class TestPlan(unittest.TestCase):

    def test_a_whole_budget_raises_whole_coordinates(self):
        plan = deviation_plan(coordinates(4), Fraction(2))

        self.assertEqual(
            [plan[coordinate] for coordinate in coordinates(4)],
            [Fraction(1), Fraction(1), Fraction(0), Fraction(0)],
        )
        self.assertEqual(sum(plan.values()), Fraction(2))

    def test_a_fractional_budget_leaves_one_partial_coordinate(self):
        plan = deviation_plan(coordinates(3), Fraction(3, 2))

        self.assertEqual(
            [plan[coordinate] for coordinate in coordinates(3)],
            [Fraction(1), Fraction(1, 2), Fraction(0)],
        )
        self.assertEqual(sum(plan.values()), Fraction(3, 2))

    def test_an_irrational_looking_float_budget_keeps_its_exact_value(self):
        plan = deviation_plan(coordinates(2), 0.1)

        self.assertEqual(
            sum(plan.values()),
            Fraction.from_float(0.1),
        )

    def test_a_zero_budget_raises_nothing(self):
        plan = deviation_plan(coordinates(3), 0)

        self.assertEqual(set(plan.values()), {Fraction(0)})

    def test_the_full_budget_raises_every_coordinate(self):
        plan = deviation_plan(coordinates(3), 3)

        self.assertEqual(set(plan.values()), {Fraction(1)})

    def test_no_coordinates_and_no_budget_is_empty(self):
        self.assertEqual(dict(deviation_plan((), 0)), {})

    def test_the_order_is_canonical_and_stable(self):
        plan = deviation_plan(reversed(coordinates(4)), Fraction(1))

        self.assertEqual(
            list(plan),
            [
                EdgeTimeCoordinate("e0->x", 0),
                EdgeTimeCoordinate("e1->x", 1),
                EdgeTimeCoordinate("e2->x", 2),
                EdgeTimeCoordinate("e3->x", 3),
            ],
        )

    def test_the_plan_is_immutable(self):
        plan = deviation_plan(coordinates(2), 1)

        with self.assertRaises(TypeError):
            plan[EdgeTimeCoordinate("e0->x", 0)] = Fraction(0)  # type: ignore[index]

    def test_duplicate_coordinates_are_rejected(self):
        duplicate = (coordinates(1)[0], coordinates(1)[0])

        with self.assertRaises(ValueError):
            deviation_plan(duplicate, 1)

    def test_a_budget_above_the_coordinate_count_is_rejected(self):
        with self.assertRaises(ValueError):
            deviation_plan(coordinates(2), 3)

    def test_a_negative_budget_is_rejected(self):
        with self.assertRaises(ValueError):
            deviation_plan(coordinates(2), -1)

    def test_a_boolean_budget_is_rejected(self):
        with self.assertRaises(TypeError):
            deviation_plan(coordinates(2), True)

    def test_a_scenario_accepts_the_plan(self):
        scenario = chain_scenario(length=3, seed=0)
        plan = deviation_plan(
            scenario.uncertainty.coordinates,
            scenario.uncertainty.exact_gamma_u,
        )
        materialized = scenario.uncertainty.materialize_probabilities(plan)

        self.assertEqual(
            sum(plan.values()),
            scenario.uncertainty.exact_gamma_u,
        )
        self.assertEqual(set(materialized), set(plan))


if __name__ == "__main__":
    unittest.main()

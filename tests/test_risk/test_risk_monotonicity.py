"""Monotonicity and continuity regressions for robust risk polynomials.

What these tests do and do not show
-----------------------------------

The protected-event risk is a multilinear polynomial with nonnegative
coefficients when it is built from an upward-closed protected event, so it
is coordinate-wise nondecreasing on the unit box and Lipschitz continuous
there. The tests below check those properties on finite, deterministic
samples. They are regression evidence, not a proof of monotonicity or
continuity for arbitrary inputs, and they do not establish any property of
the robust maximum beyond what the optimizer certifies.
"""

from __future__ import annotations

from fractions import Fraction
import random
import unittest

from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.uncertainty.types import EdgeTimeCoordinate

COORDINATES = tuple(
    EdgeTimeCoordinate(f"edge-{index}", index % 2)
    for index in range(3)
)


def monotone_polynomial(
    coefficients: tuple[Fraction, ...],
    gamma_u: Fraction = Fraction(3),
) -> RobustRiskPolynomial:
    """Build a polynomial whose coefficients are all nonnegative."""

    assert all(value >= 0 for value in coefficients)
    return RobustRiskPolynomial(
        coordinates=COORDINATES,
        probability_coefficients=coefficients,
        deviation_coefficients=coefficients,
        gamma_u=gamma_u,
    )


def lipschitz_constant(coefficients: tuple[Fraction, ...]) -> Fraction:
    """Sup-norm Lipschitz bound for a multilinear polynomial on [0, 1]^N."""

    total = Fraction(0)

    for mask, coefficient in enumerate(coefficients):
        total += abs(coefficient) * bin(mask).count("1")

    return total


class TestCoordinateMonotonicity(unittest.TestCase):
    def test_increasing_one_probability_never_decreases_risk(self):
        rng = random.Random(271828)

        for _ in range(12):
            coefficients = tuple(
                Fraction(rng.randint(0, 4), rng.randint(1, 5))
                for _ in range(1 << len(COORDINATES))
            )
            model = monotone_polynomial(coefficients)

            for _ in range(5):
                point = [
                    Fraction(rng.randint(0, 8), 8)
                    for _ in COORDINATES
                ]
                for index in range(len(COORDINATES)):
                    delta = Fraction(rng.randint(0, 8), 8)
                    increased = list(point)
                    increased[index] = min(
                        Fraction(1),
                        point[index] + delta,
                    )
                    with self.subTest(index=index, point=tuple(point)):
                        self.assertLessEqual(
                            model.evaluate_probabilities(
                                dict(zip(COORDINATES, point))
                            ),
                            model.evaluate_probabilities(
                                dict(zip(COORDINATES, increased))
                            ),
                        )

    def test_marginal_effect_equals_the_coefficient_sum(self):
        coefficients = (
            Fraction(0),
            Fraction(1, 2),
            Fraction(1, 3),
            Fraction(1, 4),
            Fraction(1, 5),
            Fraction(1, 6),
            Fraction(1, 7),
            Fraction(1, 8),
        )
        model = monotone_polynomial(coefficients)
        point = [
            Fraction(1, 3),
            Fraction(2, 5),
            Fraction(3, 7),
        ]
        zero_point = list(point)
        zero_point[1] = Fraction(0)
        one_point = list(point)
        one_point[1] = Fraction(1)

        marginal = (
            model.evaluate_probabilities(
                dict(zip(COORDINATES, one_point))
            )
            - model.evaluate_probabilities(
                dict(zip(COORDINATES, zero_point))
            )
        )
        # The marginal effect of coordinate 1 is the sum of the
        # coefficients of every monomial containing it, each multiplied by
        # the product of its other coordinates at the evaluation point.
        expected = Fraction(0)

        for mask, coefficient in enumerate(coefficients):
            if not mask & (1 << 1):
                continue

            term = coefficient

            for index, value in enumerate(point):
                if index == 1:
                    continue

                if mask & (1 << index):
                    term *= value

            expected += term

        self.assertEqual(marginal, expected)


class TestContinuity(unittest.TestCase):
    def test_lipschitz_bound_holds(self):
        rng = random.Random(161803)

        for _ in range(15):
            coefficients = tuple(
                Fraction(rng.randint(-4, 4), rng.randint(1, 4))
                for _ in range(1 << len(COORDINATES))
            )
            model = RobustRiskPolynomial(
                coordinates=COORDINATES,
                probability_coefficients=coefficients,
                deviation_coefficients=coefficients,
                gamma_u=Fraction(3),
            )
            first = [
                Fraction(rng.randint(0, 10), 10)
                for _ in COORDINATES
            ]
            second = [
                Fraction(rng.randint(0, 10), 10)
                for _ in COORDINATES
            ]
            difference = abs(
                model.evaluate_probabilities(
                    dict(zip(COORDINATES, first))
                )
                - model.evaluate_probabilities(
                    dict(zip(COORDINATES, second))
                )
            )
            bound = lipschitz_constant(coefficients) * max(
                abs(a - b) for a, b in zip(first, second)
            )
            with self.subTest(first=tuple(first), second=tuple(second)):
                self.assertLessEqual(difference, bound)

    def test_values_converge_under_shrinking_rational_steps(self):
        coefficients = (
            Fraction(0),
            Fraction(1),
            Fraction(1),
            Fraction(1),
            Fraction(1),
            Fraction(1),
            Fraction(1),
            Fraction(1),
        )
        model = monotone_polynomial(coefficients)
        base = [
            Fraction(1, 2),
            Fraction(1, 2),
            Fraction(1, 2),
        ]
        base_value = model.evaluate_probabilities(
            dict(zip(COORDINATES, base))
        )
        previous_difference = None

        for exponent in range(2, 9):
            step = Fraction(1, 2**exponent)
            moved = [value + step for value in base]
            difference = abs(
                model.evaluate_probabilities(
                    dict(zip(COORDINATES, moved))
                )
                - base_value
            )

            if previous_difference is not None:
                self.assertLessEqual(difference, previous_difference)

            previous_difference = difference


if __name__ == "__main__":
    unittest.main()

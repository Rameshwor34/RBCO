"""Independent soundness oracle for exact multilinear box bounds.

This module deliberately does not call ``bernstein_box_bounds`` to decide
what the bounds should be. It provides three independent checks:

1. exact interval arithmetic on the monomial form, which is a different
   algorithm from the Bernstein transform and yields a sound (usually
   looser) enclosure;
2. exhaustive evaluation on a rational lattice covering the box interior,
   not only its corners;
3. an attainment check showing that the production bounds are actually
   achieved at box corners.

Together these check that the Bernstein upper bound really encloses the
polynomial and is not merely internally consistent.
"""

from __future__ import annotations

from fractions import Fraction
from itertools import product
import random
import unittest

from rbco.risk.bernstein import bernstein_box_bounds
from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.uncertainty.types import EdgeTimeCoordinate


def independent_monomial_value(
    coefficients: tuple[Fraction, ...],
    point: tuple[Fraction, ...],
) -> Fraction:
    """Evaluate a multilinear polynomial from its subset masks."""

    total = Fraction(0)

    for mask, coefficient in enumerate(coefficients):
        if coefficient == 0:
            continue

        term = coefficient

        for index, value in enumerate(point):
            if mask & (1 << index):
                term *= value

        total += term

    return total


def independent_interval_enclosure(
    coefficients: tuple[Fraction, ...],
    lower: tuple[Fraction, ...],
    upper: tuple[Fraction, ...],
) -> tuple[Fraction, Fraction]:
    """Return a sound enclosure using per-monomial interval arithmetic."""

    total_lower = Fraction(0)
    total_upper = Fraction(0)

    for mask, coefficient in enumerate(coefficients):
        term_lower = Fraction(1)
        term_upper = Fraction(1)

        for index, (low, high) in enumerate(zip(lower, upper)):
            if not mask & (1 << index):
                continue

            # Multilinear factors in a box are nonnegative, so the product
            # interval is [product of lows, product of highs].
            term_lower *= low
            term_upper *= high

        if coefficient >= 0:
            total_lower += coefficient * term_lower
            total_upper += coefficient * term_upper
        else:
            total_lower += coefficient * term_upper
            total_upper += coefficient * term_lower

    return total_lower, total_upper


def lattice_points(
    lower: tuple[Fraction, ...],
    upper: tuple[Fraction, ...],
    divisions: int,
):
    """Yield every point of a rational lattice inside the box."""

    grids = [
        [
            low + (high - low) * step / divisions
            for step in range(divisions + 1)
        ]
        for low, high in zip(lower, upper)
    ]

    yield from product(*grids)


def corner_points(
    lower: tuple[Fraction, ...],
    upper: tuple[Fraction, ...],
):
    n = len(lower)
    for mask in range(1 << n):
        yield tuple(
            upper[index] if mask & (1 << index) else lower[index]
            for index in range(n)
        )


def make_polynomial(
    coefficients: tuple[Fraction, ...],
    gamma_u: Fraction,
) -> RobustRiskPolynomial:
    coordinate_count = len(coefficients).bit_length() - 1
    coordinates = tuple(
        EdgeTimeCoordinate(f"edge-{index}", index % 3)
        for index in range(coordinate_count)
    )
    return RobustRiskPolynomial(
        coordinates=coordinates,
        probability_coefficients=coefficients,
        deviation_coefficients=coefficients,
        gamma_u=gamma_u,
    )


class TestMultilinearBoxBoundOracle(unittest.TestCase):
    def test_interval_enclosure_contains_production_bounds(self):
        rng = random.Random(918273)
        for coordinate_count in range(1, 4):
            for _ in range(8):
                coefficients = tuple(
                    Fraction(rng.randint(-9, 9), rng.randint(1, 7))
                    for _ in range(1 << coordinate_count)
                )
                polynomial = make_polynomial(
                    coefficients,
                    Fraction(coordinate_count),
                )
                lower = tuple(
                    Fraction(rng.randint(0, 5), 6)
                    for _ in range(coordinate_count)
                )
                upper = tuple(
                    low + Fraction(rng.randint(0, 5), 6)
                    for low in lower
                )
                lower = tuple(min(value, Fraction(1)) for value in lower)
                upper = tuple(min(value, Fraction(1)) for value in upper)
                if any(low > high for low, high in zip(lower, upper)):
                    continue

                bounds = bernstein_box_bounds(
                    polynomial,
                    dict(zip(polynomial.coordinates, lower)),
                    dict(zip(polynomial.coordinates, upper)),
                )
                enclosure_lower, enclosure_upper = (
                    independent_interval_enclosure(
                        coefficients,
                        lower,
                        upper,
                    )
                )

                with self.subTest(
                    n=coordinate_count,
                    lower=lower,
                    upper=upper,
                ):
                    self.assertLessEqual(enclosure_lower, bounds.lower_bound)
                    self.assertLessEqual(bounds.upper_bound, enclosure_upper)

    def test_lattice_interior_values_stay_inside_production_bounds(self):
        rng = random.Random(445566)
        for coordinate_count in (1, 2, 3):
            for _ in range(4):
                coefficients = tuple(
                    Fraction(rng.randint(-4, 4), rng.randint(1, 5))
                    for _ in range(1 << coordinate_count)
                )
                polynomial = make_polynomial(
                    coefficients,
                    Fraction(coordinate_count),
                )
                lower = tuple(
                    Fraction(rng.randint(0, 3), 4)
                    for _ in range(coordinate_count)
                )
                upper = tuple(
                    min(Fraction(1), low + Fraction(1, 2))
                    for low in lower
                )
                bounds = bernstein_box_bounds(
                    polynomial,
                    dict(zip(polynomial.coordinates, lower)),
                    dict(zip(polynomial.coordinates, upper)),
                )

                for point in lattice_points(lower, upper, divisions=3):
                    value = independent_monomial_value(coefficients, point)
                    with self.subTest(
                        n=coordinate_count,
                        point=point,
                    ):
                        self.assertLessEqual(bounds.lower_bound, value)
                        self.assertLessEqual(value, bounds.upper_bound)

    def test_production_bounds_are_attained_at_corners(self):
        rng = random.Random(778899)
        for coordinate_count in (1, 2, 3, 4):
            coefficients = tuple(
                Fraction(rng.randint(-6, 6), rng.randint(1, 9))
                for _ in range(1 << coordinate_count)
            )
            polynomial = make_polynomial(
                coefficients,
                Fraction(coordinate_count),
            )
            lower = tuple(
                Fraction(rng.randint(0, 2), 3)
                for _ in range(coordinate_count)
            )
            upper = tuple(
                min(Fraction(1), low + Fraction(1, 3))
                for low in lower
            )
            bounds = bernstein_box_bounds(
                polynomial,
                dict(zip(polynomial.coordinates, lower)),
                dict(zip(polynomial.coordinates, upper)),
            )
            corner_values = [
                independent_monomial_value(coefficients, point)
                for point in corner_points(lower, upper)
            ]

            with self.subTest(n=coordinate_count, lower=lower):
                self.assertEqual(bounds.lower_bound, min(corner_values))
                self.assertEqual(bounds.upper_bound, max(corner_values))
                self.assertIn(bounds.lower_bound, corner_values)
                self.assertIn(bounds.upper_bound, corner_values)

    def test_zero_width_box_collapses_to_a_point_value(self):
        rng = random.Random(13579)
        for coordinate_count in (1, 2, 3):
            coefficients = tuple(
                Fraction(rng.randint(-5, 5), rng.randint(1, 6))
                for _ in range(1 << coordinate_count)
            )
            polynomial = make_polynomial(
                coefficients,
                Fraction(coordinate_count),
            )
            point = tuple(
                Fraction(rng.randint(0, 4), 5)
                for _ in range(coordinate_count)
            )
            bounds = bernstein_box_bounds(
                polynomial,
                dict(zip(polynomial.coordinates, point)),
                dict(zip(polynomial.coordinates, point)),
            )
            expected = independent_monomial_value(coefficients, point)

            with self.subTest(n=coordinate_count):
                self.assertEqual(bounds.lower_bound, expected)
                self.assertEqual(bounds.upper_bound, expected)


if __name__ == "__main__":
    unittest.main()

from fractions import Fraction
from random import Random
import unittest

from rbco.risk.bernstein import bernstein_box_bounds
from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.uncertainty.types import EdgeTimeCoordinate


FIRST = EdgeTimeCoordinate("first", 0)
SECOND = EdgeTimeCoordinate("second", 0)


def make_polynomial(
    deviation_coefficients: tuple[Fraction, ...],
    *,
    coordinates: tuple[EdgeTimeCoordinate, ...] = (FIRST, SECOND),
    gamma_u: Fraction = Fraction(1),
) -> RobustRiskPolynomial:
    return RobustRiskPolynomial(
        coordinates=coordinates,
        probability_coefficients=deviation_coefficients,
        deviation_coefficients=deviation_coefficients,
        gamma_u=gamma_u,
    )


def box(
    first_lower: Fraction,
    first_upper: Fraction,
    second_lower: Fraction,
    second_upper: Fraction,
) -> tuple[dict[EdgeTimeCoordinate, Fraction], ...]:
    return (
        {FIRST: first_lower, SECOND: second_lower},
        {FIRST: first_upper, SECOND: second_upper},
    )


class TestBernsteinBoxBounds(unittest.TestCase):
    def test_bounds_match_independent_rational_corner_evaluation(self):
        for coordinate_count in range(5):
            coordinates = tuple(
                EdgeTimeCoordinate(f"edge-{index}", index)
                for index in range(coordinate_count)
            )
            coefficients = tuple(
                Fraction((mask * 7 + coordinate_count * 3) % 13 - 6, 11)
                for mask in range(1 << coordinate_count)
            )
            polynomial = RobustRiskPolynomial(
                coordinates,
                coefficients,
                coefficients,
                Fraction(coordinate_count),
            )
            lower_values = tuple(
                Fraction(index, 2 * coordinate_count + 2)
                for index in range(coordinate_count)
            )
            upper_values = tuple(
                (lower + 1) / 2
                for lower in lower_values
            )
            lower = dict(zip(coordinates, lower_values))
            upper = dict(zip(coordinates, upper_values))

            result = bernstein_box_bounds(polynomial, lower, upper)
            corner_values = []

            for mask in range(1 << coordinate_count):
                point = {
                    coordinate: (
                        upper[coordinate]
                        if mask & (1 << index)
                        else lower[coordinate]
                    )
                    for index, coordinate in enumerate(coordinates)
                }
                corner_values.append(
                    polynomial.evaluate_deviations(point)
                )

            self.assertEqual(result.coefficients, tuple(corner_values))
            self.assertEqual(result.lower_bound, min(corner_values))
            self.assertEqual(result.upper_bound, max(corner_values))

    def test_seeded_rational_polynomials_match_all_box_corners(self):
        rng = Random(20261203)

        for case_index in range(20):
            coordinate_count = case_index % 5
            coordinates = [
                EdgeTimeCoordinate(f"edge-{index}", index)
                for index in range(coordinate_count)
            ]
            rng.shuffle(coordinates)
            ordered_coordinates = tuple(coordinates)
            coefficients = tuple(
                Fraction(rng.randint(-9, 9), rng.randint(1, 17))
                for _ in range(1 << coordinate_count)
            )
            polynomial = RobustRiskPolynomial(
                ordered_coordinates,
                coefficients,
                coefficients,
                Fraction(coordinate_count),
            )
            lower_values = []
            upper_values = []

            for index in range(coordinate_count):
                lower_value = Fraction(rng.randint(0, 10), 10)
                width_fraction = (
                    Fraction(0)
                    if (case_index + index) % 4 == 0
                    else Fraction(rng.randint(1, 10), 10)
                )
                lower_values.append(lower_value)
                upper_values.append(
                    lower_value + (1 - lower_value) * width_fraction
                )

            lower = dict(zip(ordered_coordinates, lower_values))
            upper = dict(zip(ordered_coordinates, upper_values))
            result = bernstein_box_bounds(polynomial, lower, upper)
            corner_values = []

            for mask in range(1 << coordinate_count):
                point = {
                    coordinate: (
                        upper[coordinate]
                        if mask & (1 << index)
                        else lower[coordinate]
                    )
                    for index, coordinate in enumerate(ordered_coordinates)
                }
                corner_values.append(
                    polynomial.evaluate_deviations(point)
                )

            with self.subTest(case_index=case_index):
                self.assertEqual(result.coefficients, tuple(corner_values))
                self.assertEqual(result.lower_bound, min(corner_values))
                self.assertEqual(result.upper_bound, max(corner_values))

    def test_chain_bound_on_half_box_is_exact(self):
        polynomial = make_polynomial(
            (Fraction(0), Fraction(0), Fraction(0), Fraction(1))
        )
        lower, upper = box(
            Fraction(0),
            Fraction(1, 2),
            Fraction(0),
            Fraction(1, 2),
        )

        result = bernstein_box_bounds(polynomial, lower, upper)

        self.assertEqual(
            result.coefficients,
            (
                Fraction(0),
                Fraction(0),
                Fraction(0),
                Fraction(1, 4),
            ),
        )
        self.assertEqual(result.lower_bound, Fraction(0))
        self.assertEqual(result.upper_bound, Fraction(1, 4))

    def test_or_polynomial_has_exact_corner_coefficients(self):
        polynomial = make_polynomial(
            (Fraction(0), Fraction(1), Fraction(1), Fraction(-1)),
            gamma_u=Fraction(1, 2),
        )
        lower, upper = box(
            Fraction(1, 4),
            Fraction(3, 4),
            Fraction(1, 4),
            Fraction(3, 4),
        )

        result = bernstein_box_bounds(polynomial, lower, upper)

        self.assertEqual(
            result.coefficients,
            (
                Fraction(7, 16),
                Fraction(13, 16),
                Fraction(13, 16),
                Fraction(15, 16),
            ),
        )
        self.assertEqual(result.lower_bound, Fraction(7, 16))
        self.assertEqual(result.upper_bound, Fraction(15, 16))

    def test_box_bound_contains_budget_feasible_region(self):
        polynomial = make_polynomial(
            (Fraction(0), Fraction(1), Fraction(1), Fraction(-1)),
            gamma_u=Fraction(1, 2),
        )
        lower = {FIRST: Fraction(0), SECOND: Fraction(0)}
        upper = {FIRST: Fraction(1), SECOND: Fraction(1)}

        result = bernstein_box_bounds(polynomial, lower, upper)

        self.assertEqual(
            result.upper_bound,
            Fraction(1),
        )
        self.assertEqual(
            polynomial.evaluate_deviations(
                {FIRST: Fraction(1, 2), SECOND: Fraction(0)}
            ),
            Fraction(1, 2),
        )

    def test_zero_width_coordinate_is_supported(self):
        polynomial = make_polynomial(
            (Fraction(0), Fraction(0), Fraction(0), Fraction(1))
        )
        lower = {FIRST: Fraction(1, 2), SECOND: Fraction(0)}
        upper = {FIRST: Fraction(1, 2), SECOND: Fraction(1)}

        result = bernstein_box_bounds(polynomial, lower, upper)

        self.assertEqual(
            result.coefficients,
            (
                Fraction(0),
                Fraction(0),
                Fraction(1, 2),
                Fraction(1, 2),
            ),
        )

    def test_zero_coordinate_constant_polynomial(self):
        polynomial = make_polynomial(
            (Fraction(3, 5),),
            coordinates=(),
            gamma_u=Fraction(0),
        )

        result = bernstein_box_bounds(polynomial, {}, {})

        self.assertEqual(result.coordinates, ())
        self.assertEqual(result.coefficients, (Fraction(3, 5),))
        self.assertEqual(result.lower_bound, Fraction(3, 5))
        self.assertEqual(result.upper_bound, Fraction(3, 5))

    def test_box_validation_rejects_bad_domains_and_endpoints(self):
        polynomial = make_polynomial(
            (Fraction(0), Fraction(0), Fraction(0), Fraction(1))
        )
        valid_lower = {FIRST: Fraction(0), SECOND: Fraction(0)}
        valid_upper = {FIRST: Fraction(1), SECOND: Fraction(1)}

        with self.assertRaisesRegex(ValueError, "exactly match"):
            bernstein_box_bounds(polynomial, {FIRST: Fraction(0)}, valid_upper)

        with self.assertRaisesRegex(ValueError, "exactly match"):
            bernstein_box_bounds(
                polynomial,
                valid_lower,
                {
                    FIRST: Fraction(1),
                    SECOND: Fraction(1),
                    EdgeTimeCoordinate("extra", 0): Fraction(1),
                },
            )

        with self.assertRaisesRegex(ValueError, "exceeds upper"):
            bernstein_box_bounds(
                polynomial,
                {FIRST: Fraction(1), SECOND: Fraction(0)},
                {FIRST: Fraction(0), SECOND: Fraction(1)},
            )

        with self.assertRaises(ValueError):
            bernstein_box_bounds(
                polynomial,
                {FIRST: Fraction(0), SECOND: Fraction(0)},
                {FIRST: Fraction(2), SECOND: Fraction(1)},
            )

        with self.assertRaisesRegex(ValueError, "must lie"):
            bernstein_box_bounds(
                polynomial,
                {FIRST: Fraction(-1, 10), SECOND: Fraction(0)},
                valid_upper,
            )

        with self.assertRaises(TypeError):
            bernstein_box_bounds(
                polynomial,
                {FIRST: True, SECOND: Fraction(0)},
                valid_upper,
            )

    def test_nonfinite_endpoint_and_coordinate_limit_are_rejected(self):
        polynomial = make_polynomial(
            (Fraction(0), Fraction(0), Fraction(0), Fraction(1))
        )
        lower = {FIRST: Fraction(0), SECOND: Fraction(0)}
        upper = {FIRST: Fraction(1), SECOND: Fraction(1)}

        with self.assertRaises(ValueError):
            bernstein_box_bounds(
                polynomial,
                lower,
                {FIRST: float("inf"), SECOND: Fraction(1)},
            )

        with self.assertRaisesRegex(ValueError, "support at most"):
            bernstein_box_bounds(
                polynomial,
                lower,
                upper,
                max_coordinates=1,
            )

    def test_input_mappings_are_not_mutated(self):
        polynomial = make_polynomial(
            (Fraction(0), Fraction(0), Fraction(0), Fraction(1))
        )
        lower = {FIRST: Fraction(1, 4), SECOND: Fraction(1, 4)}
        upper = {FIRST: Fraction(3, 4), SECOND: Fraction(3, 4)}
        original_lower = dict(lower)
        original_upper = dict(upper)

        bernstein_box_bounds(polynomial, lower, upper)

        self.assertEqual(lower, original_lower)
        self.assertEqual(upper, original_upper)


if __name__ == "__main__":
    unittest.main()

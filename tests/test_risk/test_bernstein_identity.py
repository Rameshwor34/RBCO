"""Cross-module identity fixtures for the exact Bernstein box bound.

RBCO-085 pins the degree-one Bernstein coefficient identity to an
independent corner enumeration, and pins the interval enclosure to the
Bernstein bound on a zero-width box. Nothing here reads private state:
each fixture compares two public computations that were written from
different definitions.
"""

from fractions import Fraction
from random import Random
import unittest

from rbco.risk.bernstein import bernstein_box_bounds
from rbco.risk.interval_bounds import interval_enclosure
from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.uncertainty.types import EdgeTimeCoordinate


COORDINATES = tuple(
    EdgeTimeCoordinate(f"edge-{index}", index) for index in range(4)
)

HAND_BOXES = (
    ((0, 1), (0, 1), (0, 1), (0, 1)),
    ((0, 0), (0, 1), (0, 1), (0, 1)),
    ((1, 1), (0, 1), (0, 1), (0, 1)),
    ((0, 1), (0, 1), (0, 1), (1, 1)),
    ((0, 0), (0, 0), (1, 1), (1, 1)),
    ((Fraction(1, 2), Fraction(1, 2)), (0, 1), (0, 1), (0, 1)),
    ((0, 1), (Fraction(1, 2), Fraction(1, 2)), (0, 1), (0, 1)),
    ((0, 1), (0, 1), (Fraction(1, 3), Fraction(2, 3)), (0, 1)),
    ((Fraction(1, 4), Fraction(3, 4)),) * 4,
    ((0, Fraction(1, 4)), (Fraction(1, 4), Fraction(1, 2)),
     (Fraction(1, 2), Fraction(3, 4)), (Fraction(3, 4), 1)),
    ((Fraction(1, 5), 1), (0, Fraction(4, 5)),
     (Fraction(1, 5), Fraction(4, 5)), (0, 1)),
    ((Fraction(1, 2), Fraction(1, 2)), (Fraction(1, 2), Fraction(1, 2)),
     (Fraction(1, 2), Fraction(1, 2)), (Fraction(1, 2), Fraction(1, 2))),
)


def make_polynomial(
    coefficients: tuple[Fraction, ...],
    coordinates: tuple[EdgeTimeCoordinate, ...] = COORDINATES,
) -> RobustRiskPolynomial:
    return RobustRiskPolynomial(
        coordinates,
        coefficients,
        coefficients,
        Fraction(len(coordinates)),
    )


def quartic_polynomial() -> RobustRiskPolynomial:
    coefficients = tuple(
        Fraction((mask * 5 + 3) % 11 - 5, 7) for mask in range(16)
    )
    return make_polynomial(coefficients)


def corner_values(
    polynomial: RobustRiskPolynomial,
    coordinates: tuple[EdgeTimeCoordinate, ...],
    lower: dict[EdgeTimeCoordinate, Fraction],
    upper: dict[EdgeTimeCoordinate, Fraction],
) -> list[Fraction]:
    values = []

    for mask in range(1 << len(coordinates)):
        point = {
            coordinate: (
                upper[coordinate]
                if mask & (1 << index)
                else lower[coordinate]
            )
            for index, coordinate in enumerate(coordinates)
        }
        values.append(polynomial.evaluate_deviations(point))

    return values


def hand_box(
    pairs: tuple[tuple[Fraction, Fraction], ...],
) -> tuple[
    dict[EdgeTimeCoordinate, Fraction],
    dict[EdgeTimeCoordinate, Fraction],
]:
    lower = {
        coordinate: Fraction(bounds[0])
        for coordinate, bounds in zip(COORDINATES, pairs)
    }
    upper = {
        coordinate: Fraction(bounds[1])
        for coordinate, bounds in zip(COORDINATES, pairs)
    }
    return lower, upper


class TestBernsteinCornerIdentity(unittest.TestCase):
    def test_twelve_hand_built_boxes_equal_independent_corner_enumeration(
        self,
    ):
        polynomial = quartic_polynomial()

        for box_index, pairs in enumerate(HAND_BOXES):
            lower, upper = hand_box(pairs)
            result = bernstein_box_bounds(polynomial, lower, upper)
            corners = corner_values(
                polynomial,
                COORDINATES,
                lower,
                upper,
            )

            with self.subTest(box_index=box_index):
                self.assertEqual(result.coefficients, tuple(corners))
                self.assertEqual(result.lower_bound, min(corners))
                self.assertEqual(result.upper_bound, max(corners))

    def test_forty_random_boxes_up_to_four_coordinates_agree_exactly(self):
        rng = Random(20261208)

        for case_index in range(40):
            coordinate_count = case_index % 5
            coordinates = tuple(
                EdgeTimeCoordinate(f"random-edge-{index}", index)
                for index in range(coordinate_count)
            )
            coefficients = tuple(
                Fraction(
                    rng.randint(-7, 7),
                    rng.randint(1, 13),
                )
                for _ in range(1 << coordinate_count)
            )
            polynomial = make_polynomial(coefficients, coordinates)
            lower_values = []
            upper_values = []

            for index in range(coordinate_count):
                lower_value = Fraction(rng.randint(0, 12), 12)
                if (case_index + index) % 3 == 0:
                    width = Fraction(0)
                else:
                    width = Fraction(
                        rng.randint(0, 12),
                        12,
                    ) * (1 - lower_value)
                lower_values.append(lower_value)
                upper_values.append(lower_value + width)

            lower = dict(zip(coordinates, lower_values))
            upper = dict(zip(coordinates, upper_values))
            result = bernstein_box_bounds(polynomial, lower, upper)
            corners = corner_values(polynomial, coordinates, lower, upper)

            with self.subTest(case_index=case_index):
                self.assertEqual(result.coefficients, tuple(corners))
                self.assertEqual(result.lower_bound, min(corners))
                self.assertEqual(result.upper_bound, max(corners))

    def test_zero_width_box_agrees_with_the_interval_enclosure(self):
        polynomial = quartic_polynomial()
        point_values = (
            Fraction(1, 4),
            Fraction(1, 2),
            Fraction(3, 4),
            Fraction(1, 3),
        )
        lower = dict(zip(COORDINATES, point_values))
        upper = dict(lower)
        point_value = polynomial.evaluate_deviations(lower)

        result = bernstein_box_bounds(polynomial, lower, upper)
        enclosure = interval_enclosure(
            polynomial,
            point_values,
            point_values,
        )

        self.assertEqual(result.coefficients, (point_value,) * 16)
        self.assertEqual(result.lower_bound, point_value)
        self.assertEqual(result.upper_bound, point_value)
        self.assertEqual(enclosure, (result.lower_bound, result.upper_bound))
        self.assertEqual(enclosure[0], enclosure[1])


if __name__ == "__main__":
    unittest.main()

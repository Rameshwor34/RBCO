"""Exact evaluation invariants for robust risk polynomials.

These tests pin the coefficient convention (subset bitmask, coordinate
order), the multilinear evaluation, the affine deviation form, and the
domain validation. Every check uses exact rational arithmetic.
"""

from __future__ import annotations

from fractions import Fraction
import random
import unittest

from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.uncertainty.types import EdgeTimeCoordinate

COORDINATES = tuple(
    EdgeTimeCoordinate(f"edge-{index}", index // 2)
    for index in range(3)
)


def monomial_value(
    coefficients: tuple[Fraction, ...],
    point: tuple[Fraction, ...],
) -> Fraction:
    total = Fraction(0)

    for mask, coefficient in enumerate(coefficients):
        term = coefficient

        for index, value in enumerate(point):
            if mask & (1 << index):
                term *= value

        total += term

    return total


def polynomial(
    coefficients: tuple[Fraction, ...],
    *,
    gamma_u: Fraction = Fraction(3),
    deviation_coefficients: tuple[Fraction, ...] | None = None,
) -> RobustRiskPolynomial:
    return RobustRiskPolynomial(
        coordinates=COORDINATES,
        probability_coefficients=coefficients,
        deviation_coefficients=(
            coefficients
            if deviation_coefficients is None
            else deviation_coefficients
        ),
        gamma_u=gamma_u,
    )


class TestCoefficientConvention(unittest.TestCase):
    def test_single_mask_coefficients_isolate_coordinates(self):
        for mask in range(1 << len(COORDINATES)):
            coefficients = tuple(
                Fraction(1) if index == mask else Fraction(0)
                for index in range(1 << len(COORDINATES))
            )
            model = polynomial(coefficients)
            point = (
                Fraction(1, 2),
                Fraction(2, 3),
                Fraction(3, 5),
            )
            expected = Fraction(1)

            for index, value in enumerate(point):
                if mask & (1 << index):
                    expected *= value

            with self.subTest(mask=mask):
                self.assertEqual(
                    model.evaluate_probabilities(
                        dict(zip(COORDINATES, point))
                    ),
                    expected,
                )

    def test_zero_order_polynomial_is_a_constant(self):
        model = RobustRiskPolynomial(
            coordinates=(),
            probability_coefficients=(Fraction(3, 7),),
            deviation_coefficients=(Fraction(3, 7),),
            gamma_u=Fraction(0),
        )

        self.assertEqual(model.evaluate_probabilities({}), Fraction(3, 7))
        self.assertEqual(model.evaluate_deviations({}), Fraction(3, 7))


class TestProbabilityEvaluation(unittest.TestCase):
    def test_matches_independent_monomial_evaluation(self):
        rng = random.Random(31415)

        for _ in range(12):
            coefficients = tuple(
                Fraction(rng.randint(-5, 5), rng.randint(1, 7))
                for _ in range(1 << len(COORDINATES))
            )
            model = polynomial(coefficients)
            point = tuple(
                Fraction(rng.randint(0, 10), 10)
                for _ in COORDINATES
            )

            with self.subTest(point=point):
                self.assertEqual(
                    model.evaluate_probabilities(
                        dict(zip(COORDINATES, point))
                    ),
                    monomial_value(coefficients, point),
                )

    def test_vertex_values_are_exact(self):
        coefficients = (
            Fraction(1),
            Fraction(2),
            Fraction(3),
            Fraction(4),
            Fraction(5),
            Fraction(6),
            Fraction(7),
            Fraction(8),
        )
        model = polynomial(coefficients)

        for mask in range(1 << len(COORDINATES)):
            point = tuple(
                Fraction(int(bool(mask & (1 << index))))
                for index in range(len(COORDINATES))
            )
            with self.subTest(mask=mask):
                self.assertEqual(
                    model.evaluate_probabilities(
                        dict(zip(COORDINATES, point))
                    ),
                    monomial_value(coefficients, point),
                )

    def test_coordinate_permutation_preserves_the_value(self):
        coefficients = (
            Fraction(1, 2),
            Fraction(-1, 3),
            Fraction(2, 5),
            Fraction(1, 7),
            Fraction(-3, 4),
            Fraction(5, 6),
            Fraction(1, 9),
            Fraction(-2, 11),
        )
        point = (Fraction(1, 4), Fraction(1, 2), Fraction(3, 4))
        base_value = monomial_value(coefficients, point)

        permutation = (2, 0, 1)
        permuted_coordinates = tuple(COORDINATES[index] for index in permutation)
        permuted_coefficients = []

        for new_mask in range(8):
            old_mask = 0

            for new_index, old_index in enumerate(permutation):
                if new_mask & (1 << new_index):
                    old_mask |= 1 << old_index

            permuted_coefficients.append(coefficients[old_mask])

        permuted_model = RobustRiskPolynomial(
            coordinates=permuted_coordinates,
            probability_coefficients=tuple(permuted_coefficients),
            deviation_coefficients=tuple(permuted_coefficients),
            gamma_u=Fraction(3),
        )
        permuted_point = tuple(point[index] for index in permutation)

        self.assertEqual(
            permuted_model.evaluate_probabilities(
                dict(zip(permuted_coordinates, permuted_point))
            ),
            base_value,
        )


class TestDeviationEvaluation(unittest.TestCase):
    def test_affine_substitution_matches_direct_computation(self):
        # R(p) = 1 + p0 + 2 p1 + 3 p0 p1.
        probability_coefficients = (
            Fraction(1),
            Fraction(1),
            Fraction(2),
            Fraction(3),
        )
        nominal = (Fraction(1, 2), Fraction(1, 3))
        upper = (Fraction(3, 4), Fraction(5, 6))
        width = tuple(high - low for low, high in zip(nominal, upper))

        deviation_coefficients = (
            Fraction(1)
            + probability_coefficients[1] * nominal[0]
            + probability_coefficients[2] * nominal[1]
            + probability_coefficients[3] * nominal[0] * nominal[1],
            (
                probability_coefficients[1]
                + probability_coefficients[3] * nominal[1]
            )
            * width[0],
            (
                probability_coefficients[2]
                + probability_coefficients[3] * nominal[0]
            )
            * width[1],
            probability_coefficients[3] * width[0] * width[1],
        )
        coordinates = COORDINATES[:2]
        model = RobustRiskPolynomial(
            coordinates=coordinates,
            probability_coefficients=probability_coefficients,
            deviation_coefficients=deviation_coefficients,
            gamma_u=Fraction(2),
        )

        for deviations in (
            (Fraction(0), Fraction(0)),
            (Fraction(1), Fraction(0)),
            (Fraction(1, 2), Fraction(1, 2)),
            (Fraction(3, 4), Fraction(1)),
        ):
            probabilities = tuple(
                low + delta * width_i
                for low, delta, width_i in zip(
                    nominal,
                    deviations,
                    width,
                )
            )
            with self.subTest(deviations=deviations):
                self.assertEqual(
                    model.evaluate_deviations(
                        dict(zip(coordinates, deviations))
                    ),
                    model.evaluate_probabilities(
                        dict(zip(coordinates, probabilities))
                    ),
                )

    def test_budget_boundary_is_exact(self):
        coordinates = COORDINATES[:2]
        model = RobustRiskPolynomial(
            coordinates=coordinates,
            probability_coefficients=(
                Fraction(0),
                Fraction(1),
                Fraction(1),
                Fraction(0),
            ),
            deviation_coefficients=(
                Fraction(0),
                Fraction(1),
                Fraction(1),
                Fraction(0),
            ),
            gamma_u=Fraction(1),
        )

        self.assertEqual(
            model.evaluate_deviations(
                {coordinates[0]: Fraction(1, 2), coordinates[1]: Fraction(1, 2)}
            ),
            Fraction(1),
        )

        with self.assertRaisesRegex(ValueError, "exceeds gamma_u"):
            model.evaluate_deviations(
                {
                    coordinates[0]: Fraction(1, 2),
                    coordinates[1]: Fraction(1, 2) + Fraction(1, 2**55),
                }
            )


class TestDomainValidation(unittest.TestCase):
    def setUp(self) -> None:
        self.model = polynomial(
            (Fraction(0), Fraction(1), Fraction(0), Fraction(0),
             Fraction(0), Fraction(0), Fraction(0), Fraction(0))
        )

    def test_missing_and_extra_coordinates_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "Missing coordinates"):
            self.model.evaluate_probabilities(
                {COORDINATES[0]: Fraction(0)}
            )

        extra = EdgeTimeCoordinate("edge-extra", 7)

        with self.assertRaisesRegex(ValueError, "unexpected coordinates"):
            self.model.evaluate_probabilities(
                {
                    coordinate: Fraction(0)
                    for coordinate in COORDINATES
                }
                | {extra: Fraction(0)}
            )

    def test_out_of_range_and_boolean_values_are_rejected(self):
        for value in (Fraction(-1, 4), Fraction(5, 4)):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.model.evaluate_probabilities(
                        {
                            coordinate: value
                            for coordinate in COORDINATES
                        }
                    )

        with self.assertRaises(TypeError):
            self.model.evaluate_probabilities(
                {
                    coordinate: False
                    for coordinate in COORDINATES
                }
            )


if __name__ == "__main__":
    unittest.main()

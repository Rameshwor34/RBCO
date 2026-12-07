"""Tests for independent interval-arithmetic leaf bound verification."""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
import random
import unittest

from rbco.risk.interval_bounds import (
    check_leaf_bounds,
    interval_enclosure,
)
from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.risk.robust_optimizer import maximize_robust_risk
from rbco.uncertainty.types import EdgeTimeCoordinate


def product_polynomial() -> RobustRiskPolynomial:
    return RobustRiskPolynomial(
        coordinates=(
            EdgeTimeCoordinate("edge-x", 0),
            EdgeTimeCoordinate("edge-y", 0),
        ),
        probability_coefficients=(
            Fraction(0),
            Fraction(0),
            Fraction(0),
            Fraction(1),
        ),
        deviation_coefficients=(
            Fraction(0),
            Fraction(0),
            Fraction(0),
            Fraction(1),
        ),
        gamma_u=Fraction(1, 2),
    )


def alternating_polynomial() -> RobustRiskPolynomial:
    return RobustRiskPolynomial(
        coordinates=(
            EdgeTimeCoordinate("edge-x", 0),
            EdgeTimeCoordinate("edge-y", 0),
        ),
        probability_coefficients=(
            Fraction(0),
            Fraction(1),
            Fraction(1),
            Fraction(-1),
        ),
        deviation_coefficients=(
            Fraction(0),
            Fraction(1),
            Fraction(1),
            Fraction(-1),
        ),
        gamma_u=Fraction(1),
    )


def corner_values(
    polynomial: RobustRiskPolynomial,
    lower: tuple[Fraction, ...],
    upper: tuple[Fraction, ...],
) -> list[Fraction]:
    values = []
    coordinate_count = len(lower)

    for mask in range(1 << coordinate_count):
        point = tuple(
            upper[index] if mask & (1 << index) else lower[index]
            for index in range(coordinate_count)
        )
        total = Fraction(0)

        for coefficient_mask, coefficient in enumerate(
            polynomial.deviation_coefficients
        ):
            term = coefficient

            for index, value in enumerate(point):
                if coefficient_mask & (1 << index):
                    term *= value

            total += term

        values.append(total)

    return values


class TestIntervalEnclosure(unittest.TestCase):
    def test_enclosure_contains_every_corner_value(self):
        rng = random.Random(20260101)

        for coordinate_count in (1, 2, 3):
            coordinates = tuple(
                EdgeTimeCoordinate(f"edge-{index}", 0)
                for index in range(coordinate_count)
            )

            for _ in range(10):
                coefficients = tuple(
                    Fraction(rng.randint(-5, 5), rng.randint(1, 4))
                    for _ in range(1 << coordinate_count)
                )
                polynomial = RobustRiskPolynomial(
                    coordinates=coordinates,
                    probability_coefficients=coefficients,
                    deviation_coefficients=coefficients,
                    gamma_u=Fraction(coordinate_count),
                )
                lower = tuple(
                    Fraction(rng.randint(0, 3), 4)
                    for _ in range(coordinate_count)
                )
                upper = tuple(
                    min(Fraction(1), low + Fraction(1, 2))
                    for low in lower
                )
                enclosure = interval_enclosure(
                    polynomial,
                    lower,
                    upper,
                )

                for value in corner_values(polynomial, lower, upper):
                    with self.subTest(
                        n=coordinate_count,
                        lower=lower,
                        upper=upper,
                    ):
                        self.assertLessEqual(enclosure[0], value)
                        self.assertLessEqual(value, enclosure[1])

    def test_enclosure_is_sound_but_can_be_loose(self):
        polynomial = alternating_polynomial()
        lower = (Fraction(0), Fraction(0))
        upper = (Fraction(1), Fraction(1))
        enclosure_lower, enclosure_upper = interval_enclosure(
            polynomial,
            lower,
            upper,
        )
        corners = corner_values(polynomial, lower, upper)

        self.assertLessEqual(enclosure_lower, min(corners))
        self.assertLessEqual(max(corners), enclosure_upper)
        # The Bernstein bound is exactly [0, 1] here; interval arithmetic
        # dilates because of the negative cross term.
        self.assertEqual(min(corners), Fraction(0))
        self.assertEqual(max(corners), Fraction(1))
        self.assertLess(enclosure_lower, Fraction(0))
        self.assertGreater(enclosure_upper, Fraction(1))

    def test_invalid_arguments_are_rejected(self):
        polynomial = product_polynomial()

        with self.assertRaises(TypeError):
            interval_enclosure("polynomial", (Fraction(0),), (Fraction(1),))
        with self.assertRaises(ValueError):
            interval_enclosure(
                polynomial,
                (Fraction(0),),
                (Fraction(1),),
            )
        with self.assertRaises(ValueError):
            interval_enclosure(
                polynomial,
                (Fraction(0), Fraction(0)),
                (Fraction(2), Fraction(1)),
            )


class TestLeafBoundCheck(unittest.TestCase):
    def test_search_certificate_passes_the_independent_check(self):
        polynomial = product_polynomial()
        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 1000),
        )
        report = check_leaf_bounds(polynomial, certificate)

        self.assertGreater(report.checked_leaves, 0)
        self.assertGreaterEqual(report.maximum_slack, 0)

    def test_leaf_bound_above_the_enclosure_is_rejected(self):
        polynomial = alternating_polynomial()
        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 1000),
        )
        leaf = certificate.root

        while leaf.children is not None:
            leaf = leaf.children[0]

        object.__setattr__(leaf, "upper_bound", Fraction(100))

        with self.assertRaisesRegex(
            ValueError,
            "exceeds the independent interval enclosure",
        ):
            check_leaf_bounds(polynomial, certificate)

    def test_shared_subtree_is_rejected(self):
        polynomial = product_polynomial()
        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 1000),
        )
        root = certificate.root
        shared = replace(
            root,
            children=(root.children[0], root.children[0]),
        )

        with self.assertRaisesRegex(ValueError, "shared node or a cycle"):
            check_leaf_bounds(
                polynomial,
                replace(certificate, root=shared),
            )

    def test_wrong_types_are_rejected(self):
        polynomial = product_polynomial()
        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 1000),
        )

        with self.assertRaises(TypeError):
            check_leaf_bounds("polynomial", certificate)
        with self.assertRaises(TypeError):
            check_leaf_bounds(polynomial, object())


if __name__ == "__main__":
    unittest.main()

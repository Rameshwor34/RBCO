"""Analytical robust-risk fixtures with independently known optima.

Each fixture states the exact maximum of a multilinear risk polynomial
over the budgeted deviation polytope, derived analytically rather than by
the optimizer under test:

- ``prod d_i``: by AM-GM the maximum over ``sum d_i <= gamma`` is
  ``(gamma / n)**n`` when ``gamma <= n``;
- ``sum d_i``: linear, so the maximum is ``min(n, gamma)``;
- ``d_1 d_2`` with ``gamma = 1``: the interior maximum ``1/4`` at
  ``(1/2, 1/2)`` where every vertex gives zero;
- ``d_1 + d_2 - d_1 d_2`` with ``gamma = 1``: maximum ``1``;
- a constant: the maximum is the constant.

The optimizer must enclose the analytical value and must never claim a gap
that excludes it.
"""

from __future__ import annotations

from fractions import Fraction
import unittest

from rbco.risk.robust_certificate import verify_robust_risk_certificate
from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.risk.robust_optimizer import maximize_robust_risk
from rbco.uncertainty.types import EdgeTimeCoordinate


def coordinates(count: int) -> tuple[EdgeTimeCoordinate, ...]:
    return tuple(
        EdgeTimeCoordinate(f"edge-{index}", index // 2)
        for index in range(count)
    )


def polynomial(
    terms: dict[int, Fraction],
    coordinate_count: int,
    gamma_u: Fraction,
) -> RobustRiskPolynomial:
    coefficient_count = 1 << coordinate_count
    coefficients = tuple(
        terms.get(mask, Fraction(0))
        for mask in range(coefficient_count)
    )
    return RobustRiskPolynomial(
        coordinates=coordinates(coordinate_count),
        probability_coefficients=coefficients,
        deviation_coefficients=coefficients,
        gamma_u=gamma_u,
    )


def product_terms(coordinate_count: int) -> dict[int, Fraction]:
    return {(1 << coordinate_count) - 1: Fraction(1)}


def sum_terms(coordinate_count: int) -> dict[int, Fraction]:
    return {
        1 << index: Fraction(1) for index in range(coordinate_count)
    }


class TestAnalyticalFixtures(unittest.TestCase):
    def assert_encloses(
        self,
        model: RobustRiskPolynomial,
        expected: Fraction,
    ) -> None:
        certificate = maximize_robust_risk(
            model,
            Fraction(1, 1000),
            max_coordinates=len(model.coordinates),
        )
        verify_robust_risk_certificate(model, certificate)

        self.assertLessEqual(
            certificate.lower_bound,
            expected,
            "the certified lower bound exceeds the analytical optimum",
        )
        self.assertLessEqual(
            expected,
            certificate.upper_bound,
            "the certified upper bound excludes the analytical optimum",
        )

    def test_geometric_product_attains_the_am_gm_optimum(self):
        cases = (
            (2, Fraction(1, 2), Fraction(1, 16)),
            (2, Fraction(1), Fraction(1, 4)),
            (2, Fraction(2), Fraction(1)),
            (3, Fraction(1), Fraction(1, 27)),
            (3, Fraction(3, 2), Fraction(1, 8)),
            (3, Fraction(3), Fraction(1)),
        )

        for coordinate_count, gamma_u, expected in cases:
            with self.subTest(n=coordinate_count, gamma=gamma_u):
                self.assertEqual(
                    expected,
                    (gamma_u / coordinate_count) ** coordinate_count,
                )
                self.assert_encloses(
                    polynomial(
                        product_terms(coordinate_count),
                        coordinate_count,
                        gamma_u,
                    ),
                    expected,
                )

    def test_linear_sum_maximum_is_the_saturated_budget(self):
        cases = (
            (2, Fraction(1, 2), Fraction(1, 2)),
            (2, Fraction(1), Fraction(1)),
            (2, Fraction(2), Fraction(2)),
            (3, Fraction(1), Fraction(1)),
            (3, Fraction(2), Fraction(2)),
            (3, Fraction(3), Fraction(3)),
        )

        for coordinate_count, gamma_u, expected in cases:
            with self.subTest(n=coordinate_count, gamma=gamma_u):
                self.assertEqual(
                    expected,
                    min(Fraction(coordinate_count), gamma_u),
                )
                self.assert_encloses(
                    polynomial(
                        sum_terms(coordinate_count),
                        coordinate_count,
                        gamma_u,
                    ),
                    expected,
                )

    def test_interior_product_maximum_is_one_quarter(self):
        model = polynomial({3: Fraction(1)}, 2, Fraction(1))
        certificate = maximize_robust_risk(
            model,
            Fraction(1, 100000),
            max_coordinates=2,
        )
        verify_robust_risk_certificate(model, certificate)

        self.assertLessEqual(certificate.lower_bound, Fraction(1, 4))
        self.assertLessEqual(Fraction(1, 4), certificate.upper_bound)
        # The optimum is interior, so a certificate that only sampled
        # vertices would report a zero lower bound.
        self.assertGreater(certificate.lower_bound, Fraction(0))

    def test_overlap_event_fixture(self):
        # f = d1 + d2 - d1 d2, a two-edge union event with budget 1.
        model = polynomial(
            {1: Fraction(1), 2: Fraction(1), 3: Fraction(-1)},
            2,
            Fraction(1),
        )
        self.assert_encloses(model, Fraction(1))

    def test_constant_fixture(self):
        for gamma_u in (Fraction(0), Fraction(1, 2), Fraction(1), Fraction(2)):
            with self.subTest(gamma=gamma_u):
                self.assert_encloses(
                    polynomial({0: Fraction(3, 10)}, 2, gamma_u),
                    Fraction(3, 10),
                )

    def test_single_coordinate_linear_fixture(self):
        cases = (
            (Fraction(0), Fraction(0)),
            (Fraction(1, 4), Fraction(1, 4)),
            (Fraction(1), Fraction(1)),
        )

        for gamma_u, expected in cases:
            with self.subTest(gamma=gamma_u):
                self.assert_encloses(
                    polynomial(
                        {1: Fraction(1)},
                        1,
                        gamma_u,
                    ),
                    expected,
                )


if __name__ == "__main__":
    unittest.main()

"""Exact two-dimensional reference for budgeted bilinear robust optimization.

The reference maximizes ``f(x, y) = a + b*x + c*y + d*x*y`` over

    P = {(x, y) : 0 <= x <= 1, 0 <= y <= 1, x + y <= gamma_u}

by enumerating the polygon's vertices together with every stationary point
of ``f`` restricted to each polygon edge and to the interior. It never calls
the production branch-and-bound routine. This matters because a vertex-only
maximizer is wrong here: for ``f = x*y`` and ``gamma_u = 1`` the maximum
``1/4`` is attained at the interior point ``(1/2, 1/2)``, and every vertex
gives zero.
"""

from __future__ import annotations

from fractions import Fraction
import unittest

from rbco.risk.robust_certificate import verify_robust_risk_certificate
from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.risk.robust_optimizer import maximize_robust_risk
from rbco.uncertainty.types import EdgeTimeCoordinate

Bilinear = tuple[Fraction, Fraction, Fraction, Fraction]


def bilinear_value(
    coefficients: Bilinear,
    x: Fraction,
    y: Fraction,
) -> Fraction:
    a, b, c, d = coefficients
    return a + b * x + c * y + d * x * y


def polygon_vertices(gamma_u: Fraction) -> tuple[tuple[Fraction, ...], ...]:
    """Vertices of [0,1]^2 intersected with x + y <= gamma_u."""

    vertices = []

    def add(x: Fraction, y: Fraction) -> None:
        if 0 <= x <= 1 and 0 <= y <= 1 and x + y <= gamma_u:
            vertices.append((x, y))

    add(Fraction(0), Fraction(0))
    add(min(Fraction(1), gamma_u), Fraction(0))
    add(Fraction(0), min(Fraction(1), gamma_u))

    if gamma_u > 1:
        add(Fraction(1), gamma_u - 1)
        add(gamma_u - 1, Fraction(1))

    return tuple(vertices)


def exact_bilinear_maximum(
    coefficients: Bilinear,
    gamma_u: Fraction,
) -> Fraction:
    """Return the exact constrained maximum without production code."""

    if not 0 <= gamma_u <= 2:
        raise ValueError("gamma_u must lie in [0, 2].")

    a, b, c, d = coefficients
    candidates: set[tuple[Fraction, ...]] = set()
    vertices = polygon_vertices(gamma_u)
    candidates.update(vertices)

    # The active edge x + y = gamma_u, when it intersects the unit square.
    if gamma_u >= 1:
        edge_lower = gamma_u - 1
        edge_upper = Fraction(1)
    else:
        edge_lower = Fraction(0)
        edge_upper = gamma_u

    if edge_lower <= edge_upper:
        # f(x, gamma_u - x) as a univariate quadratic in x.
        quadratic = d * -1  # coefficient of x^2 via d*x*(gamma_u - x)
        linear = b - c + d * gamma_u

        if quadratic != 0:
            stationary = -linear / (2 * quadratic)
            if edge_lower <= stationary <= edge_upper:
                candidates.add(
                    (stationary, gamma_u - stationary)
                )

    # Unique stationary point in the interior, if the bilinear form has one.
    if d != 0:
        stationary_x = -c / d
        stationary_y = -b / d
        if (
            0 <= stationary_x <= 1
            and 0 <= stationary_y <= 1
            and stationary_x + stationary_y <= gamma_u
        ):
            candidates.add((stationary_x, stationary_y))
    elif b == 0 and c == 0:
        # Constant function: any feasible point attains the maximum.
        candidates.add(vertices[0])

    if not candidates:
        raise AssertionError("The feasible polygon must be nonempty.")

    return max(
        bilinear_value(coefficients, x, y)
        for x, y in candidates
    )


def make_polynomial(
    coefficients: Bilinear,
    gamma_u: Fraction,
) -> RobustRiskPolynomial:
    return RobustRiskPolynomial(
        coordinates=(
            EdgeTimeCoordinate("edge-x", 0),
            EdgeTimeCoordinate("edge-y", 1),
        ),
        probability_coefficients=coefficients,
        deviation_coefficients=coefficients,
        gamma_u=gamma_u,
    )


class TestExactBilinearReference(unittest.TestCase):
    def test_vertex_enumeration_is_not_enough(self):
        # Permanent regression fixture from the specification.
        coefficients = (Fraction(0), Fraction(0), Fraction(0), Fraction(1))
        maximum = exact_bilinear_maximum(coefficients, Fraction(1))
        self.assertEqual(maximum, Fraction(1, 4))

        vertex_values = [
            bilinear_value(coefficients, x, y)
            for x, y in polygon_vertices(Fraction(1))
        ]
        self.assertTrue(vertex_values)
        self.assertEqual(max(vertex_values), Fraction(0))

        self.assertEqual(
            bilinear_value(coefficients, Fraction(1, 2), Fraction(1, 2)),
            Fraction(1, 4),
        )

    def test_degenerate_budgets(self):
        coefficients = (Fraction(1, 3), Fraction(-2, 5), Fraction(4, 7), Fraction(3, 4))

        # gamma_u = 0 forces the origin.
        self.assertEqual(
            exact_bilinear_maximum(coefficients, Fraction(0)),
            bilinear_value(coefficients, Fraction(0), Fraction(0)),
        )

        # gamma_u = 2 removes the coupling constraint: the square's corners
        # and any interior stationary point are candidates.
        maximum = exact_bilinear_maximum(coefficients, Fraction(2))
        corners = [
            bilinear_value(coefficients, x, y)
            for x in (Fraction(0), Fraction(1))
            for y in (Fraction(0), Fraction(1))
        ]
        self.assertGreaterEqual(maximum, max(corners))

    def test_linear_and_constant_forms(self):
        # d = 0 is linear; the maximum is at a vertex.
        linear = (Fraction(0), Fraction(1), Fraction(2), Fraction(0))
        self.assertEqual(
            exact_bilinear_maximum(linear, Fraction(1)),
            Fraction(2),
        )

        constant = (Fraction(5, 9), Fraction(0), Fraction(0), Fraction(0))
        for gamma_u in (Fraction(0), Fraction(1, 2), Fraction(1), Fraction(2)):
            with self.subTest(gamma_u=gamma_u):
                self.assertEqual(
                    exact_bilinear_maximum(constant, gamma_u),
                    Fraction(5, 9),
                )

    def test_benchmark_optima_are_reproduced(self):
        cases = (
            # (a, b, c, d), gamma_u, expected maximum
            ((Fraction(0), Fraction(0), Fraction(0), Fraction(1)), Fraction(1, 2), Fraction(1, 16)),
            ((Fraction(0), Fraction(0), Fraction(0), Fraction(1)), Fraction(1), Fraction(1, 4)),
            ((Fraction(0), Fraction(0), Fraction(0), Fraction(1)), Fraction(3, 2), Fraction(9, 16)),
            ((Fraction(0), Fraction(1), Fraction(1), Fraction(-1)), Fraction(1), Fraction(1)),
            ((Fraction(0), Fraction(1), Fraction(1), Fraction(-1)), Fraction(3, 2), Fraction(1)),
            ((Fraction(1, 4), Fraction(0), Fraction(0), Fraction(2)), Fraction(1), Fraction(3, 4)),
        )

        for coefficients, gamma_u, expected in cases:
            with self.subTest(coefficients=coefficients, gamma_u=gamma_u):
                self.assertEqual(
                    exact_bilinear_maximum(coefficients, gamma_u),
                    expected,
                )

    def test_production_certificates_enclose_the_exact_maximum(self):
        # Risk polynomials are probabilities, so the cases here keep every
        # coefficient nonnegative; a negative constant would imply a
        # negative risk and is rejected by the certificate type.
        cases = (
            (Fraction(0), Fraction(0), Fraction(0), Fraction(1)),
            (Fraction(1, 4), Fraction(0), Fraction(0), Fraction(2)),
            (Fraction(0), Fraction(1), Fraction(1), Fraction(0)),
            (Fraction(0), Fraction(1), Fraction(0), Fraction(0)),
            (Fraction(1, 2), Fraction(0), Fraction(0), Fraction(0)),
        )
        budgets = (
            Fraction(0),
            Fraction(1, 4),
            Fraction(1, 2),
            Fraction(1),
            Fraction(3, 2),
            Fraction(2),
        )

        for coefficients in cases:
            for gamma_u in budgets:
                polynomial = make_polynomial(coefficients, gamma_u)
                expected = exact_bilinear_maximum(coefficients, gamma_u)
                certificate = maximize_robust_risk(
                    polynomial,
                    Fraction(1, 1000),
                    max_coordinates=2,
                )
                verify_robust_risk_certificate(polynomial, certificate)

                with self.subTest(
                    coefficients=coefficients,
                    gamma_u=gamma_u,
                ):
                    self.assertLessEqual(certificate.lower_bound, expected)
                    self.assertLessEqual(expected, certificate.upper_bound)
                    if certificate.is_epsilon_optimal:
                        self.assertLessEqual(
                            certificate.optimality_gap,
                            certificate.absolute_tolerance,
                        )


if __name__ == "__main__":
    unittest.main()

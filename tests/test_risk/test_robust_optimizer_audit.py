"""Independent exact references for low-dimensional robust optimization."""

from __future__ import annotations

from fractions import Fraction
import random
import unittest

from rbco.risk.robust_certificate import verify_robust_risk_certificate
from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.risk.robust_optimizer import maximize_robust_risk
from rbco.uncertainty.types import EdgeTimeCoordinate


def _bilinear_value(
    coefficients: tuple[Fraction, Fraction, Fraction, Fraction],
    x: Fraction,
    y: Fraction,
) -> Fraction:
    constant, x_term, y_term, cross_term = coefficients
    return (
        constant
        + x_term * x
        + y_term * y
        + cross_term * x * y
    )


def _exact_bilinear_maximum(
    coefficients: tuple[Fraction, Fraction, Fraction, Fraction],
    gamma_u: Fraction,
) -> Fraction:
    """Enumerate vertices and stationary points of every polygon edge."""

    points: set[tuple[Fraction, Fraction]] = set()

    def add_if_feasible(x: Fraction, y: Fraction) -> None:
        if 0 <= x <= 1 and 0 <= y <= 1 and x + y <= gamma_u:
            points.add((x, y))

    for x in (Fraction(0), Fraction(1)):
        upper_y = min(Fraction(1), gamma_u - x)
        if upper_y >= 0:
            add_if_feasible(x, Fraction(0))
            add_if_feasible(x, upper_y)

    for y in (Fraction(0), Fraction(1)):
        upper_x = min(Fraction(1), gamma_u - y)
        if upper_x >= 0:
            add_if_feasible(Fraction(0), y)
            add_if_feasible(upper_x, y)

    lower_x = max(Fraction(0), gamma_u - 1)
    upper_x = min(Fraction(1), gamma_u)
    if lower_x <= upper_x:
        add_if_feasible(lower_x, gamma_u - lower_x)
        add_if_feasible(upper_x, gamma_u - upper_x)

        _, x_term, y_term, cross_term = coefficients
        if cross_term:
            stationary_x = (
                x_term - y_term + cross_term * gamma_u
            ) / (2 * cross_term)
            if lower_x <= stationary_x <= upper_x:
                add_if_feasible(stationary_x, gamma_u - stationary_x)

    _, x_term, y_term, cross_term = coefficients
    if cross_term:
        stationary_x = -y_term / cross_term
        stationary_y = -x_term / cross_term
        add_if_feasible(stationary_x, stationary_y)

    if not points:
        raise AssertionError("The uncertainty polygon must be nonempty.")

    return max(
        _bilinear_value(coefficients, x, y)
        for x, y in points
    )


def _affine_deviation_coefficients(
    probability_coefficients: tuple[
        Fraction,
        Fraction,
        Fraction,
        Fraction,
    ],
    nominal: tuple[Fraction, Fraction],
    upper: tuple[Fraction, Fraction],
) -> tuple[Fraction, Fraction, Fraction, Fraction]:
    """Substitute two affine probability maps by direct expansion."""

    constant, x_term, y_term, cross_term = probability_coefficients
    nominal_x, nominal_y = nominal
    width_x = upper[0] - nominal_x
    width_y = upper[1] - nominal_y
    return (
        constant
        + x_term * nominal_x
        + y_term * nominal_y
        + cross_term * nominal_x * nominal_y,
        (x_term + cross_term * nominal_y) * width_x,
        (y_term + cross_term * nominal_x) * width_y,
        cross_term * width_x * width_y,
    )


def _mobius_coefficients(
    truth_table: tuple[Fraction, ...],
    coordinate_count: int,
) -> tuple[Fraction, ...]:
    coefficients = list(truth_table)
    for coordinate_index in range(coordinate_count):
        bit = 1 << coordinate_index
        for mask in range(1 << coordinate_count):
            if mask & bit:
                coefficients[mask] -= coefficients[mask ^ bit]
    return tuple(coefficients)


class TestRobustOptimizerIndependentReference(unittest.TestCase):
    def test_two_coordinate_certificates_enclose_exact_analytical_maxima(self):
        rng = random.Random(4342026)
        coordinates = (
            EdgeTimeCoordinate("edge-x", 0),
            EdgeTimeCoordinate("edge-y", 1),
        )
        events = (
            (Fraction(0), Fraction(0), Fraction(0), Fraction(0)),
            (Fraction(0), Fraction(1), Fraction(0), Fraction(0)),
            (Fraction(0), Fraction(0), Fraction(1), Fraction(0)),
            (Fraction(0), Fraction(1), Fraction(1), Fraction(-1)),
            (Fraction(0), Fraction(0), Fraction(0), Fraction(1)),
            (Fraction(1), Fraction(0), Fraction(0), Fraction(0)),
        )
        budgets = (
            Fraction(0),
            Fraction(1, 4),
            Fraction(1, 2),
            Fraction(1),
            Fraction(3, 2),
            Fraction(2),
        )

        for event_index, probability_coefficients in enumerate(events):
            for budget_index, gamma_u in enumerate(budgets):
                with self.subTest(event=event_index, gamma_u=gamma_u):
                    nominal = (
                        Fraction(rng.randrange(0, 4), 8),
                        Fraction(rng.randrange(0, 4), 8),
                    )
                    upper = (
                        nominal[0]
                        + Fraction(
                            rng.randrange(0, 9 - int(nominal[0] * 8)),
                            8,
                        ),
                        nominal[1]
                        + Fraction(
                            rng.randrange(0, 9 - int(nominal[1] * 8)),
                            8,
                        ),
                    )
                    deviation_coefficients = _affine_deviation_coefficients(
                        probability_coefficients,
                        nominal,
                        upper,
                    )
                    polynomial = RobustRiskPolynomial(
                        coordinates=coordinates,
                        probability_coefficients=probability_coefficients,
                        deviation_coefficients=deviation_coefficients,
                        gamma_u=gamma_u,
                    )
                    expected = _exact_bilinear_maximum(
                        deviation_coefficients,
                        gamma_u,
                    )
                    tolerance = Fraction(1, 1000)
                    max_nodes = (
                        1
                        if (event_index + budget_index) % 7 == 0
                        else 4096
                    )

                    certificate = maximize_robust_risk(
                        polynomial,
                        tolerance,
                        max_nodes=max_nodes,
                        max_coordinates=2,
                    )
                    verify_robust_risk_certificate(
                        polynomial,
                        certificate,
                    )

                    self.assertLessEqual(certificate.lower_bound, expected)
                    self.assertLessEqual(expected, certificate.upper_bound)
                    if certificate.status == "epsilon_optimal":
                        self.assertLessEqual(
                            certificate.optimality_gap,
                            tolerance,
                        )
                    elif certificate.status == "exact_optimum":
                        self.assertEqual(certificate.optimality_gap, 0)
                    else:
                        self.assertGreater(
                            certificate.optimality_gap,
                            tolerance,
                        )

    def test_one_coordinate_reference_is_an_endpoint_maximum(self):
        coordinate = EdgeTimeCoordinate("edge", 0)
        cases = (
            (Fraction(0), Fraction(1), Fraction(0)),
            (Fraction(1, 4), Fraction(3, 4), Fraction(1, 2)),
            (Fraction(1, 2), Fraction(1, 2), Fraction(1)),
            (Fraction(1), Fraction(1), Fraction(1, 3)),
        )

        for nominal, upper, gamma_u in cases:
            with self.subTest(nominal=nominal, upper=upper, gamma=gamma_u):
                width = upper - nominal
                polynomial = RobustRiskPolynomial(
                    coordinates=(coordinate,),
                    probability_coefficients=(
                        Fraction(0),
                        Fraction(1),
                    ),
                    deviation_coefficients=(nominal, width),
                    gamma_u=gamma_u,
                )
                endpoint = min(Fraction(1), gamma_u)
                expected = max(nominal, nominal + width * endpoint)
                certificate = maximize_robust_risk(
                    polynomial,
                    Fraction(1, 1000),
                    max_coordinates=1,
                )
                verify_robust_risk_certificate(polynomial, certificate)
                self.assertLessEqual(certificate.lower_bound, expected)
                self.assertLessEqual(expected, certificate.upper_bound)

    def test_deterministic_resource_limit_certificates_always_verify(self):
        rng = random.Random(20261203)
        coordinates = tuple(
            EdgeTimeCoordinate(f"edge-{index}", index % 2)
            for index in range(3)
        )
        budgets = (
            Fraction(0),
            Fraction(1, 2),
            Fraction(1),
            Fraction(3, 2),
            Fraction(3),
        )

        for case in range(12):
            terms = tuple(
                rng.sample(range(1, 8), rng.randrange(1, 5))
            )
            truth_table = tuple(
                Fraction(
                    int(
                        any(
                            mask & term == term
                            for term in terms
                        )
                    )
                )
                for mask in range(1 << len(coordinates))
            )
            coefficients = _mobius_coefficients(
                truth_table,
                len(coordinates),
            )
            gamma_u = budgets[case % len(budgets)]
            polynomial = RobustRiskPolynomial(
                coordinates,
                coefficients,
                coefficients,
                gamma_u,
            )

            for max_nodes in (1, 5, 20, 80):
                for tolerance in (Fraction(1, 100), Fraction(1, 1000)):
                    with self.subTest(
                        case=case,
                        max_nodes=max_nodes,
                        tolerance=tolerance,
                    ):
                        certificate = maximize_robust_risk(
                            polynomial,
                            tolerance,
                            max_nodes=max_nodes,
                            max_coordinates=3,
                        )
                        verify_robust_risk_certificate(
                            polynomial,
                            certificate,
                        )


if __name__ == "__main__":
    unittest.main()

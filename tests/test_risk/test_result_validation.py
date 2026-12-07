"""Tests for the independent optimizer-result validation layer."""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
import unittest

from rbco.risk.result_validation import (
    independent_multilinear_value,
    validate_optimizer_result,
)
from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.risk.robust_optimizer import maximize_robust_risk
from rbco.uncertainty.types import EdgeTimeCoordinate


def subdividing_polynomial() -> RobustRiskPolynomial:
    """f(x, y) = x*y on {x + y <= 1/2}; the maximum is 1/4 at (1/2, 1/2)."""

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


class TestIndependentEvaluation(unittest.TestCase):
    def test_matches_known_values(self):
        coefficients = (
            Fraction(2),
            Fraction(3),
            Fraction(5),
            Fraction(7),
        )
        self.assertEqual(
            independent_multilinear_value(
                coefficients,
                (Fraction(1, 2), Fraction(1, 3)),
            ),
            Fraction(2)
            + Fraction(3, 2)
            + Fraction(5, 3)
            + Fraction(7, 6),
        )

    def test_zero_polynomial(self):
        self.assertEqual(
            independent_multilinear_value(
                (Fraction(0), Fraction(0)),
                (Fraction(1), Fraction(1)),
            ),
            Fraction(0),
        )


class TestOptimizerResultValidation(unittest.TestCase):
    def setUp(self) -> None:
        self.polynomial = subdividing_polynomial()
        self.certificate = maximize_robust_risk(
            self.polynomial,
            Fraction(1, 1000),
        )

    def test_optimal_result_is_valid(self):
        report = validate_optimizer_result(
            self.polynomial,
            self.certificate,
        )
        self.assertTrue(report.is_valid, report.problems)
        self.assertEqual(
            report.witness_risk,
            self.certificate.lower_bound,
        )

    def test_resource_limited_result_is_valid(self):
        certificate = maximize_robust_risk(
            self.polynomial,
            Fraction(1, 1000),
            max_nodes=1,
        )
        self.assertEqual(certificate.status, "resource_limit")
        report = validate_optimizer_result(self.polynomial, certificate)
        self.assertTrue(report.is_valid, report.problems)

    def test_forged_witness_is_detected(self):
        forged = replace(
            self.certificate,
            witness_deviations=(Fraction(0), Fraction(0)),
        )
        report = validate_optimizer_result(self.polynomial, forged)
        self.assertFalse(report.is_valid)
        self.assertTrue(
            any("witness risk" in problem for problem in report.problems),
            report.problems,
        )

    def test_witness_outside_budget_is_detected(self):
        forged = replace(
            self.certificate,
            witness_deviations=(Fraction(1), Fraction(1)),
        )
        report = validate_optimizer_result(self.polynomial, forged)
        self.assertTrue(
            any("global budget" in problem for problem in report.problems),
            report.problems,
        )

    def test_forged_lower_bound_is_detected(self):
        forged = replace(
            self.certificate,
            lower_bound=self.certificate.lower_bound - Fraction(1, 100),
        )
        report = validate_optimizer_result(self.polynomial, forged)
        self.assertFalse(report.is_valid)
        self.assertTrue(
            any(
                "lower bound" in problem
                for problem in report.problems
            ),
            report.problems,
        )

    def test_inflated_upper_bound_is_detected(self):
        forged = replace(
            self.certificate,
            upper_bound=Fraction(10),
        )
        report = validate_optimizer_result(self.polynomial, forged)
        self.assertTrue(
            any(
                "trivial global coefficient bound" in problem
                for problem in report.problems
            ),
            report.problems,
        )

    def test_understated_upper_bound_is_detected(self):
        # f(d) = d on {d <= 1} has exact optimum 1 at d = 1. An upper bound
        # below that must be caught by the feasible-sample check.
        polynomial = RobustRiskPolynomial(
            coordinates=(EdgeTimeCoordinate("edge", 0),),
            probability_coefficients=(Fraction(0), Fraction(1)),
            deviation_coefficients=(Fraction(0), Fraction(1)),
            gamma_u=Fraction(1),
        )
        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 1000),
        )
        forged = replace(
            certificate,
            lower_bound=Fraction(0),
            upper_bound=Fraction(0),
            witness_deviations=(Fraction(0),),
        )
        report = validate_optimizer_result(polynomial, forged)
        self.assertTrue(
            any(
                "below a feasible sample" in problem
                for problem in report.problems
            ),
            report.problems,
        )

    def test_mislabelled_status_is_detected(self):
        resource_limited = maximize_robust_risk(
            self.polynomial,
            Fraction(1, 1000),
            max_nodes=1,
        )
        forged = replace(
            resource_limited,
            status="epsilon_optimal",
            termination_reason="gap_tolerance",
        )
        report = validate_optimizer_result(self.polynomial, forged)
        self.assertTrue(
            any(
                "not implied by the certified gap" in problem
                for problem in report.problems
            ),
            report.problems,
        )

    def test_wrong_domain_and_digest_are_detected(self):
        other = RobustRiskPolynomial(
            coordinates=(
                EdgeTimeCoordinate("edge-x", 0),
                EdgeTimeCoordinate("edge-y", 1),
            ),
            probability_coefficients=self.polynomial.probability_coefficients,
            deviation_coefficients=self.polynomial.deviation_coefficients,
            gamma_u=self.polynomial.gamma_u,
        )
        report = validate_optimizer_result(other, self.certificate)
        self.assertTrue(
            any(
                "coordinate order" in problem
                for problem in report.problems
            ),
            report.problems,
        )
        self.assertTrue(
            any(
                "digest" in problem
                for problem in report.problems
            ),
            report.problems,
        )

    def test_wrong_argument_types_raise(self):
        with self.assertRaises(TypeError):
            validate_optimizer_result("not a polynomial", self.certificate)
        with self.assertRaises(TypeError):
            validate_optimizer_result(self.polynomial, object())


if __name__ == "__main__":
    unittest.main()

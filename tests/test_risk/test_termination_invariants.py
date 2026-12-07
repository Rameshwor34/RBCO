"""Termination-status invariants for certified robust-risk optimization.

A resource-limited search may not be labelled epsilon-optimal, and an
exact optimum may not be reported with a nonzero gap. These tests pin the
single definition of the termination semantics and check that the
optimizer, its verifier, and the independent result validator agree.
"""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
import random
import unittest

from rbco.risk.result_validation import validate_optimizer_result
from rbco.risk.robust_certificate import verify_robust_risk_certificate
from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.risk.robust_optimizer import (
    maximize_robust_risk,
    resolve_termination_status,
)
from rbco.uncertainty.types import EdgeTimeCoordinate


class TestResolveTerminationStatus(unittest.TestCase):
    def test_equal_bounds_mean_exact_optimum(self):
        self.assertEqual(
            resolve_termination_status(
                Fraction(1, 2),
                Fraction(1, 2),
                Fraction(1, 1000),
            ),
            ("exact_optimum", "bounds_equal"),
        )

    def test_gap_within_tolerance_means_epsilon_optimal(self):
        self.assertEqual(
            resolve_termination_status(
                Fraction(1, 2),
                Fraction(1, 2) + Fraction(1, 1000),
                Fraction(1, 1000),
            ),
            ("epsilon_optimal", "gap_tolerance"),
        )

    def test_gap_beyond_tolerance_means_resource_limit(self):
        self.assertEqual(
            resolve_termination_status(
                Fraction(0),
                Fraction(1, 2),
                Fraction(1, 1000),
            ),
            ("resource_limit", "max_nodes"),
        )

    def test_zero_gap_with_zero_lower_bound(self):
        self.assertEqual(
            resolve_termination_status(
                Fraction(0),
                Fraction(0),
                Fraction(1),
            ),
            ("exact_optimum", "bounds_equal"),
        )

    def test_negative_gap_and_nonpositive_tolerance_are_rejected(self):
        with self.assertRaises(ValueError):
            resolve_termination_status(
                Fraction(1),
                Fraction(0),
                Fraction(1, 1000),
            )
        with self.assertRaises(ValueError):
            resolve_termination_status(
                Fraction(0),
                Fraction(0),
                Fraction(0),
            )
        with self.assertRaises(TypeError):
            resolve_termination_status(0.0, Fraction(0), Fraction(1))


def event_polynomial(
    coordinate_count: int,
    gamma_u: Fraction,
    seed: int,
) -> RobustRiskPolynomial:
    """Deterministic monotone Boolean event polynomial."""

    rng = random.Random(seed)
    terms = tuple(rng.sample(range(1, 1 << coordinate_count), 3))
    truth_table = tuple(
        Fraction(
            int(any(mask & term == term for term in terms))
        )
        for mask in range(1 << coordinate_count)
    )
    coefficients = list(truth_table)

    for index in range(coordinate_count):
        bit = 1 << index

        for mask in range(1 << coordinate_count):
            if mask & bit:
                coefficients[mask] -= coefficients[mask ^ bit]

    coordinates = tuple(
        EdgeTimeCoordinate(f"edge-{index}", index % 2)
        for index in range(coordinate_count)
    )
    return RobustRiskPolynomial(
        coordinates=coordinates,
        probability_coefficients=tuple(coefficients),
        deviation_coefficients=tuple(coefficients),
        gamma_u=gamma_u,
    )


class TestTerminationInvariants(unittest.TestCase):
    def test_status_always_follows_the_certified_gap(self):
        cases = (
            (2, Fraction(1), 11),
            (2, Fraction(1, 2), 12),
            (3, Fraction(1), 13),
            (3, Fraction(3, 2), 14),
        )
        node_limits = (1, 2, 3, 5, 9, 17, 64)
        tolerances = (Fraction(1, 100), Fraction(1, 10), Fraction(1, 2))

        for coordinate_count, gamma_u, seed in cases:
            polynomial = event_polynomial(
                coordinate_count,
                gamma_u,
                seed,
            )

            for max_nodes in node_limits:
                for tolerance in tolerances:
                    with self.subTest(
                        n=coordinate_count,
                        gamma=gamma_u,
                        max_nodes=max_nodes,
                        tolerance=tolerance,
                    ):
                        certificate = maximize_robust_risk(
                            polynomial,
                            tolerance,
                            max_nodes=max_nodes,
                            max_coordinates=coordinate_count,
                        )
                        expected = resolve_termination_status(
                            certificate.lower_bound,
                            certificate.upper_bound,
                            certificate.absolute_tolerance,
                        )
                        self.assertEqual(
                            (
                                certificate.status,
                                certificate.termination_reason,
                            ),
                            expected,
                        )
                        verify_robust_risk_certificate(
                            polynomial,
                            certificate,
                        )
                        report = validate_optimizer_result(
                            polynomial,
                            certificate,
                        )
                        self.assertTrue(report.is_valid, report.problems)

                        if certificate.status == "exact_optimum":
                            self.assertEqual(
                                certificate.optimality_gap,
                                0,
                            )
                        elif certificate.status == "epsilon_optimal":
                            self.assertGreater(
                                certificate.optimality_gap,
                                0,
                            )
                            self.assertLessEqual(
                                certificate.optimality_gap,
                                certificate.absolute_tolerance,
                            )
                        else:
                            self.assertGreater(
                                certificate.optimality_gap,
                                certificate.absolute_tolerance,
                            )

    def test_resource_limited_result_cannot_be_relabelled(self):
        polynomial = event_polynomial(3, Fraction(1), 21)
        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 1000),
            max_nodes=1,
            max_coordinates=3,
        )
        self.assertEqual(certificate.status, "resource_limit")

        forged = replace(
            certificate,
            status="epsilon_optimal",
            termination_reason="gap_tolerance",
        )

        with self.assertRaises(ValueError):
            verify_robust_risk_certificate(polynomial, forged)

        report = validate_optimizer_result(polynomial, forged)
        self.assertFalse(report.is_valid)

    def test_exact_optimum_cannot_report_a_gap(self):
        polynomial = event_polynomial(2, Fraction(1), 31)
        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 1000),
        )

        if certificate.status != "exact_optimum":
            self.skipTest("this instance closed with a nonzero gap")

        forged = replace(
            certificate,
            upper_bound=certificate.lower_bound + Fraction(1, 100),
        )

        with self.assertRaises(ValueError):
            verify_robust_risk_certificate(polynomial, forged)


if __name__ == "__main__":
    unittest.main()

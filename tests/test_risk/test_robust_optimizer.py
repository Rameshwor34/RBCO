from dataclasses import replace
from fractions import Fraction
import unittest
from unittest.mock import patch

from rbco.risk.robust_optimizer import maximize_robust_risk
from rbco.risk.robust_certificate import (
    BernsteinPartitionNode,
    RobustRiskOptimizationCertificate,
    verify_robust_risk_certificate,
)
from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.uncertainty.types import EdgeTimeCoordinate


FIRST = EdgeTimeCoordinate("first", 0)
SECOND = EdgeTimeCoordinate("second", 0)


def make_polynomial(
    coefficients: tuple[Fraction, ...],
    *,
    coordinates: tuple[EdgeTimeCoordinate, ...] = (FIRST, SECOND),
    gamma_u: Fraction = Fraction(1),
) -> RobustRiskPolynomial:
    return RobustRiskPolynomial(
        coordinates=coordinates,
        probability_coefficients=coefficients,
        deviation_coefficients=coefficients,
        gamma_u=gamma_u,
    )


class TestRobustRiskOptimizer(unittest.TestCase):
    def test_coordinate_ceiling_returns_a_checkable_resource_certificate(self):
        coordinates = tuple(
            EdgeTimeCoordinate(f"edge-{index}", 0)
            for index in range(9)
        )
        coefficients = [Fraction(0)] * (1 << len(coordinates))
        coefficients[-1] = Fraction(1)
        polynomial = RobustRiskPolynomial(
            coordinates=coordinates,
            probability_coefficients=tuple(coefficients),
            deviation_coefficients=tuple(coefficients),
            gamma_u=Fraction(1),
        )

        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 100),
            max_coordinates=8,
        )

        self.assertEqual(certificate.status, "resource_limit")
        self.assertEqual(certificate.termination_reason, "max_coordinates")
        self.assertEqual(certificate.lower_bound, Fraction(0))
        self.assertEqual(certificate.upper_bound, Fraction(1))
        self.assertEqual(certificate.resource_limited_boxes, 1)
        verify_robust_risk_certificate(polynomial, certificate)

    def test_chain_interior_maximum_has_epsilon_certificate(self):
        polynomial = make_polynomial(
            (Fraction(0), Fraction(0), Fraction(0), Fraction(1))
        )
        tolerance = Fraction(1, 1000)

        certificate = maximize_robust_risk(
            polynomial,
            tolerance,
            max_nodes=20_000,
        )

        self.assertIsInstance(
            certificate,
            RobustRiskOptimizationCertificate,
        )
        self.assertEqual(certificate.status, "epsilon_optimal")
        self.assertTrue(certificate.is_epsilon_optimal)
        self.assertEqual(
            certificate.lower_bound,
            Fraction(1, 4),
        )
        self.assertEqual(
            certificate.witness_deviations,
            (Fraction(1, 2), Fraction(1, 2)),
        )
        self.assertGreaterEqual(
            certificate.upper_bound,
            Fraction(1, 4),
        )
        self.assertLessEqual(certificate.optimality_gap, tolerance)
        self.assertEqual(
            sum(certificate.witness_deviations, Fraction(0)),
            Fraction(1),
        )
        verify_robust_risk_certificate(polynomial, certificate)

    def test_one_coordinate_maximum_is_certified(self):
        coordinate = EdgeTimeCoordinate("edge", 0)
        polynomial = make_polynomial(
            (Fraction(0), Fraction(1)),
            coordinates=(coordinate,),
            gamma_u=Fraction(1, 2),
        )

        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 1000),
        )

        self.assertEqual(certificate.lower_bound, Fraction(1, 2))
        self.assertGreaterEqual(
            certificate.upper_bound,
            Fraction(1, 2),
        )
        self.assertLessEqual(
            certificate.optimality_gap,
            Fraction(1, 1000),
        )
        self.assertEqual(certificate.status, "epsilon_optimal")
        verify_robust_risk_certificate(polynomial, certificate)

    def test_constant_polynomial_is_exact_without_subdivision(self):
        polynomial = make_polynomial(
            (Fraction(3, 5),),
            coordinates=(),
            gamma_u=Fraction(0),
        )

        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 100),
        )

        self.assertEqual(certificate.lower_bound, Fraction(3, 5))
        self.assertEqual(certificate.upper_bound, Fraction(3, 5))
        self.assertEqual(certificate.status, "exact_optimum")
        self.assertTrue(certificate.is_exact_optimum)
        self.assertEqual(certificate.explored_boxes, 1)
        self.assertEqual(certificate.subdivisions, 0)
        verify_robust_risk_certificate(polynomial, certificate)

    def test_zero_budget_has_certified_nominal_value(self):
        coordinate = EdgeTimeCoordinate("edge", 0)
        polynomial = make_polynomial(
            (Fraction(0), Fraction(1)),
            coordinates=(coordinate,),
            gamma_u=Fraction(0),
        )

        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 1000),
        )

        self.assertEqual(certificate.lower_bound, Fraction(0))
        self.assertLessEqual(certificate.upper_bound, Fraction(1, 1000))
        self.assertGreaterEqual(
            certificate.lower_bound,
            Fraction(0),
        )
        self.assertEqual(certificate.status, "epsilon_optimal")
        verify_robust_risk_certificate(polynomial, certificate)

    def test_full_budget_reaches_upper_probability_boundary(self):
        polynomial = make_polynomial(
            (Fraction(0), Fraction(1), Fraction(1), Fraction(-1)),
            gamma_u=Fraction(2),
        )

        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 1000),
        )

        self.assertEqual(certificate.lower_bound, Fraction(1))
        self.assertEqual(certificate.upper_bound, Fraction(1))
        self.assertTrue(certificate.is_exact_optimum)
        self.assertEqual(
            certificate.witness_deviations,
            (Fraction(1), Fraction(1)),
        )
        verify_robust_risk_certificate(polynomial, certificate)

    def test_parallel_edge_objective_has_multiple_boundary_optima(self):
        polynomial = make_polynomial(
            (Fraction(0), Fraction(1), Fraction(1), Fraction(-1)),
            gamma_u=Fraction(1, 2),
        )

        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 1000),
        )

        self.assertEqual(certificate.lower_bound, Fraction(1, 2))
        self.assertLessEqual(certificate.optimality_gap, Fraction(1, 1000))
        self.assertGreaterEqual(
            certificate.upper_bound,
            Fraction(1, 2),
        )
        self.assertIn(
            certificate.witness_deviations,
            (
                (Fraction(1, 2), Fraction(0)),
                (Fraction(0), Fraction(1, 2)),
            ),
        )
        verify_robust_risk_certificate(polynomial, certificate)

    def test_zero_width_dimension_is_exactly_constant(self):
        polynomial = make_polynomial(
            (Fraction(1, 4), Fraction(0)),
            coordinates=(FIRST,),
            gamma_u=Fraction(1),
        )

        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 1000),
        )

        self.assertEqual(certificate.lower_bound, Fraction(1, 4))
        self.assertEqual(certificate.upper_bound, Fraction(1, 4))
        self.assertTrue(certificate.is_exact_optimum)
        verify_robust_risk_certificate(polynomial, certificate)

    def test_large_rational_constant_is_preserved(self):
        value = Fraction(10**30 + 1, 10**30 + 3)
        polynomial = make_polynomial(
            (value,),
            coordinates=(),
            gamma_u=Fraction(0),
        )

        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 10**40),
        )

        self.assertEqual(certificate.lower_bound, value)
        self.assertEqual(certificate.upper_bound, value)
        self.assertTrue(certificate.is_exact_optimum)
        verify_robust_risk_certificate(polynomial, certificate)

    def test_node_limit_returns_valid_nonoptimal_certificate(self):
        polynomial = make_polynomial(
            (Fraction(0), Fraction(0), Fraction(0), Fraction(1))
        )

        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 1000),
            max_nodes=1,
        )

        self.assertEqual(certificate.status, "resource_limit")
        self.assertEqual(certificate.lower_bound, Fraction(0))
        self.assertEqual(certificate.upper_bound, Fraction(1))
        verify_robust_risk_certificate(polynomial, certificate)

    def test_verifier_rejects_forged_local_upper_bound(self):
        polynomial = make_polynomial(
            (Fraction(0), Fraction(0), Fraction(0), Fraction(1))
        )
        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 1000),
            max_nodes=1,
        )
        forged_root = replace(certificate.root, upper_bound=Fraction(0))
        forged = replace(certificate, root=forged_root)

        with self.assertRaisesRegex(ValueError, "upper bound"):
            verify_robust_risk_certificate(polynomial, forged)

    def test_verifier_rejects_certificate_for_another_polynomial(self):
        polynomial = make_polynomial(
            (Fraction(0), Fraction(0), Fraction(0), Fraction(1))
        )
        different_polynomial = make_polynomial(
            (Fraction(1), Fraction(0), Fraction(0), Fraction(1))
        )
        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 100),
        )

        with self.assertRaisesRegex(ValueError, "identity"):
            verify_robust_risk_certificate(
                different_polynomial,
                certificate,
            )

    def test_verifier_rejects_a_feasible_box_marked_infeasible(self):
        polynomial = make_polynomial(
            (Fraction(0), Fraction(0), Fraction(0), Fraction(1))
        )
        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 1000),
        )
        self.assertIsNotNone(certificate.root.children)
        right = certificate.root.children[1]
        false_prune = BernsteinPartitionNode(
            split_coordinate_index=None,
            split_value=None,
            children=None,
            leaf_kind="infeasible",
            upper_bound=None,
        )
        forged_root = replace(
            certificate.root,
            children=(false_prune, right),
        )
        forged = replace(certificate, root=forged_root)

        with self.assertRaisesRegex(ValueError, "feasible box"):
            verify_robust_risk_certificate(polynomial, forged)

    def test_verifier_rejects_resource_status_when_gap_is_met(self):
        coordinate = EdgeTimeCoordinate("edge", 0)
        polynomial = make_polynomial(
            (Fraction(0), Fraction(1)),
            coordinates=(coordinate,),
            gamma_u=Fraction(1, 2),
        )
        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 1000),
        )
        forged = replace(
            certificate,
            status="resource_limit",
            termination_reason="max_nodes",
        )

        with self.assertRaisesRegex(ValueError, "inconsistent"):
            verify_robust_risk_certificate(polynomial, forged)

    def test_verifier_does_not_call_search_bernstein_bound_routine(self):
        polynomial = make_polynomial(
            (Fraction(0), Fraction(0), Fraction(0), Fraction(1))
        )
        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 1000),
            max_nodes=20_000,
        )

        with patch(
            "rbco.risk.bernstein.bernstein_box_bounds",
            side_effect=AssertionError("search bound routine was called"),
        ):
            verify_robust_risk_certificate(polynomial, certificate)

    def test_deep_partition_freezing_is_iterative(self):
        coordinate = EdgeTimeCoordinate("edge", 0)
        polynomial = make_polynomial(
            (Fraction(0), Fraction(1)),
            coordinates=(coordinate,),
            gamma_u=Fraction(1, 2),
        )

        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 1 << 2000),
            max_nodes=4096,
            max_coordinates=1,
        )

        stack = [(certificate.root, 0)]
        maximum_depth = 0
        while stack:
            node, depth = stack.pop()
            maximum_depth = max(maximum_depth, depth)
            if node.children is not None:
                stack.extend((child, depth + 1) for child in node.children)

        self.assertGreater(maximum_depth, 1000)
        self.assertEqual(certificate.status, "epsilon_optimal")
        self.assertEqual(
            certificate.optimality_gap,
            Fraction(1, 1 << 2000),
        )
        verify_robust_risk_certificate(polynomial, certificate)

        pending = [certificate.root]
        while pending:
            node = pending.pop()
            if node.children is None and node.upper_bound is not None:
                object.__setattr__(
                    node,
                    "upper_bound",
                    node.upper_bound + 1,
                )
                break
            if node.children is not None:
                pending.extend(node.children)
        else:
            self.fail("Deep certificate did not contain a bounded leaf.")

        with self.assertRaisesRegex(ValueError, "corner upper bound"):
            verify_robust_risk_certificate(polynomial, certificate)

    def test_invalid_tolerance_and_limits_are_rejected(self):
        polynomial = make_polynomial(
            (Fraction(0), Fraction(0), Fraction(0), Fraction(1))
        )

        with self.assertRaises(TypeError):
            maximize_robust_risk(polynomial, True)

        with self.assertRaises(ValueError):
            maximize_robust_risk(polynomial, Fraction(0))

        with self.assertRaises(ValueError):
            maximize_robust_risk(
                polynomial,
                Fraction(1, 10),
                max_nodes=0,
            )

        limited = maximize_robust_risk(
            polynomial,
            Fraction(1, 10),
            max_coordinates=1,
        )
        self.assertEqual(limited.status, "resource_limit")
        self.assertEqual(limited.termination_reason, "max_coordinates")
        verify_robust_risk_certificate(polynomial, limited)


if __name__ == "__main__":
    unittest.main()

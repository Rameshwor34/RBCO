"""Adversarial certificate mutation and independent coverage audit tests."""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
import unittest

from rbco.risk.robust_certificate import (
    BernsteinPartitionNode,
    CertificateVerificationLimitError,
    RobustRiskOptimizationCertificate,
    verify_robust_risk_certificate,
)
from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.risk.robust_optimizer import maximize_robust_risk
from rbco.uncertainty.types import EdgeTimeCoordinate


C0 = EdgeTimeCoordinate("e0", 0)
C1 = EdgeTimeCoordinate("e1", 1)


def _chain_poly(gamma_u: Fraction = Fraction(1)) -> RobustRiskPolynomial:
    coeffs = (Fraction(0), Fraction(0), Fraction(0), Fraction(1))
    return RobustRiskPolynomial((C0, C1), coeffs, coeffs, gamma_u)


def _exact_poly() -> RobustRiskPolynomial:
    coeffs = (Fraction(0), Fraction(1), Fraction(1), Fraction(-1))
    return RobustRiskPolynomial((C0, C1), coeffs, coeffs, Fraction(2))


def _independent_collect_leaf_boxes(
    node: BernsteinPartitionNode,
    lower: tuple[Fraction, ...],
    upper: tuple[Fraction, ...],
) -> list[tuple[tuple[Fraction, ...], tuple[Fraction, ...], str | None]]:
    """Independently reconstruct all leaf boxes from the root."""
    if node.split_coordinate_index is None:
        return [(lower, upper, node.leaf_kind)]
    idx = node.split_coordinate_index
    sv = node.split_value
    assert sv is not None and node.children is not None
    left_upper = list(upper)
    left_upper[idx] = sv
    right_lower = list(lower)
    right_lower[idx] = sv
    return _independent_collect_leaf_boxes(
        node.children[0], lower, tuple(left_upper)
    ) + _independent_collect_leaf_boxes(
        node.children[1], tuple(right_lower), upper
    )


class TestCertificateAdversarialAudit(unittest.TestCase):
    def test_independent_partition_coverage_and_hypervolume_sum(self):
        poly = _chain_poly()
        cert = maximize_robust_risk(poly, Fraction(1, 1000))
        verify_robust_risk_certificate(poly, cert)

        n = len(poly.coordinates)
        leaves = _independent_collect_leaf_boxes(
            cert.root,
            (Fraction(0),) * n,
            (Fraction(1),) * n,
        )
        total_volume = Fraction(0)
        for lower, upper, kind in leaves:
            vol = Fraction(1)
            for l_val, u_val in zip(lower, upper):
                self.assertLess(l_val, u_val)
                vol *= u_val - l_val
            total_volume += vol
            if kind == "infeasible":
                self.assertGreater(sum(lower, Fraction(0)), poly.gamma_u)
            else:
                self.assertLessEqual(sum(lower, Fraction(0)), poly.gamma_u)
        self.assertEqual(total_volume, Fraction(1))

    def test_rejects_modified_bounds_and_metadata(self):
        poly = _chain_poly()
        cert = maximize_robust_risk(poly, Fraction(1, 100))
        verify_robust_risk_certificate(poly, cert)

        # Modified lower_bound
        with self.assertRaises(ValueError):
            verify_robust_risk_certificate(
                poly, replace(cert, lower_bound=Fraction(1, 8))
            )
        # Modified upper_bound
        with self.assertRaises(ValueError):
            verify_robust_risk_certificate(
                poly, replace(cert, upper_bound=cert.upper_bound + Fraction(1, 10))
            )
        # Modified polynomial_sha256
        with self.assertRaises(ValueError):
            verify_robust_risk_certificate(
                poly, replace(cert, polynomial_sha256="0" * 64)
            )
        # Modified coordinate_order
        with self.assertRaises(ValueError):
            verify_robust_risk_certificate(
                poly, replace(cert, coordinate_order=(C1, C0))
            )
        # Modified gamma_u on polynomial
        poly_other_budget = _chain_poly(gamma_u=Fraction(3, 2))
        with self.assertRaises(ValueError):
            verify_robust_risk_certificate(poly_other_budget, cert)
        # Unsupported algorithm_version / arithmetic_model
        with self.assertRaises(ValueError):
            replace(cert, algorithm_version="bernstein-bnb-v2")
        with self.assertRaises(ValueError):
            replace(cert, arithmetic_model="float64")

    def test_rejects_witness_forgeries(self):
        poly = _chain_poly()
        cert = maximize_robust_risk(poly, Fraction(1, 100))

        # Witness outside [0, 1]^N
        with self.assertRaises(ValueError):
            verify_robust_risk_certificate(
                poly,
                replace(
                    cert,
                    witness_deviations=(Fraction(3, 2), Fraction(-1, 2)),
                ),
            )
        # Witness exceeding gamma_u
        with self.assertRaises(ValueError):
            verify_robust_risk_certificate(
                poly,
                replace(
                    cert,
                    witness_deviations=(Fraction(1), Fraction(1)),
                    lower_bound=Fraction(1),
                    upper_bound=Fraction(1),
                ),
            )
        # Witness not matching lower_bound
        with self.assertRaises(ValueError):
            verify_robust_risk_certificate(
                poly,
                replace(
                    cert,
                    witness_deviations=(Fraction(0), Fraction(0)),
                ),
            )

    def test_rejects_split_and_leaf_forgeries(self):
        poly = _chain_poly()
        cert = maximize_robust_risk(poly, Fraction(1, 100))
        assert cert.root.children is not None

        # Split index out of range
        bad_split_idx = replace(cert.root, split_coordinate_index=2)
        with self.assertRaises(ValueError):
            verify_robust_risk_certificate(
                poly, replace(cert, root=bad_split_idx)
            )

        # Split value outside parent box
        bad_split_val = replace(cert.root, split_value=Fraction(1))
        with self.assertRaises(ValueError):
            verify_robust_risk_certificate(
                poly, replace(cert, root=bad_split_val)
            )

        # Gap-pruned leaf exceeding lower_bound + tolerance
        root_only_bad = BernsteinPartitionNode(
            split_coordinate_index=None,
            split_value=None,
            children=None,
            leaf_kind="gap_pruned",
            upper_bound=Fraction(1),
        )
        with self.assertRaises(ValueError):
            verify_robust_risk_certificate(
                poly,
                replace(
                    cert,
                    root=root_only_bad,
                    upper_bound=Fraction(1),
                    explored_boxes=1,
                    pruned_infeasible_boxes=0,
                    pruned_by_bound_boxes=1,
                    resource_limited_boxes=0,
                    subdivisions=0,
                ),
            )

        # Infeasible leaf on feasible box
        bad_infeasible = BernsteinPartitionNode(
            split_coordinate_index=None,
            split_value=None,
            children=None,
            leaf_kind="infeasible",
            upper_bound=None,
        )
        with self.assertRaises(ValueError):
            verify_robust_risk_certificate(
                poly,
                replace(
                    cert,
                    root=bad_infeasible,
                    explored_boxes=1,
                    pruned_infeasible_boxes=1,
                    pruned_by_bound_boxes=0,
                    resource_limited_boxes=0,
                    subdivisions=0,
                ),
            )

    def test_rejects_resource_limit_leaf_in_optimal_certificate(self):
        poly = _exact_poly()
        cert = maximize_robust_risk(poly, Fraction(1, 100))
        self.assertEqual(cert.status, "exact_optimum")

        forged_leaf = BernsteinPartitionNode(
            split_coordinate_index=None,
            split_value=None,
            children=None,
            leaf_kind="resource_limit",
            upper_bound=cert.root.upper_bound,
        )
        forged = replace(
            cert,
            root=forged_leaf,
            pruned_by_bound_boxes=0,
            resource_limited_boxes=1,
        )
        with self.assertRaisesRegex(ValueError, "resource-limited"):
            verify_robust_risk_certificate(poly, forged)

    def test_rejects_counter_and_status_forgeries(self):
        poly = _chain_poly()
        cert = maximize_robust_risk(poly, Fraction(1, 100))

        # Forged explored_boxes
        with self.assertRaises(ValueError):
            verify_robust_risk_certificate(
                poly, replace(cert, explored_boxes=cert.explored_boxes + 1)
            )
        # Forged subdivisions
        with self.assertRaises(ValueError):
            verify_robust_risk_certificate(
                poly, replace(cert, subdivisions=cert.subdivisions + 1)
            )
        # Forged status: exact_optimum when gap > 0
        with self.assertRaises(ValueError):
            verify_robust_risk_certificate(
                poly,
                replace(
                    cert,
                    status="exact_optimum",
                    termination_reason="bounds_equal",
                ),
            )
        # Forged termination_reason
        with self.assertRaises(ValueError):
            verify_robust_risk_certificate(
                poly,
                replace(cert, termination_reason="bounds_equal"),
            )
        # Exceeds verifier node limit
        with self.assertRaises(CertificateVerificationLimitError):
            verify_robust_risk_certificate(
                poly, cert, max_certificate_nodes=1
            )

    def test_rejects_epsilon_optimal_with_zero_gap(self):
        poly = _exact_poly()
        cert = maximize_robust_risk(poly, Fraction(1, 100))
        with self.assertRaises(ValueError):
            verify_robust_risk_certificate(
                poly,
                replace(
                    cert,
                    status="epsilon_optimal",
                    termination_reason="gap_tolerance",
                ),
            )


if __name__ == "__main__":
    unittest.main()

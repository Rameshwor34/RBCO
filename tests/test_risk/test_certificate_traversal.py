"""Cycle-safe traversal regressions for robust-risk certificate verification."""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
import unittest

from rbco.risk.robust_certificate import (
    BernsteinPartitionNode,
    CertificateVerificationLimitError,
    RobustRiskOptimizationCertificate,
    robust_polynomial_sha256,
    verify_robust_risk_certificate,
)
from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.risk.robust_optimizer import maximize_robust_risk
from rbco.uncertainty.types import EdgeTimeCoordinate


def _leaf(upper_bound: Fraction) -> BernsteinPartitionNode:
    return BernsteinPartitionNode(
        split_coordinate_index=None,
        split_value=None,
        children=None,
        leaf_kind="gap_pruned",
        upper_bound=upper_bound,
    )


def _split(
    split_value: Fraction,
    left: BernsteinPartitionNode,
    right: BernsteinPartitionNode,
) -> BernsteinPartitionNode:
    return BernsteinPartitionNode(
        split_coordinate_index=0,
        split_value=split_value,
        children=(left, right),
        leaf_kind=None,
        upper_bound=None,
    )


def _deep_partition(
    lower: Fraction,
    upper: Fraction,
    depth: int,
) -> BernsteinPartitionNode:
    """Build a valid nested partition of [lower, upper] for f(d) = d."""

    if depth == 0:
        return _leaf(upper)

    midpoint = (lower + upper) / 2
    return _split(
        midpoint,
        _leaf(midpoint),
        _deep_partition(midpoint, upper, depth - 1),
    )


class TestCertificateTraversalSafety(unittest.TestCase):
    def setUp(self) -> None:
        # f(x, y) = x*y on {x + y <= 1/2} subdivides: the interior maximum
        # 1/4 at (1/2, 1/2) is strictly below the root Bernstein bound 1.
        self.polynomial = RobustRiskPolynomial(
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

    def _certificate(self):
        certificate = maximize_robust_risk(
            self.polynomial,
            Fraction(1, 1000),
        )
        self.assertIsNotNone(certificate.root.children)
        return certificate

    def test_self_referential_root_is_rejected(self):
        certificate = self._certificate()
        root = certificate.root
        # A root that names itself as both children would recurse forever
        # under naive traversal.
        object.__setattr__(root, "children", (root, root))

        with self.assertRaisesRegex(
            ValueError,
            "without shared nodes or cycles",
        ):
            verify_robust_risk_certificate(
                self.polynomial,
                certificate,
                max_certificate_nodes=certificate.explored_boxes + 4,
            )

    def test_two_node_cycle_is_rejected(self):
        certificate = self._certificate()
        root = certificate.root
        left = root.children[0]
        object.__setattr__(left, "split_coordinate_index", 0)
        object.__setattr__(left, "split_value", Fraction(1, 4))
        object.__setattr__(left, "children", (root, root))

        with self.assertRaisesRegex(
            ValueError,
            "without shared nodes or cycles",
        ):
            verify_robust_risk_certificate(
                self.polynomial,
                certificate,
                max_certificate_nodes=certificate.explored_boxes + 8,
            )

    def test_shared_child_is_rejected(self):
        certificate = self._certificate()
        root = certificate.root
        shared_root = replace(
            root,
            children=(root.children[0], root.children[0]),
        )

        with self.assertRaisesRegex(
            ValueError,
            "without shared nodes or cycles",
        ):
            verify_robust_risk_certificate(
                self.polynomial,
                replace(certificate, root=shared_root),
            )

    def test_deep_valid_partition_verifies_iteratively(self):
        coordinate = EdgeTimeCoordinate("edge", 0)
        polynomial = RobustRiskPolynomial(
            coordinates=(coordinate,),
            probability_coefficients=(Fraction(0), Fraction(1)),
            deviation_coefficients=(Fraction(0), Fraction(1)),
            gamma_u=Fraction(1),
        )

        depth = 600
        certificate = RobustRiskOptimizationCertificate(
            algorithm_version="bernstein-bnb-v1",
            arithmetic_model="exact-fraction",
            polynomial_sha256=robust_polynomial_sha256(polynomial),
            coordinate_order=polynomial.coordinates,
            absolute_tolerance=Fraction(1),
            max_nodes=1 << 20,
            max_coordinates=1,
            root=_deep_partition(Fraction(0), Fraction(1), depth),
            witness_deviations=(Fraction(0),),
            lower_bound=Fraction(0),
            upper_bound=Fraction(1),
            explored_boxes=2 * depth + 1,
            pruned_infeasible_boxes=0,
            pruned_by_bound_boxes=depth + 1,
            resource_limited_boxes=0,
            subdivisions=depth,
            status="epsilon_optimal",
            termination_reason="gap_tolerance",
        )

        try:
            verify_robust_risk_certificate(polynomial, certificate)
        except RecursionError as error:  # pragma: no cover - regression guard
            self.fail(f"verification recursed on a deep partition: {error}")

    def test_verifier_node_limit_is_a_limit_not_invalidity(self):
        certificate = self._certificate()

        with self.assertRaises(CertificateVerificationLimitError):
            verify_robust_risk_certificate(
                self.polynomial,
                certificate,
                max_certificate_nodes=1,
            )


if __name__ == "__main__":
    unittest.main()

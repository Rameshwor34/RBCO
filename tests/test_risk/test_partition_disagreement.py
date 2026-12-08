"""Disagreement between the certificate partition coverage audit and the
partition verifier.

``audit_partition_coverage`` asks a purely geometric question: does the
recorded partition dissect the unit box exactly once? ``verify_robust_risk
_certificate`` asks a richer question: are the bounds, witness, and per-leaf
budget-infeasibility all sound?

Both modules require the same strict-split condition and the same leaf-kind
categories, so a verifier-passing tree (strict splits from [0, 1]**N) always
covers the unit box exactly, and the coverage audit's volume accrual is a
different computation of the same geometric property the verifier already
enforces by structural induction. The two can therefore disagree in only one
direction: the coverage audit can pass on a forgery that the verifier rejects,
because the coverage audit does not check leaf bounds, the witness, or
per-leaf budget-infeasibility.

These are deterministic, seeded observations of concrete forged certificates.
They are not a proof that the coverage audit is sound or that the verifier is
complete; both are tested separately by ``test_partition_audit.py`` and the
certificate encoding/verification fixtures.
"""

from __future__ import annotations

from fractions import Fraction
import unittest

from rbco.risk.partition_audit import audit_partition_coverage
from rbco.risk.robust_certificate import (
    BernsteinPartitionNode,
    RobustRiskOptimizationCertificate,
    robust_polynomial_sha256,
    verify_robust_risk_certificate,
)
from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.uncertainty.types import EdgeTimeCoordinate


def polynomial() -> RobustRiskPolynomial:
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


def _leaf(
    kind: str,
    upper_bound: Fraction | None,
) -> BernsteinPartitionNode:
    return BernsteinPartitionNode(
        split_coordinate_index=None,
        split_value=None,
        children=None,
        leaf_kind=kind,
        upper_bound=upper_bound,
    )


def _split(
    index: int,
    value: Fraction,
    left: BernsteinPartitionNode,
    right: BernsteinPartitionNode,
) -> BernsteinPartitionNode:
    return BernsteinPartitionNode(
        split_coordinate_index=index,
        split_value=value,
        children=(left, right),
        leaf_kind=None,
        upper_bound=None,
    )


class TestCoverageAuditVersusVerifierDisagreement(unittest.TestCase):
    def test_coverage_passes_while_verifier_rejects_on_budget_infeasible_bounded_leaf(self):
        """A partition that is a valid unit-box dissection (coverage audit
        passes) but whose bounded leaf is budget-infeasible is rejected by the
        verifier.

        This is the concrete disagreement case named in the Phase 08 audit: the
        coverage audit does not check per-leaf budget-infeasibility, so it
        passes while the verifier rejects the certificate for "retaining an
        infeasible box as a bounded leaf".

        The partition is a valid three-leaf dissection of the unit square: split
        x at 1/2, then split the right child's y at 1/2. The right-upper leaf
        ``[1/2, 1] x [1/2, 1]`` has lower-bound sum 1 > gamma_u = 1/2, so it is
        certainly budget-infeasible, but it is marked ``gap_pruned`` (bounded)
        here. The other two leaves are sound.
        """

        left = _leaf("gap_pruned", Fraction(1, 2))
        right_lower = _leaf("gap_pruned", Fraction(1, 2))
        right_upper = _leaf("gap_pruned", Fraction(1))

        right = _split(1, Fraction(1, 2), right_lower, right_upper)
        root = _split(0, Fraction(1, 2), left, right)

        certificate = RobustRiskOptimizationCertificate(
            algorithm_version="bernstein-bnb-v1",
            arithmetic_model="exact-fraction",
            polynomial_sha256=robust_polynomial_sha256(polynomial()),
            coordinate_order=polynomial().coordinates,
            absolute_tolerance=Fraction(1),
            max_nodes=6,
            max_coordinates=2,
            root=root,
            witness_deviations=(Fraction(0), Fraction(0)),
            lower_bound=Fraction(0),
            upper_bound=Fraction(1),
            explored_boxes=5,
            pruned_infeasible_boxes=0,
            pruned_by_bound_boxes=3,
            resource_limited_boxes=0,
            subdivisions=2,
            status="epsilon_optimal",
            termination_reason="gap_tolerance",
        )

        # The coverage audit sees a valid dissection: three leaves, two
        # splits, total volume 1, strict splits, valid kinds.
        coverage = audit_partition_coverage(certificate)
        self.assertTrue(coverage.is_complete_partition)
        self.assertEqual(coverage.total_volume, Fraction(1))
        self.assertEqual(coverage.leaf_count, 3)
        self.assertEqual(coverage.split_count, 2)
        self.assertEqual(coverage.infeasible_leaf_count, 0)
        self.assertEqual(coverage.bounded_leaf_count, 3)

        # The verifier rejects it because the right-upper leaf is
        # budget-infeasible but marked as a bounded leaf.
        with self.assertRaisesRegex(
            ValueError,
            "retains an infeasible box as a bounded leaf",
        ):
            verify_robust_risk_certificate(polynomial(), certificate)

    def test_coverage_passes_while_verifier_rejects_on_incorrect_leaf_bound(self):
        """A partition whose leaves are geometrically sound and budget-feasible
        can still carry a wrong leaf bound (one that does not equal the corner
        maximum). The coverage audit does not check bounds, so it passes; the
        verifier rejects the certificate because a leaf corner upper bound is
        incorrect.

        This is a second, distinct forgery class the coverage audit cannot
        catch, showing it is not a substitute for the verifier's bound check.

        The partition is a valid two-leaf dissection of the unit square: split
        x at 1/2, giving ``[0, 1/2] x [0, 1]`` and ``[1/2, 1] x [0, 1]``.
        Both leaves are budget-feasible (lower sums 0 and 1/2). The left leaf's
        recorded bound is forged to 2, which exceeds its corner maximum 1/2; the
        right leaf's bound is sound at 1.
        """

        left = _leaf("gap_pruned", Fraction(2))
        right = _leaf("gap_pruned", Fraction(1))

        root = _split(0, Fraction(1, 2), left, right)

        certificate = RobustRiskOptimizationCertificate(
            algorithm_version="bernstein-bnb-v1",
            arithmetic_model="exact-fraction",
            polynomial_sha256=robust_polynomial_sha256(polynomial()),
            coordinate_order=polynomial().coordinates,
            absolute_tolerance=Fraction(1),
            max_nodes=3,
            max_coordinates=2,
            root=root,
            witness_deviations=(Fraction(0), Fraction(0)),
            lower_bound=Fraction(0),
            upper_bound=Fraction(1),
            explored_boxes=3,
            pruned_infeasible_boxes=0,
            pruned_by_bound_boxes=2,
            resource_limited_boxes=0,
            subdivisions=1,
            status="epsilon_optimal",
            termination_reason="gap_tolerance",
        )

        # Coverage still passes: the geometry and kinds are untouched.
        coverage = audit_partition_coverage(certificate)
        self.assertTrue(coverage.is_complete_partition)
        self.assertEqual(coverage.total_volume, Fraction(1))

        # The verifier rejects the wrong bound on the left leaf.
        with self.assertRaisesRegex(
            ValueError,
            "A leaf corner upper bound is incorrect",
        ):
            verify_robust_risk_certificate(polynomial(), certificate)

    def test_converse_cannot_occur_for_geometric_reasons(self):
        """A verifier-passing certificate cannot fail the coverage audit's
        geometric checks, because the verifier requires strict splits from the
        unit box, which always partition it exactly.

        This is demonstrated by taking a sound three-leaf partition (which the
        verifier accepts) and confirming the coverage audit also passes it.
        """

        left = _leaf("gap_pruned", Fraction(1, 2))
        right_lower = _leaf("gap_pruned", Fraction(1, 2))
        right_upper = _leaf("infeasible", None)

        right = _split(1, Fraction(1, 2), right_lower, right_upper)
        root = _split(0, Fraction(1, 2), left, right)

        certificate = RobustRiskOptimizationCertificate(
            algorithm_version="bernstein-bnb-v1",
            arithmetic_model="exact-fraction",
            polynomial_sha256=robust_polynomial_sha256(polynomial()),
            coordinate_order=polynomial().coordinates,
            absolute_tolerance=Fraction(1),
            max_nodes=6,
            max_coordinates=2,
            root=root,
            witness_deviations=(Fraction(0), Fraction(0)),
            lower_bound=Fraction(0),
            upper_bound=Fraction(1, 2),
            explored_boxes=5,
            pruned_infeasible_boxes=1,
            pruned_by_bound_boxes=2,
            resource_limited_boxes=0,
            subdivisions=2,
            status="epsilon_optimal",
            termination_reason="gap_tolerance",
        )

        verify_robust_risk_certificate(polynomial(), certificate)

        coverage = audit_partition_coverage(certificate)
        self.assertTrue(coverage.is_complete_partition)
        self.assertEqual(coverage.total_volume, Fraction(1))


if __name__ == "__main__":
    unittest.main()

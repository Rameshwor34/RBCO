"""Exact uncertainty-region pruning regressions.

A deviation box with coordinate lower bounds l_i is budget-infeasible only
when sum(l_i) > gamma_u. Equality is feasible: the uncertainty set permits
d_i summing exactly to the budget. These tests pin that boundary on
hand-built certificates.
"""

from __future__ import annotations

from fractions import Fraction
import unittest

from rbco.risk.robust_certificate import (
    BernsteinPartitionNode,
    RobustRiskOptimizationCertificate,
    robust_polynomial_sha256,
    verify_robust_risk_certificate,
)
from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.uncertainty.types import EdgeTimeCoordinate

COORDINATES = (
    EdgeTimeCoordinate("edge-x", 0),
    EdgeTimeCoordinate("edge-y", 0),
)
PRODUCT_COEFFICIENTS = (
    Fraction(0),
    Fraction(0),
    Fraction(0),
    Fraction(1),
)


def leaf(upper_bound: Fraction | None, kind: str) -> BernsteinPartitionNode:
    return BernsteinPartitionNode(
        split_coordinate_index=None,
        split_value=None,
        children=None,
        leaf_kind=kind,
        upper_bound=upper_bound,
    )


def split(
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


def certificate(
    polynomial: RobustRiskPolynomial,
    root: BernsteinPartitionNode,
    *,
    lower_bound: Fraction,
    upper_bound: Fraction,
    tolerance: Fraction,
    witness: tuple[Fraction, ...],
    explored: int,
    infeasible: int,
    by_bound: int,
    subdivisions: int,
) -> RobustRiskOptimizationCertificate:
    gap = upper_bound - lower_bound
    if gap <= tolerance:
        status = "epsilon_optimal"
        reason = "gap_tolerance"
    else:  # pragma: no cover - not used by the cases below
        status = "resource_limit"
        reason = "max_nodes"

    return RobustRiskOptimizationCertificate(
        algorithm_version="bernstein-bnb-v1",
        arithmetic_model="exact-fraction",
        polynomial_sha256=robust_polynomial_sha256(polynomial),
        coordinate_order=polynomial.coordinates,
        absolute_tolerance=tolerance,
        max_nodes=max(1, explored),
        max_coordinates=len(polynomial.coordinates),
        root=root,
        witness_deviations=witness,
        lower_bound=lower_bound,
        upper_bound=upper_bound,
        explored_boxes=explored,
        pruned_infeasible_boxes=infeasible,
        pruned_by_bound_boxes=by_bound,
        resource_limited_boxes=0,
        subdivisions=subdivisions,
        status=status,
        termination_reason=reason,
    )


class TestExactPruningBoundary(unittest.TestCase):
    def test_feasible_root_cannot_be_marked_infeasible(self):
        polynomial = RobustRiskPolynomial(
            coordinates=COORDINATES,
            probability_coefficients=PRODUCT_COEFFICIENTS,
            deviation_coefficients=PRODUCT_COEFFICIENTS,
            gamma_u=Fraction(1, 2),
        )
        forged = certificate(
            polynomial,
            leaf(None, "infeasible"),
            lower_bound=Fraction(0),
            upper_bound=Fraction(0),
            tolerance=Fraction(1, 1000),
            witness=(Fraction(0), Fraction(0)),
            explored=1,
            infeasible=1,
            by_bound=0,
            subdivisions=0,
        )

        with self.assertRaisesRegex(
            ValueError,
            "marks a feasible box as infeasible",
        ):
            verify_robust_risk_certificate(polynomial, forged)

    def test_box_exactly_at_the_budget_is_feasible(self):
        # gamma_u = 1/2. The box [1/2, 1] x [1/2, 1] has lower-bound sum
        # exactly 1 > 1/2, so it is genuinely infeasible, while
        # [1/2, 1] x [0, 1/2] has sum 1/2 == gamma_u and must stay feasible.
        polynomial = RobustRiskPolynomial(
            coordinates=COORDINATES,
            probability_coefficients=PRODUCT_COEFFICIENTS,
            deviation_coefficients=PRODUCT_COEFFICIENTS,
            gamma_u=Fraction(1, 2),
        )
        root = split(
            0,
            Fraction(1, 2),
            leaf(Fraction(1, 2), "gap_pruned"),
            split(
                1,
                Fraction(1, 2),
                leaf(Fraction(1, 2), "gap_pruned"),
                leaf(None, "infeasible"),
            ),
        )
        valid = certificate(
            polynomial,
            root,
            lower_bound=Fraction(0),
            upper_bound=Fraction(1, 2),
            tolerance=Fraction(1),
            witness=(Fraction(0), Fraction(0)),
            explored=5,
            infeasible=1,
            by_bound=2,
            subdivisions=2,
        )

        verify_robust_risk_certificate(polynomial, valid)

    def test_excess_over_the_budget_makes_a_box_infeasible(self):
        # gamma_u = 1/2 and lower bounds (1/2, 2**-55): the exact sum is
        # strictly greater than the budget, so pruning is valid.
        polynomial = RobustRiskPolynomial(
            coordinates=COORDINATES,
            probability_coefficients=PRODUCT_COEFFICIENTS,
            deviation_coefficients=PRODUCT_COEFFICIENTS,
            gamma_u=Fraction(1, 2),
        )
        root = split(
            1,
            Fraction(1, 2**55),
            leaf(Fraction(1, 2**55), "gap_pruned"),
            split(
                0,
                Fraction(1, 2),
                leaf(Fraction(1, 2), "gap_pruned"),
                leaf(None, "infeasible"),
            ),
        )
        valid = certificate(
            polynomial,
            root,
            lower_bound=Fraction(0),
            upper_bound=Fraction(1, 2),
            tolerance=Fraction(1),
            witness=(Fraction(0), Fraction(0)),
            explored=5,
            infeasible=1,
            by_bound=2,
            subdivisions=2,
        )

        verify_robust_risk_certificate(polynomial, valid)

    def test_infeasible_leaf_may_not_carry_a_bound(self):
        polynomial = RobustRiskPolynomial(
            coordinates=COORDINATES,
            probability_coefficients=PRODUCT_COEFFICIENTS,
            deviation_coefficients=PRODUCT_COEFFICIENTS,
            gamma_u=Fraction(1, 2),
        )
        infeasible_leaf = leaf(None, "infeasible")
        object.__setattr__(infeasible_leaf, "upper_bound", Fraction(1))
        forged_root = split(
            0,
            Fraction(1, 2),
            leaf(Fraction(1, 2), "gap_pruned"),
            split(
                1,
                Fraction(1, 2),
                leaf(Fraction(1, 2), "gap_pruned"),
                infeasible_leaf,
            ),
        )
        forged = certificate(
            polynomial,
            forged_root,
            lower_bound=Fraction(0),
            upper_bound=Fraction(1, 2),
            tolerance=Fraction(1),
            witness=(Fraction(0), Fraction(0)),
            explored=5,
            infeasible=1,
            by_bound=2,
            subdivisions=2,
        )

        with self.assertRaisesRegex(
            ValueError,
            "Infeasible leaf cannot contain a bound",
        ):
            verify_robust_risk_certificate(polynomial, forged)


if __name__ == "__main__":
    unittest.main()

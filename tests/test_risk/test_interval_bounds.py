"""Tests for independent interval-arithmetic leaf bound verification."""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
import random
import unittest

from rbco.risk.interval_bounds import (
    LeafBoundCheckReport,
    check_leaf_bounds,
    interval_enclosure,
)
from rbco.risk.robust_certificate import BernsteinPartitionNode
from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.risk.robust_optimizer import maximize_robust_risk
from rbco.risk.robust_certificate import (
    RobustRiskOptimizationCertificate,
    robust_polynomial_sha256,
    verify_robust_risk_certificate,
)
from rbco.risk.partition_audit import audit_partition_coverage
from rbco.uncertainty.types import EdgeTimeCoordinate


def product_polynomial() -> RobustRiskPolynomial:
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


def alternating_polynomial() -> RobustRiskPolynomial:
    return RobustRiskPolynomial(
        coordinates=(
            EdgeTimeCoordinate("edge-x", 0),
            EdgeTimeCoordinate("edge-y", 0),
        ),
        probability_coefficients=(
            Fraction(0),
            Fraction(1),
            Fraction(1),
            Fraction(-1),
        ),
        deviation_coefficients=(
            Fraction(0),
            Fraction(1),
            Fraction(1),
            Fraction(-1),
        ),
        gamma_u=Fraction(1),
    )


def corner_values(
    polynomial: RobustRiskPolynomial,
    lower: tuple[Fraction, ...],
    upper: tuple[Fraction, ...],
) -> list[Fraction]:
    values = []
    coordinate_count = len(lower)

    for mask in range(1 << coordinate_count):
        point = tuple(
            upper[index] if mask & (1 << index) else lower[index]
            for index in range(coordinate_count)
        )
        total = Fraction(0)

        for coefficient_mask, coefficient in enumerate(
            polynomial.deviation_coefficients
        ):
            term = coefficient

            for index, value in enumerate(point):
                if coefficient_mask & (1 << index):
                    term *= value

            total += term

        values.append(total)

    return values


class TestIntervalEnclosure(unittest.TestCase):
    def test_enclosure_contains_every_corner_value(self):
        rng = random.Random(20260101)

        for coordinate_count in (1, 2, 3):
            coordinates = tuple(
                EdgeTimeCoordinate(f"edge-{index}", 0)
                for index in range(coordinate_count)
            )

            for _ in range(10):
                coefficients = tuple(
                    Fraction(rng.randint(-5, 5), rng.randint(1, 4))
                    for _ in range(1 << coordinate_count)
                )
                polynomial = RobustRiskPolynomial(
                    coordinates=coordinates,
                    probability_coefficients=coefficients,
                    deviation_coefficients=coefficients,
                    gamma_u=Fraction(coordinate_count),
                )
                lower = tuple(
                    Fraction(rng.randint(0, 3), 4)
                    for _ in range(coordinate_count)
                )
                upper = tuple(
                    min(Fraction(1), low + Fraction(1, 2))
                    for low in lower
                )
                enclosure = interval_enclosure(
                    polynomial,
                    lower,
                    upper,
                )

                for value in corner_values(polynomial, lower, upper):
                    with self.subTest(
                        n=coordinate_count,
                        lower=lower,
                        upper=upper,
                    ):
                        self.assertLessEqual(enclosure[0], value)
                        self.assertLessEqual(value, enclosure[1])

    def test_enclosure_is_sound_but_can_be_loose(self):
        polynomial = alternating_polynomial()
        lower = (Fraction(0), Fraction(0))
        upper = (Fraction(1), Fraction(1))
        enclosure_lower, enclosure_upper = interval_enclosure(
            polynomial,
            lower,
            upper,
        )
        corners = corner_values(polynomial, lower, upper)

        self.assertLessEqual(enclosure_lower, min(corners))
        self.assertLessEqual(max(corners), enclosure_upper)
        # The Bernstein bound is exactly [0, 1] here; interval arithmetic
        # dilates because of the negative cross term.
        self.assertEqual(min(corners), Fraction(0))
        self.assertEqual(max(corners), Fraction(1))
        self.assertLess(enclosure_lower, Fraction(0))
        self.assertGreater(enclosure_upper, Fraction(1))

    def test_invalid_arguments_are_rejected(self):
        polynomial = product_polynomial()

        with self.assertRaises(TypeError):
            interval_enclosure("polynomial", (Fraction(0),), (Fraction(1),))
        with self.assertRaises(ValueError):
            interval_enclosure(
                polynomial,
                (Fraction(0),),
                (Fraction(1),),
            )
        with self.assertRaises(ValueError):
            interval_enclosure(
                polynomial,
                (Fraction(0), Fraction(0)),
                (Fraction(2), Fraction(1)),
            )


class TestLeafBoundCheck(unittest.TestCase):
    def test_search_certificate_passes_the_independent_check(self):
        polynomial = product_polynomial()
        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 1000),
        )
        report = check_leaf_bounds(polynomial, certificate)

        self.assertGreater(report.checked_leaves, 0)
        self.assertGreaterEqual(report.maximum_slack, 0)

    def test_leaf_bound_above_the_enclosure_is_rejected(self):
        polynomial = alternating_polynomial()
        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 1000),
        )
        leaf = certificate.root

        while leaf.children is not None:
            leaf = leaf.children[0]

        object.__setattr__(leaf, "upper_bound", Fraction(100))

        with self.assertRaisesRegex(
            ValueError,
            "exceeds the independent interval enclosure",
        ):
            check_leaf_bounds(polynomial, certificate)

    def test_shared_subtree_is_rejected(self):
        polynomial = product_polynomial()
        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 1000),
        )
        root = certificate.root
        shared = replace(
            root,
            children=(root.children[0], root.children[0]),
        )

        with self.assertRaisesRegex(ValueError, "shared node or a cycle"):
            check_leaf_bounds(
                polynomial,
                replace(certificate, root=shared),
            )

    def test_wrong_types_are_rejected(self):
        polynomial = product_polynomial()
        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 1000),
        )

        with self.assertRaises(TypeError):
            check_leaf_bounds("polynomial", certificate)
        with self.assertRaises(TypeError):
            check_leaf_bounds(polynomial, object())


class TestZeroWidthEnclosure(unittest.TestCase):
    """Zero-width boxes are the one case where the interval enclosure is
    tight rather than loose: every monomial factor collapses to a point value,
    so the enclosure is exactly the point evaluation.

    These are deterministic, seeded observations of a provable property (on a
    zero-width box every factor interval is [v, v], so every monomial interval
    is [product, product], and the signed sum is exact). They are not a proof
    of the enclosure's soundness for general boxes; that is covered by
    test_multilinear_box_oracle.py.
    """

    def test_enclosure_collapses_to_point_value_on_zero_width_box(self):
        rng = random.Random(20260101)

        for coordinate_count in (1, 2, 3):
            coordinates = tuple(
                EdgeTimeCoordinate(f"edge-{index}", 0)
                for index in range(coordinate_count)
            )

            for _ in range(10):
                coefficients = tuple(
                    Fraction(rng.randint(-5, 5), rng.randint(1, 4))
                    for _ in range(1 << coordinate_count)
                )
                polynomial = RobustRiskPolynomial(
                    coordinates=coordinates,
                    probability_coefficients=coefficients,
                    deviation_coefficients=coefficients,
                    gamma_u=Fraction(coordinate_count),
                )
                point = tuple(
                    Fraction(rng.randint(0, 4), 5)
                    for _ in range(coordinate_count)
                )

                enclosure_lower, enclosure_upper = interval_enclosure(
                    polynomial,
                    point,
                    point,
                )

                point_value = Fraction(0)
                for mask, coefficient in enumerate(
                    polynomial.deviation_coefficients
                ):
                    term = coefficient
                    for index, value in enumerate(point):
                        if mask & (1 << index):
                            term *= value
                    point_value += term

                self.assertEqual(enclosure_lower, point_value)
                self.assertEqual(enclosure_upper, point_value)
                self.assertLessEqual(enclosure_lower, enclosure_upper)

    def test_enclosure_on_zero_width_box_equals_berstein_corner_value(self):
        """On a zero-width box the enclosure and the degree-one Bernstein
        corner evaluation must agree exactly, because both reduce to the point
        evaluation."""

        polynomial = alternating_polynomial()
        point = (Fraction(1, 2), Fraction(1, 2))

        enclosure_lower, enclosure_upper = interval_enclosure(
            polynomial,
            point,
            point,
        )

        from rbco.risk.bernstein import bernstein_box_bounds

        bounds = bernstein_box_bounds(
            polynomial,
            dict(zip(polynomial.coordinates, point)),
            dict(zip(polynomial.coordinates, point)),
        )

        self.assertEqual(enclosure_lower, bounds.lower_bound)
        self.assertEqual(enclosure_upper, bounds.upper_bound)
        self.assertEqual(enclosure_lower, enclosure_upper)

    def test_zero_width_enclosure_respects_box_validation(self):
        polynomial = product_polynomial()

        with self.assertRaises(ValueError):
            interval_enclosure(
                polynomial,
                (Fraction(-1),),
                (Fraction(-1),),
            )


class TestLeafBoundCheckOnConcretePartition(unittest.TestCase):
    """Hand-built certificate partitions used to observe
    ``check_leaf_bounds`` on concrete cases that the optimizer does not
    naturally produce: budget-infeasible leaves marked as bounded (which
    ``check_leaf_bounds`` visits because it skips by kind, not by budget), and
    sound monotone-polynomial certificates where the enclosure is tight on
every leaf.

    These fixtures are not verifier-sound where noted; they exist to isolate
    ``check_leaf_bounds``'s own behaviour, which does not know about the
    deviation budget. The verifier's budget-infeasibility check is tested
    separately in the RBCO-083 disagreement fixtures.
    """

    def make_polynomial(self) -> RobustRiskPolynomial:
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

    def test_check_leaf_bounds_is_tight_on_monotone_polynomial_certificate(self):
        """For a monotone polynomial (all coefficients nonnegative) the
        interval enclosure is tight rather than loose: on any box the enclosure
        upper equals the value at the upper corner, which is exactly the
        Bernstein corner maximum the verifier records as the leaf bound. A real
        search certificate for ``f(x, y) = x*y`` therefore has zero maximum
        slack on every bounded leaf.

        This is a deterministic observation of a provable property (monotonicity
        of the coefficients implies the enclosure upper is the upper-corner
        value), not a proof for arbitrary polynomials; looseness on signed
        coefficients is covered by ``test_enclosure_is_sound_but_can_be_loose``
        and by ``test_multilinear_box_oracle.py``.
        """
        polynomial = self.make_polynomial()
        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 1000),
        )
        report = check_leaf_bounds(polynomial, certificate)

        self.assertGreater(report.checked_leaves, 0)
        self.assertEqual(report.maximum_slack, Fraction(0))

    def test_check_leaf_bounds_visits_a_budget_infeasible_bounded_leaf(self):
        """``check_leaf_bounds`` skips infeasible leaves by leaf kind, not by
        deviation budget, so a budget-infeasible box that is marked as a bounded
        leaf is still visited and passed (the enclosure does not reject the bound
        because it does not know about the budget).

        The partition below is a valid unit-box dissection of the unit square:
        split x at 1/2, then split the right child's y at 1/2, giving three
        leaves ``[0,1/2] x [0,1]``, ``[1/2,1] x [0,1/2]``, and
        ``[1/2,1] x [1/2,1]``. The third has lower-bound sum 1 > gamma_u = 1/2,
        so it is certainly budget-infeasible, but it is marked ``gap_pruned``
        (bounded) here. ``check_leaf_bounds`` visits all three and raises no
        error, because the enclosure upper on the third box is 1 (the point
        (1, 1) value of x*y), which is not below the recorded bound of 1.

        The verifier would reject this certificate for retaining an infeasible
        box as a bounded leaf; that disagreement is the subject of the RBCO-083
        fixtures.
        """
        polynomial = self.make_polynomial()

        left = BernsteinPartitionNode(
            split_coordinate_index=None,
            split_value=None,
            children=None,
            leaf_kind="gap_pruned",
            upper_bound=Fraction(1, 2),
        )

        right_lower = BernsteinPartitionNode(
            split_coordinate_index=None,
            split_value=None,
            children=None,
            leaf_kind="gap_pruned",
            upper_bound=Fraction(1, 2),
        )

        right_upper = BernsteinPartitionNode(
            split_coordinate_index=None,
            split_value=None,
            children=None,
            leaf_kind="gap_pruned",
            upper_bound=Fraction(1),
        )

        right = BernsteinPartitionNode(
            split_coordinate_index=1,
            split_value=Fraction(1, 2),
            children=(right_lower, right_upper),
            leaf_kind=None,
            upper_bound=None,
        )

        root = BernsteinPartitionNode(
            split_coordinate_index=0,
            split_value=Fraction(1, 2),
            children=(left, right),
            leaf_kind=None,
            upper_bound=None,
        )

        certificate = RobustRiskOptimizationCertificate(
            algorithm_version="bernstein-bnb-v1",
            arithmetic_model="exact-fraction",
            polynomial_sha256=robust_polynomial_sha256(polynomial),
            coordinate_order=polynomial.coordinates,
            absolute_tolerance=Fraction(1, 1000),
            max_nodes=4,
            max_coordinates=2,
            root=root,
            witness_deviations=(Fraction(0), Fraction(0)),
            lower_bound=Fraction(0),
            upper_bound=Fraction(1),
            explored_boxes=4,
            pruned_infeasible_boxes=0,
            pruned_by_bound_boxes=3,
            resource_limited_boxes=0,
            subdivisions=2,
            status="epsilon_optimal",
            termination_reason="gap_tolerance",
        )

        report = check_leaf_bounds(polynomial, certificate)

        self.assertEqual(report.checked_leaves, 3)
        self.assertGreaterEqual(report.maximum_slack, 0)

    def test_check_leaf_bounds_rejects_a_truly_over_bound_leaf_on_this_partition(self):
        """Even on the same partition, ``check_leaf_bounds`` still rejects a
        leaf whose recorded bound exceeds the enclosure, which shows the
        enclosure cross-check is doing real work and is not silenced by the
        presence of a budget-infeasible leaf."""

        polynomial = self.make_polynomial()

        left = BernsteinPartitionNode(
            split_coordinate_index=None,
            split_value=None,
            children=None,
            leaf_kind="gap_pruned",
            upper_bound=Fraction(1, 2),
        )

        right_lower = BernsteinPartitionNode(
            split_coordinate_index=None,
            split_value=None,
            children=None,
            leaf_kind="gap_pruned",
            upper_bound=Fraction(1, 2),
        )

        right_upper = BernsteinPartitionNode(
            split_coordinate_index=None,
            split_value=None,
            children=None,
            leaf_kind="gap_pruned",
            upper_bound=Fraction(2),
        )

        right = BernsteinPartitionNode(
            split_coordinate_index=1,
            split_value=Fraction(1, 2),
            children=(right_lower, right_upper),
            leaf_kind=None,
            upper_bound=None,
        )

        root = BernsteinPartitionNode(
            split_coordinate_index=0,
            split_value=Fraction(1, 2),
            children=(left, right),
            leaf_kind=None,
            upper_bound=None,
        )

        certificate = RobustRiskOptimizationCertificate(
            algorithm_version="bernstein-bnb-v1",
            arithmetic_model="exact-fraction",
            polynomial_sha256=robust_polynomial_sha256(polynomial),
            coordinate_order=polynomial.coordinates,
            absolute_tolerance=Fraction(1, 1000),
            max_nodes=4,
            max_coordinates=2,
            root=root,
            witness_deviations=(Fraction(0), Fraction(0)),
            lower_bound=Fraction(0),
            upper_bound=Fraction(1),
            explored_boxes=4,
            pruned_infeasible_boxes=0,
            pruned_by_bound_boxes=3,
            resource_limited_boxes=0,
            subdivisions=2,
            status="epsilon_optimal",
            termination_reason="gap_tolerance",
        )

        with self.assertRaisesRegex(
            ValueError,
            "exceeds the independent interval enclosure",
        ):
            check_leaf_bounds(polynomial, certificate)

if __name__ == "__main__":
    unittest.main()

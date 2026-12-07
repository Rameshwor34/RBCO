"""Tests for the independent certificate partition coverage audit."""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
import unittest

from rbco.risk.partition_audit import audit_partition_coverage
from rbco.risk.robust_certificate import BernsteinPartitionNode
from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.risk.robust_optimizer import maximize_robust_risk
from rbco.uncertainty.types import EdgeTimeCoordinate


def subdividing_polynomial() -> RobustRiskPolynomial:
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


def root_closed_polynomial() -> RobustRiskPolynomial:
    """f(x) = x with gamma_u = 1 closes at the root with gap zero."""

    return RobustRiskPolynomial(
        coordinates=(EdgeTimeCoordinate("edge", 0),),
        probability_coefficients=(Fraction(0), Fraction(1)),
        deviation_coefficients=(Fraction(0), Fraction(1)),
        gamma_u=Fraction(1),
    )


class TestPartitionCoverageAudit(unittest.TestCase):
    def test_search_partition_covers_the_unit_box(self):
        polynomial = subdividing_polynomial()
        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 1000),
        )
        report = audit_partition_coverage(certificate)

        self.assertTrue(report.is_complete_partition)
        self.assertEqual(report.total_volume, Fraction(1))
        self.assertEqual(
            report.leaf_count + report.split_count,
            certificate.explored_boxes,
        )
        self.assertEqual(report.split_count, certificate.subdivisions)
        self.assertGreater(report.maximum_depth, 0)

    def test_single_leaf_partition_is_a_valid_dissection(self):
        polynomial = root_closed_polynomial()
        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 1000),
        )
        report = audit_partition_coverage(certificate)

        self.assertEqual(report.leaf_count, 1)
        self.assertEqual(report.split_count, 0)
        self.assertEqual(report.total_volume, Fraction(1))

    def test_shared_subtree_is_rejected(self):
        polynomial = subdividing_polynomial()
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
            audit_partition_coverage(
                replace(certificate, root=shared)
            )

    def test_boundary_split_is_rejected(self):
        polynomial = subdividing_polynomial()
        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 1000),
        )
        root = certificate.root
        boundary = replace(root, split_value=Fraction(0))

        with self.assertRaisesRegex(
            ValueError,
            "does not strictly subdivide",
        ):
            audit_partition_coverage(
                replace(certificate, root=boundary)
            )

    def test_inconsistent_explored_count_is_rejected(self):
        polynomial = subdividing_polynomial()
        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 1000),
        )

        with self.assertRaisesRegex(ValueError, "explored-box count"):
            audit_partition_coverage(
                replace(
                    certificate,
                    explored_boxes=certificate.explored_boxes + 1,
                )
            )

    def test_inconsistent_subdivision_count_is_rejected(self):
        polynomial = subdividing_polynomial()
        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 1000),
        )

        with self.assertRaisesRegex(ValueError, "subdivision count"):
            audit_partition_coverage(
                replace(
                    certificate,
                    subdivisions=certificate.subdivisions + 1,
                )
            )

    def test_unknown_leaf_kind_is_rejected(self):
        polynomial = subdividing_polynomial()
        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 1000),
        )
        leaf = certificate.root
        while leaf.children is not None:
            leaf = leaf.children[0]
        object.__setattr__(leaf, "leaf_kind", "guess")

        with self.assertRaisesRegex(ValueError, "unrecognized leaf kind"):
            audit_partition_coverage(certificate)

    def test_invalid_argument_types_are_rejected(self):
        with self.assertRaises(TypeError):
            audit_partition_coverage(object())
        with self.assertRaises(ValueError):
            audit_partition_coverage(self.certificate_placeholder(), max_leaves=0)

    def certificate_placeholder(self):
        polynomial = subdividing_polynomial()
        return maximize_robust_risk(polynomial, Fraction(1, 1000))


if __name__ == "__main__":
    unittest.main()

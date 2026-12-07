from dataclasses import replace
from fractions import Fraction
import unittest

from rbco.risk.robust_certificate import (
    BernsteinPartitionNode,
    CertificateVerificationLimitError,
    RobustRiskOptimizationCertificate,
    _multilinear_corner_values,
    verify_robust_risk_certificate,
)
from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.risk.robust_optimizer import maximize_robust_risk
from rbco.uncertainty.types import EdgeTimeCoordinate


FIRST = EdgeTimeCoordinate("first", 0)
SECOND = EdgeTimeCoordinate("second", 0)


def chain_polynomial(
    *,
    gamma_u: Fraction = Fraction(1),
    coordinates: tuple[EdgeTimeCoordinate, ...] = (FIRST, SECOND),
) -> RobustRiskPolynomial:
    coefficients = (Fraction(0), Fraction(0), Fraction(0), Fraction(1))
    return RobustRiskPolynomial(
        coordinates=coordinates,
        probability_coefficients=coefficients,
        deviation_coefficients=coefficients,
        gamma_u=gamma_u,
    )


class TestRobustRiskCertificateAdversarial(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.polynomial = chain_polynomial()
        cls.certificate = maximize_robust_risk(
            cls.polynomial,
            Fraction(1, 1000),
            max_nodes=20_000,
        )

    def assert_rejected(self, polynomial, certificate):
        with self.assertRaises((TypeError, ValueError)):
            verify_robust_risk_certificate(polynomial, certificate)

    def test_verifier_corner_evaluator_matches_scalar_evaluations(self):
        coordinates = (FIRST, SECOND)
        coefficients = (
            Fraction(1, 3),
            Fraction(-1, 2),
            Fraction(2, 7),
            Fraction(3, 5),
        )
        polynomial = RobustRiskPolynomial(
            coordinates,
            coefficients,
            coefficients,
            Fraction(2),
        )
        lower = (Fraction(1, 10), Fraction(1, 5))
        upper = (Fraction(2, 5), Fraction(4, 5))
        expected = []

        for mask in range(1 << len(coordinates)):
            point = {
                coordinate: (
                    upper[index]
                    if mask & (1 << index)
                    else lower[index]
                )
                for index, coordinate in enumerate(coordinates)
            }
            expected.append(polynomial.evaluate_deviations(point))

        self.assertEqual(
            _multilinear_corner_values(polynomial, lower, upper),
            tuple(expected),
        )

    def test_summary_bounds_tolerance_and_identity_mutations_are_rejected(self):
        certificate = self.certificate
        mutations = (
            {"lower_bound": certificate.lower_bound + Fraction(1, 10_000)},
            {"upper_bound": certificate.upper_bound + Fraction(1, 10)},
            {"absolute_tolerance": Fraction(1, 10_000)},
            {"polynomial_sha256": "0" * 64},
            {"coordinate_order": (SECOND, FIRST)},
            {"explored_boxes": certificate.explored_boxes + 1},
            {"pruned_infeasible_boxes": certificate.pruned_infeasible_boxes + 1},
            {"pruned_by_bound_boxes": certificate.pruned_by_bound_boxes + 1},
            {"resource_limited_boxes": certificate.resource_limited_boxes + 1},
            {"subdivisions": certificate.subdivisions + 1},
            {"max_nodes": 1},
        )

        for mutation in mutations:
            with self.subTest(mutation=mutation):
                self.assert_rejected(
                    self.polynomial,
                    replace(certificate, **mutation),
                )

    def test_domain_and_polynomial_mutations_are_rejected(self):
        changed_budget = chain_polynomial(gamma_u=Fraction(1, 2))
        changed_coefficients = RobustRiskPolynomial(
            coordinates=self.polynomial.coordinates,
            probability_coefficients=(
                Fraction(0),
                Fraction(1),
                Fraction(0),
                Fraction(1),
            ),
            deviation_coefficients=(
                Fraction(0),
                Fraction(1),
                Fraction(0),
                Fraction(1),
            ),
            gamma_u=self.polynomial.gamma_u,
        )
        changed_coordinates = chain_polynomial(
            coordinates=(
                EdgeTimeCoordinate("different-first", 0),
                SECOND,
            )
        )

        for polynomial in (
            changed_budget,
            changed_coefficients,
            changed_coordinates,
        ):
            with self.subTest(polynomial=polynomial):
                self.assert_rejected(polynomial, self.certificate)

    def test_witness_mutations_are_rejected(self):
        certificate = self.certificate

        for witness in (
            (Fraction(0), Fraction(0)),
            (Fraction(1), Fraction(1)),
            (Fraction(2), Fraction(0)),
        ):
            with self.subTest(witness=witness):
                self.assert_rejected(
                    self.polynomial,
                    replace(certificate, witness_deviations=witness),
                )

    def test_status_termination_and_metadata_mutations_are_rejected(self):
        certificate = self.certificate

        for mutation in (
            {"status": "exact_optimum"},
            {"termination_reason": "bounds_equal"},
            {"algorithm_version": "unknown-version"},
            {"arithmetic_model": "float"},
        ):
            with self.subTest(mutation=mutation):
                with self.assertRaises((TypeError, ValueError)):
                    forged = replace(certificate, **mutation)
                    verify_robust_risk_certificate(
                        self.polynomial,
                        forged,
                    )

        with self.assertRaises(ValueError):
            verify_robust_risk_certificate(
                self.polynomial,
                self.certificate,
                max_certificate_nodes=0,
            )

        with self.assertRaises(CertificateVerificationLimitError):
            verify_robust_risk_certificate(
                self.polynomial,
                self.certificate,
                max_corner_operations=1,
            )

        with self.assertRaises(ValueError):
            verify_robust_risk_certificate(
                self.polynomial,
                self.certificate,
                max_corner_operations=0,
            )

        with self.assertRaises(TypeError):
            replace(certificate, lower_bound=0.25)

        with self.assertRaises(TypeError):
            replace(certificate, upper_bound=float("inf"))

        with self.assertRaises(TypeError):
            replace(certificate, witness_deviations=(float("nan"), Fraction(0)))

        with self.assertRaises(TypeError):
            verify_robust_risk_certificate(
                self.polynomial,
                object(),
            )

    def test_split_geometry_and_leaf_mutations_are_rejected(self):
        certificate = self.certificate
        root = certificate.root
        self.assertIsNotNone(root.children)

        for mutation in (
            {"split_coordinate_index": len(self.polynomial.coordinates)},
            {"split_value": Fraction(0)},
        ):
            with self.subTest(mutation=mutation):
                forged_root = replace(root, **mutation)
                self.assert_rejected(
                    self.polynomial,
                    replace(certificate, root=forged_root),
                )

        with self.assertRaises((TypeError, ValueError)):
            incomplete_root = replace(root, children=(root.children[0],))
            verify_robust_risk_certificate(
                self.polynomial,
                replace(certificate, root=incomplete_root),
            )

        false_prune = BernsteinPartitionNode(
            split_coordinate_index=None,
            split_value=None,
            children=None,
            leaf_kind="infeasible",
            upper_bound=None,
        )
        forged_root = replace(
            root,
            children=(false_prune, root.children[1]),
        )
        self.assert_rejected(
            self.polynomial,
            replace(certificate, root=forged_root),
        )

    def test_verifier_rechecks_mutated_node_payloads(self):
        certificate = maximize_robust_risk(
            self.polynomial,
            Fraction(1, 1000),
        )
        root = certificate.root
        self.assertIsNotNone(root.children)

        object.__setattr__(root, "split_coordinate_index", -1)
        with self.assertRaisesRegex(ValueError, "split index"):
            verify_robust_risk_certificate(
                self.polynomial,
                certificate,
            )

    def test_verifier_rechecks_mutated_polynomial_payloads(self):
        polynomial = chain_polynomial()
        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 1000),
        )
        object.__setattr__(
            polynomial,
            "deviation_coefficients",
            (0.0, 0.0, 0.0, 1.0),
        )

        with self.assertRaisesRegex(TypeError, "only Fractions"):
            verify_robust_risk_certificate(polynomial, certificate)

        certificate = maximize_robust_risk(
            self.polynomial,
            Fraction(1, 1000),
        )
        root = certificate.root
        object.__setattr__(root, "split_value", 0.5)
        with self.assertRaisesRegex(TypeError, "split value"):
            verify_robust_risk_certificate(
                self.polynomial,
                certificate,
            )

        certificate = maximize_robust_risk(
            self.polynomial,
            Fraction(1, 1000),
        )
        root = certificate.root
        object.__setattr__(root, "children", (object(), root.children[1]))
        with self.assertRaisesRegex(ValueError, "split node is malformed"):
            verify_robust_risk_certificate(
                self.polynomial,
                certificate,
            )

    def test_invalid_rational_and_missing_metadata_are_rejected(self):
        with self.assertRaises(TypeError):
            replace(self.certificate, lower_bound=0.25)

        with self.assertRaises(TypeError):
            replace(
                self.certificate,
                absolute_tolerance=float("nan"),
            )

        with self.assertRaises(TypeError):
            RobustRiskOptimizationCertificate()


if __name__ == "__main__":
    unittest.main()

"""Deterministic adversarial corpus for robust-risk certificates.

Every case is a single mutation of a valid certificate or of the exact
polynomial it binds. The corpus is a table, so a new corruption is one
row and the verification contract stays visible in one place. Each case
records the expected exception type and message fragment.
"""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
from typing import Any, Callable
import unittest

from rbco.risk.robust_certificate import (
    CertificateVerificationLimitError,
    verify_robust_risk_certificate,
)
from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.risk.robust_optimizer import maximize_robust_risk
from rbco.uncertainty.types import EdgeTimeCoordinate

COORDINATE_X = EdgeTimeCoordinate("edge-x", 0)
COORDINATE_Y = EdgeTimeCoordinate("edge-y", 0)


def make_polynomial() -> RobustRiskPolynomial:
    """f(x, y) = x*y on {x + y <= 1/2}; the search must subdivide."""

    return RobustRiskPolynomial(
        coordinates=(COORDINATE_X, COORDINATE_Y),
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


def clone_node(node):
    """Return a structurally identical partition with distinct nodes."""

    if node.children is None:
        return replace(node)

    return replace(
        node,
        children=(
            clone_node(node.children[0]),
            clone_node(node.children[1]),
        ),
    )


def clone_certificate(certificate):
    return replace(certificate, root=clone_node(certificate.root))


def first_bounded_leaf(certificate):
    stack = [certificate.root]

    while stack:
        node = stack.pop()

        if node.children is None:
            if node.upper_bound is not None:
                return node
            continue

        stack.extend(node.children)

    raise AssertionError("certificate has no bounded leaf")


class TestAdversarialCertificateCorpus(unittest.TestCase):
    def setUp(self) -> None:
        self.polynomial = make_polynomial()
        self.certificate = maximize_robust_risk(
            self.polynomial,
            Fraction(1, 1000),
        )
        self.assertIsNotNone(self.certificate.root.children)

    def _corpus(
        self,
    ) -> list[
        tuple[
            str,
            RobustRiskPolynomial,
            Any,
            type[BaseException],
            str,
        ]
    ]:
        polynomial = self.polynomial
        certificate = self.certificate
        cases: list[
            tuple[
                str,
                RobustRiskPolynomial,
                Any,
                type[BaseException],
                str,
            ]
        ] = []

        def add(
            name: str,
            mutated_polynomial: RobustRiskPolynomial,
            mutated_certificate: Any,
            expected: type[BaseException],
            pattern: str,
        ) -> None:
            cases.append(
                (
                    name,
                    mutated_polynomial,
                    mutated_certificate,
                    expected,
                    pattern,
                )
            )

        def mutate_polynomial(**changes) -> RobustRiskPolynomial:
            clone = RobustRiskPolynomial(
                coordinates=polynomial.coordinates,
                probability_coefficients=(
                    polynomial.probability_coefficients
                ),
                deviation_coefficients=(
                    polynomial.deviation_coefficients
                ),
                gamma_u=polynomial.gamma_u,
            )

            for name, value in changes.items():
                object.__setattr__(clone, name, value)

            return clone

        def mutate_root(**changes):
            clone = clone_certificate(certificate)
            root = clone.root

            for name, value in changes.items():
                object.__setattr__(root, name, value)

            return clone

        def mutate_certificate(**changes):
            clone = clone_certificate(certificate)

            for name, value in changes.items():
                object.__setattr__(clone, name, value)

            return clone

        add(
            "missing deviation coefficient",
            mutate_polynomial(
                deviation_coefficients=(Fraction(0), Fraction(1))
            ),
            certificate,
            ValueError,
            "2\\*\\*N",
        )
        add(
            "floating coefficient",
            mutate_polynomial(
                deviation_coefficients=(0.0, 0.0, 0.0, 1.0)
            ),
            certificate,
            TypeError,
            "only Fractions",
        )
        add(
            "missing coordinate",
            mutate_polynomial(
                coordinates=(COORDINATE_X, COORDINATE_X)
            ),
            certificate,
            ValueError,
            "coordinates must be unique",
        )
        add(
            "budget outside the domain",
            mutate_polynomial(gamma_u=Fraction(5)),
            certificate,
            ValueError,
            "outside",
        )
        add(
            "wrong polynomial digest",
            polynomial,
            replace(certificate, polynomial_sha256="0" * 64),
            ValueError,
            "identity does not match",
        )
        add(
            "wrong coordinate order",
            polynomial,
            replace(
                certificate,
                coordinate_order=tuple(
                    reversed(polynomial.coordinates)
                ),
            ),
            ValueError,
            "coordinate order",
        )
        add(
            "witness outside the unit box",
            polynomial,
            replace(
                certificate,
                witness_deviations=(Fraction(2), Fraction(0)),
            ),
            ValueError,
            "outside the unit box",
        )
        add(
            "witness over budget",
            polynomial,
            replace(
                certificate,
                witness_deviations=(Fraction(1), Fraction(1)),
            ),
            ValueError,
            "exceeds gamma_u",
        )
        add(
            "witness risk below the reported lower bound",
            polynomial,
            replace(
                certificate,
                witness_deviations=(
                    Fraction(1, 2),
                    Fraction(0),
                ),
            ),
            ValueError,
            "does not match its lower bound",
        )
        corrupt_bound = clone_certificate(certificate)
        bounded_leaf = first_bounded_leaf(corrupt_bound)
        object.__setattr__(
            bounded_leaf,
            "upper_bound",
            bounded_leaf.upper_bound + Fraction(1, 1000),
        )
        add(
            "incorrect leaf bound",
            polynomial,
            corrupt_bound,
            ValueError,
            "corner upper bound",
        )
        add(
            "missing children",
            polynomial,
            mutate_root(children=None),
            ValueError,
            "split node is malformed",
        )
        self_referential = clone_certificate(certificate)
        self_referential_root = self_referential.root
        object.__setattr__(
            self_referential_root,
            "children",
            (self_referential_root, self_referential_root),
        )
        add(
            "self-referential children",
            polynomial,
            self_referential,
            ValueError,
            "without shared nodes or cycles",
        )
        add(
            "negative split index",
            polynomial,
            mutate_root(split_coordinate_index=-1),
            ValueError,
            "split index",
        )
        add(
            "non-rational split value",
            polynomial,
            mutate_root(split_value=0.5),
            TypeError,
            "split value",
        )
        add(
            "unsupported status",
            polynomial,
            mutate_certificate(status="optimal"),
            ValueError,
            "invalid status",
        )
        add(
            "unsupported reason",
            polynomial,
            mutate_certificate(termination_reason="finished"),
            ValueError,
            "invalid termination reason",
        )
        add(
            "zero tolerance",
            polynomial,
            mutate_certificate(absolute_tolerance=Fraction(0)),
            ValueError,
            "absolute tolerance",
        )

        return cases

    def test_corpus_is_rejected_case_by_case(self):
        for (
            name,
            polynomial,
            certificate,
            expected,
            pattern,
        ) in self._corpus():
            with self.subTest(case=name):
                with self.assertRaisesRegex(expected, pattern):
                    verify_robust_risk_certificate(
                        polynomial,
                        certificate,
                    )

    def test_corpus_cycles_are_rejected_independently(self):
        certificate = clone_certificate(self.certificate)
        root = certificate.root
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

    def test_corpus_exceeds_a_verification_limit_as_a_limit(self):
        with self.assertRaises(CertificateVerificationLimitError):
            verify_robust_risk_certificate(
                self.polynomial,
                self.certificate,
                max_certificate_nodes=1,
            )


if __name__ == "__main__":
    unittest.main()

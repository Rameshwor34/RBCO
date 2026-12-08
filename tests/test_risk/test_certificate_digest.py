"""Digest identity for certificates over the canonical encoding.

The digest exists so two proofs can be compared without comparing trees.
That claim needs three things to hold:

1. the same proof always hashes to the same value, including across a
   lossless encode/decode round trip;
2. any change to a semantically distinct field changes the digest;
3. hashing a deep search tree does not recurse, so it cannot fail on a
   partition that the verifier itself walks iteratively.

The digest records the proof; it does not verify it. Validity is still
``verify_robust_risk_certificate``'s job, which the encoding tests cover.
"""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
import hashlib
import json
import unittest

from rbco.risk.robust_certificate import (
    BernsteinPartitionNode,
    RobustRiskOptimizationCertificate,
    certificate_from_dict,
    certificate_from_json,
    certificate_sha256,
    certificate_to_dict,
    certificate_to_json,
)
from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.risk.robust_optimizer import maximize_robust_risk
from rbco.uncertainty.types import EdgeTimeCoordinate

COORDINATE_X = EdgeTimeCoordinate("edge-x", 0)
COORDINATE_Y = EdgeTimeCoordinate("edge-y", 0)
TOLERANCE = Fraction(1, 1000)


def one_coordinate_polynomial() -> RobustRiskPolynomial:
    return RobustRiskPolynomial(
        coordinates=(COORDINATE_X,),
        probability_coefficients=(Fraction(0), Fraction(1)),
        deviation_coefficients=(Fraction(0), Fraction(1)),
        gamma_u=Fraction(1),
    )


def bilinear_polynomial() -> RobustRiskPolynomial:
    """f(x, y) = x*y on {x + y <= 1/2}; the search must subdivide."""

    coefficients = (
        Fraction(0),
        Fraction(0),
        Fraction(0),
        Fraction(1),
    )
    return RobustRiskPolynomial(
        coordinates=(COORDINATE_X, COORDINATE_Y),
        probability_coefficients=coefficients,
        deviation_coefficients=coefficients,
        gamma_u=Fraction(1, 2),
    )


def status_cases() -> tuple[tuple[str, RobustRiskOptimizationCertificate], ...]:
    """One certificate per termination status reachable from the API."""

    return (
        (
            "one coordinate, exact",
            maximize_robust_risk(
                one_coordinate_polynomial(),
                TOLERANCE,
                max_coordinates=1,
            ),
        ),
        (
            "bilinear, epsilon",
            maximize_robust_risk(bilinear_polynomial(), TOLERANCE),
        ),
        (
            "bilinear, resource limited",
            maximize_robust_risk(
                bilinear_polynomial(),
                TOLERANCE,
                max_nodes=1,
            ),
        ),
    )


def deep_certificate(depth: int, deepest_bound: Fraction):
    """A chain of ``depth`` splits, each pruning its left child."""

    node = BernsteinPartitionNode(
        split_coordinate_index=None,
        split_value=None,
        children=None,
        leaf_kind="gap_pruned",
        upper_bound=deepest_bound,
    )

    for level in range(depth):
        node = BernsteinPartitionNode(
            split_coordinate_index=level % 2,
            split_value=Fraction(level + 1, 2 * depth + 2),
            children=(
                BernsteinPartitionNode(
                    split_coordinate_index=None,
                    split_value=None,
                    children=None,
                    leaf_kind="infeasible",
                    upper_bound=None,
                ),
                node,
            ),
            leaf_kind=None,
            upper_bound=None,
        )

    return RobustRiskOptimizationCertificate(
        algorithm_version="bernstein-bnb-v1",
        arithmetic_model="exact-fraction",
        polynomial_sha256="0" * 64,
        coordinate_order=(COORDINATE_X, COORDINATE_Y),
        absolute_tolerance=Fraction(1, 1000),
        max_nodes=depth + 1,
        max_coordinates=2,
        root=node,
        witness_deviations=(Fraction(0), Fraction(0)),
        lower_bound=Fraction(0),
        upper_bound=max(Fraction(0), deepest_bound),
        explored_boxes=2 * depth + 1,
        pruned_infeasible_boxes=depth,
        pruned_by_bound_boxes=1,
        resource_limited_boxes=0,
        subdivisions=depth,
        status="resource_limit",
        termination_reason="max_nodes",
    )


class TestCertificateDigest(unittest.TestCase):
    def test_digest_is_the_sha256_of_the_canonical_text(self):
        for name, certificate in status_cases():
            with self.subTest(case=name):
                text = certificate_to_json(certificate)

                self.assertEqual(
                    certificate_sha256(certificate),
                    hashlib.sha256(text.encode("ascii")).hexdigest(),
                )
                digest = certificate_sha256(certificate)
                self.assertEqual(len(digest), 64)
                self.assertEqual(digest, digest.lower())
                self.assertTrue(
                    all(character in "0123456789abcdef" for character in digest)
                )

    def test_repeated_search_produces_one_digest(self):
        """The search is deterministic, so the same proof is the same bytes."""

        first = maximize_robust_risk(bilinear_polynomial(), TOLERANCE)
        second = maximize_robust_risk(bilinear_polynomial(), TOLERANCE)

        self.assertEqual(
            certificate_sha256(first),
            certificate_sha256(second),
        )

    def test_digest_survives_a_round_trip(self):
        for name, certificate in status_cases():
            with self.subTest(case=name):
                expected = certificate_sha256(certificate)

                self.assertEqual(
                    certificate_sha256(
                        certificate_from_json(certificate_to_json(certificate))
                    ),
                    expected,
                )
                self.assertEqual(
                    certificate_sha256(
                        certificate_from_dict(certificate_to_dict(certificate))
                    ),
                    expected,
                )

    def test_every_distinct_field_changes_the_digest(self):
        certificate = maximize_robust_risk(bilinear_polynomial(), TOLERANCE)
        baseline = certificate_sha256(certificate)

        self.assertGreater(certificate.optimality_gap, 0)

        mutations = {
            "witness_deviations": (Fraction(0), Fraction(0)),
            "absolute_tolerance": Fraction(1, 999),
            "max_nodes": certificate.max_nodes + 1,
            "max_coordinates": certificate.max_coordinates + 1,
            "polynomial_sha256": "1" * 64,
            "coordinate_order": (COORDINATE_Y, COORDINATE_X),
            "lower_bound": (
                certificate.lower_bound + certificate.upper_bound
            ) / 2,
            "upper_bound": certificate.upper_bound + TOLERANCE,
            "explored_boxes": certificate.explored_boxes + 1,
            "pruned_infeasible_boxes": (
                certificate.pruned_infeasible_boxes + 1
            ),
            "pruned_by_bound_boxes": certificate.pruned_by_bound_boxes + 1,
            "resource_limited_boxes": certificate.resource_limited_boxes + 1,
            "subdivisions": certificate.subdivisions + 1,
            "status": "exact_optimum",
            "termination_reason": "bounds_equal",
            "root": BernsteinPartitionNode(
                split_coordinate_index=None,
                split_value=None,
                children=None,
                leaf_kind="gap_pruned",
                upper_bound=certificate.upper_bound,
            ),
        }

        digests = {}

        for field, value in mutations.items():
            mutated = replace(certificate, **{field: value})
            digest = certificate_sha256(mutated)

            with self.subTest(field=field):
                self.assertNotEqual(digest, baseline)
                self.assertNotIn(
                    digest,
                    digests.values(),
                    f"{field} collides with {sorted(digests)}",
                )

            digests[field] = digest

    def test_digest_of_a_deep_partition_does_not_recurse(self):
        depth = 1500

        certificate = deep_certificate(depth, Fraction(1, 4))

        self.assertEqual(certificate.subdivisions, depth)
        self.assertEqual(certificate.explored_boxes, 2 * depth + 1)

        digest = certificate_sha256(certificate)
        rebuilt = deep_certificate(depth, Fraction(1, 4))

        # Comparing the decoded records with ``==`` would recurse; the
        # digest is the depth-independent way to say "same proof".
        self.assertEqual(digest, certificate_sha256(rebuilt))
        self.assertEqual(
            digest,
            certificate_sha256(certificate_from_json(certificate_to_json(certificate))),
        )

        changed = certificate_sha256(
            deep_certificate(depth, Fraction(1, 3))
        )

        self.assertNotEqual(changed, digest)

    def test_non_certificate_inputs_are_rejected(self):
        for value in (None, {}, certificate_to_dict(status_cases()[0][1])):
            with self.subTest(value=type(value).__name__):
                with self.assertRaises(TypeError):
                    certificate_sha256(value)

    def test_encoding_is_independent_of_key_order(self):
        """Canonical JSON sorts keys, so digest identity is not incidental."""

        certificate = maximize_robust_risk(bilinear_polynomial(), TOLERANCE)
        payload = certificate_to_dict(certificate)
        shuffled = dict(reversed(list(payload.items())))

        self.assertEqual(
            json.dumps(payload, sort_keys=True, separators=(",", ":")),
            json.dumps(shuffled, sort_keys=True, separators=(",", ":")),
        )
        self.assertEqual(
            certificate_sha256(certificate_from_dict(shuffled)),
            certificate_sha256(certificate),
        )


if __name__ == "__main__":
    unittest.main()

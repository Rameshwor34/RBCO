"""Losslessness and tamper resistance of the certificate encoding.

The encoding is only useful as evidence if three things hold:

1. a decoded certificate is the same proof - it re-verifies under the
   partition verifier, covers the unit box exactly, and its leaf bounds
   still pass the independent interval cross-check;
2. the encoding is canonical, so the same proof always produces the same
   bytes and two encodings can be compared without comparing trees;
3. a corrupted payload is rejected rather than silently accepted.

The deep-partition case is deliberately structural: the encoding itself is
depth-independent, but comparing two decoded certificates with ``==`` walks
the tree recursively, so depth is checked on the encoded form instead.
"""

from __future__ import annotations

from fractions import Fraction
import json
import unittest

from rbco.risk.interval_bounds import check_leaf_bounds
from rbco.risk.partition_audit import audit_partition_coverage
from rbco.risk.robust_certificate import (
    BernsteinPartitionNode,
    RobustRiskOptimizationCertificate,
    certificate_from_dict,
    certificate_from_json,
    certificate_to_dict,
    certificate_to_json,
    robust_polynomial_sha256,
    verify_robust_risk_certificate,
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


def cases():
    """One certificate per termination status reachable from the API."""

    return (
        (
            "one coordinate, exact",
            one_coordinate_polynomial(),
            maximize_robust_risk(
                one_coordinate_polynomial(),
                TOLERANCE,
                max_coordinates=1,
            ),
        ),
        (
            "bilinear, epsilon",
            bilinear_polynomial(),
            maximize_robust_risk(bilinear_polynomial(), TOLERANCE),
        ),
        (
            "bilinear, resource limited",
            bilinear_polynomial(),
            maximize_robust_risk(
                bilinear_polynomial(),
                TOLERANCE,
                max_nodes=1,
            ),
        ),
    )


def payload_copy(certificate) -> dict:
    """Return a fresh, JSON-shaped copy of the certificate encoding."""

    return json.loads(json.dumps(certificate_to_dict(certificate)))


def first_leaf(payload: dict, kind: str) -> dict:
    for entry in payload["partition"]:
        if entry["kind"] == kind:
            return entry

    raise AssertionError(f"the payload has no {kind!r} leaf")


def deep_partition(depth: int) -> BernsteinPartitionNode:
    """A chain of ``depth`` nested splits; each level prunes its left child."""

    node = BernsteinPartitionNode(
        split_coordinate_index=None,
        split_value=None,
        children=None,
        leaf_kind="infeasible",
        upper_bound=None,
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
                    leaf_kind="gap_pruned",
                    upper_bound=Fraction(0),
                ),
                node,
            ),
            leaf_kind=None,
            upper_bound=None,
        )

    return node


class TestRoundTrip(unittest.TestCase):
    def test_every_status_round_trips_through_both_encodings(self):
        statuses = set()

        for label, _, certificate in cases():
            statuses.add(certificate.status)

            with self.subTest(case=label):
                payload = certificate_to_dict(certificate)
                self.assertEqual(
                    certificate_from_dict(payload).status,
                    certificate.status,
                )
                self.assertEqual(
                    certificate_from_dict(payload),
                    certificate,
                )
                self.assertEqual(
                    certificate_from_json(certificate_to_json(certificate)),
                    certificate,
                )
                self.assertEqual(
                    certificate_to_dict(certificate_from_dict(payload)),
                    payload,
                )

        self.assertEqual(
            statuses,
            {"exact_optimum", "epsilon_optimal", "resource_limit"},
        )

    def test_decoded_certificates_are_re_verified_independently(self):
        for label, polynomial, certificate in cases():
            with self.subTest(case=label):
                decoded = certificate_from_json(
                    certificate_to_json(certificate)
                )

                verify_robust_risk_certificate(polynomial, decoded)

                coverage = audit_partition_coverage(decoded)
                self.assertTrue(coverage.is_complete_partition)
                self.assertEqual(coverage.total_volume, Fraction(1))
                self.assertEqual(
                    coverage.leaf_count + coverage.split_count,
                    decoded.explored_boxes,
                )

                bounds = check_leaf_bounds(polynomial, decoded)
                self.assertTrue(bounds.is_sound)
                self.assertEqual(
                    bounds.checked_leaves,
                    decoded.pruned_by_bound_boxes
                    + decoded.resource_limited_boxes,
                )

    def test_decoding_does_not_re_establish_the_proof(self):
        # A decoded certificate is a record. If the payload's witness is
        # sound but its reported bounds are not, the decoder must not be the
        # only gate: the partition verifier still rejects it.
        polynomial = bilinear_polynomial()
        certificate = maximize_robust_risk(polynomial, TOLERANCE)
        payload = payload_copy(certificate)
        payload["lower_bound"] = [0, 1]

        decoded = certificate_from_dict(payload)
        self.assertEqual(decoded.lower_bound, Fraction(0))

        with self.assertRaises(ValueError):
            verify_robust_risk_certificate(polynomial, decoded)


class TestCanonicalForm(unittest.TestCase):
    def test_json_text_is_canonical_and_stable(self):
        for label, _, certificate in cases():
            with self.subTest(case=label):
                text = certificate_to_json(certificate)
                self.assertEqual(
                    text,
                    json.dumps(
                        certificate_to_dict(certificate),
                        ensure_ascii=True,
                        separators=(",", ":"),
                        sort_keys=True,
                    ),
                )
                self.assertNotIn(", ", text)
                self.assertNotIn(": ", text)
                self.assertEqual(text, certificate_to_json(certificate))

    def test_every_exact_value_is_an_integer_pair(self):
        payload = payload_copy(maximize_robust_risk(bilinear_polynomial(), TOLERANCE))

        for name in (
            "absolute_tolerance",
            "lower_bound",
            "upper_bound",
        ):
            with self.subTest(field=name):
                value = payload[name]
                self.assertIsInstance(value, list)
                self.assertEqual(len(value), 2)
                self.assertTrue(all(type(part) is int for part in value))

        for entry in payload["partition"]:
            if entry["kind"] == "split":
                self.assertEqual(len(entry["value"]), 2)
            elif entry["kind"] != "infeasible":
                self.assertEqual(len(entry["bound"]), 2)

    def test_partition_indices_are_pre_order_and_referenced_once(self):
        payload = payload_copy(maximize_robust_risk(bilinear_polynomial(), TOLERANCE))
        partition = payload["partition"]
        referenced = [0] * len(partition)

        self.assertEqual(partition[0]["kind"], "split")

        for index, entry in enumerate(partition):
            if entry["kind"] != "split":
                continue

            for child in entry["children"]:
                self.assertGreater(child, index)
                referenced[child] += 1

        self.assertEqual(referenced[0], 0)
        self.assertTrue(all(count == 1 for count in referenced[1:]))


class TestDeepPartitions(unittest.TestCase):
    def test_depth_does_not_affect_encoding(self):
        polynomial = bilinear_polynomial()
        deep = RobustRiskOptimizationCertificate(
            algorithm_version="bernstein-bnb-v1",
            arithmetic_model="exact-fraction",
            polynomial_sha256=robust_polynomial_sha256(polynomial),
            coordinate_order=polynomial.coordinates,
            absolute_tolerance=TOLERANCE,
            max_nodes=1 << 20,
            max_coordinates=2,
            root=deep_partition(2000),
            witness_deviations=(Fraction(0), Fraction(0)),
            lower_bound=Fraction(0),
            upper_bound=Fraction(0),
            explored_boxes=4001,
            pruned_infeasible_boxes=1,
            pruned_by_bound_boxes=2000,
            resource_limited_boxes=0,
            subdivisions=2000,
            status="exact_optimum",
            termination_reason="bounds_equal",
        )

        payload = certificate_to_dict(deep)
        self.assertEqual(len(payload["partition"]), 4001)
        self.assertEqual(certificate_to_dict(certificate_from_dict(payload)), payload)

        text = certificate_to_json(deep)
        self.assertEqual(certificate_to_json(certificate_from_json(text)), text)


class TestTamperRejection(unittest.TestCase):
    def setUp(self) -> None:
        self.polynomial = bilinear_polynomial()
        self.certificate = maximize_robust_risk(self.polynomial, TOLERANCE)

    def mutated(self, mutate) -> dict:
        payload = payload_copy(self.certificate)
        mutate(payload)
        return payload

    def test_rejections(self):
        def drop_status(payload):
            del payload["status"]

        def add_field(payload):
            payload["extra"] = 1

        def float_bound(payload):
            payload["partition"][0]["value"] = [1.5, 2]

        def reducible_fraction(payload):
            payload["lower_bound"] = [2, 4]

        def negative_denominator(payload):
            payload["upper_bound"] = [1, -2]

        def boolean_count(payload):
            payload["max_nodes"] = True

        def boolean_time_index(payload):
            payload["coordinate_order"][0][1] = True

        def string_time_index(payload):
            payload["coordinate_order"][0][1] = "0"

        def unknown_leaf_kind(payload):
            first_leaf(payload, "gap_pruned")["kind"] = "pruned"

        def infeasible_leaf_with_bound(payload):
            entry = first_leaf(payload, "infeasible")
            entry["bound"] = [0, 1]

        def self_referencing_root(payload):
            payload["partition"][0]["children"] = [0, 1]

        def shared_child(payload):
            children = payload["partition"][0]["children"]
            payload["partition"][0]["children"] = [children[0], children[0]]

        def unreachable_node(payload):
            payload["partition"].append({"kind": "infeasible"})

        def missing_witness_value(payload):
            payload["witness_deviations"] = payload["witness_deviations"][:1]

        def leaf_as_list(payload):
            payload["partition"][1] = [payload["partition"][1]]

        table = (
            ("missing field", drop_status, ValueError, "Missing"),
            ("unexpected field", add_field, ValueError, "unexpected"),
            ("rounded bound", float_bound, TypeError, "exact integer pair"),
            ("reducible fraction", reducible_fraction, ValueError, "lowest terms"),
            ("negative denominator", negative_denominator, ValueError, "positive denominator"),
            ("boolean count", boolean_count, TypeError, "cannot be Boolean"),
            ("boolean time index", boolean_time_index, TypeError, "cannot be Boolean"),
            ("string time index", string_time_index, TypeError, "must be an integer"),
            ("unknown leaf kind", unknown_leaf_kind, ValueError, "unrecognized kind"),
            ("bounded infeasible leaf", infeasible_leaf_with_bound, ValueError, "unexpected fields"),
            ("self-referencing root", self_referencing_root, ValueError, "later node"),
            ("shared child", shared_child, ValueError, "referenced exactly once"),
            ("unreachable node", unreachable_node, ValueError, "referenced exactly once"),
            ("missing witness value", missing_witness_value, ValueError, "Witness"),
            ("leaf given as a list", leaf_as_list, TypeError, "must be an object"),
        )

        for label, mutate, expected, pattern in table:
            with self.subTest(case=label):
                with self.assertRaisesRegex(expected, pattern):
                    certificate_from_dict(self.mutated(mutate))

    def test_non_mapping_payload_is_rejected(self):
        with self.assertRaises(TypeError):
            certificate_from_dict([])

        with self.assertRaises(TypeError):
            certificate_from_dict(certificate_to_json(self.certificate))

    def test_duplicate_json_keys_are_rejected(self):
        text = certificate_to_json(self.certificate)
        duplicated = '{"status":"epsilon_optimal",' + text[1:]

        with self.assertRaisesRegex(ValueError, "repeats the key"):
            certificate_from_json(duplicated)

    def test_invalid_json_text_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "not valid JSON"):
            certificate_from_json("{\"status\": ")

    def test_empty_partition_is_rejected(self):
        payload = payload_copy(self.certificate)
        payload["partition"] = []

        with self.assertRaises(TypeError):
            certificate_from_dict(payload)


if __name__ == "__main__":
    unittest.main()

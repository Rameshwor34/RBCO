"""Strict canonical deserialization tests for uncertainty sets."""

from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import unittest

from rbco.uncertainty import serialization
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)


def make_set() -> BudgetedProbabilityUncertaintySet:
    return BudgetedProbabilityUncertaintySet(
        {
            EdgeTimeCoordinate("first", 0): 0.5,
            EdgeTimeCoordinate("second", 1): Fraction(1, 4),
        },
        {
            EdgeTimeCoordinate("first", 0): 1.0,
            EdgeTimeCoordinate("second", 1): 0.75,
        },
        Fraction(2, 3),
    )


def canonical() -> dict:
    return serialization.to_canonical_dict(make_set())


class TestRoundTrip(unittest.TestCase):
    def test_dictionary_round_trip_is_exact(self):
        original = make_set()
        restored = serialization.from_canonical_dict(
            serialization.to_canonical_dict(original)
        )

        self.assertEqual(restored.coordinates, original.coordinates)
        self.assertEqual(
            dict(restored.nominal_probabilities),
            dict(original.nominal_probabilities),
        )
        self.assertEqual(
            dict(restored.upper_probabilities),
            dict(original.upper_probabilities),
        )
        self.assertEqual(restored.exact_gamma_u, Fraction(2, 3))
        self.assertEqual(restored.gamma_u, original.gamma_u)

    def test_json_round_trip_is_exact(self):
        original = make_set()
        restored = serialization.from_canonical_json(
            serialization.to_canonical_json(original)
        )

        self.assertEqual(
            serialization.to_canonical_dict(restored),
            serialization.to_canonical_dict(original),
        )
        self.assertEqual(
            serialization.canonical_sha256(restored),
            serialization.canonical_sha256(original),
        )

    def test_empty_set_round_trips(self):
        empty = BudgetedProbabilityUncertaintySet({}, {}, 0)
        restored = serialization.from_canonical_dict(
            serialization.to_canonical_dict(empty)
        )

        self.assertEqual(restored.size, 0)
        self.assertEqual(restored.exact_gamma_u, Fraction(0))

    def test_error_on_bad_json(self):
        with self.assertRaisesRegex(ValueError, "Invalid canonical JSON"):
            serialization.from_canonical_json("{")


class TestStrictRejection(unittest.TestCase):
    def assert_rejected(self, mutate, expected, pattern):
        payload = deepcopy(canonical())
        mutate(payload)

        with self.subTest(pattern=pattern):
            with self.assertRaisesRegex(expected, pattern):
                serialization.from_canonical_dict(payload)

    def test_unknown_schema_version_is_rejected(self):
        self.assert_rejected(
            lambda payload: payload.__setitem__("schema", "v2"),
            ValueError,
            "Unsupported uncertainty schema",
        )

    def test_missing_and_extra_top_level_keys_are_rejected(self):
        self.assert_rejected(
            lambda payload: payload.pop("gamma_u"),
            ValueError,
            "Missing: \\['gamma_u'\\]",
        )
        self.assert_rejected(
            lambda payload: payload.__setitem__("extra", 1),
            ValueError,
            "unexpected: \\['extra'\\]",
        )

    def test_duplicate_coordinates_are_rejected(self):
        def duplicate(payload):
            payload["coordinates"][1] = dict(payload["coordinates"][0])

        self.assert_rejected(
            duplicate,
            ValueError,
            "duplicates",
        )

    def test_malformed_rational_pairs_are_rejected(self):
        self.assert_rejected(
            lambda payload: payload["gamma_u"].__setitem__(
                "denominator", 0
            ),
            ValueError,
            "denominator must be positive",
        )
        self.assert_rejected(
            lambda payload: payload["gamma_u"].__setitem__(
                "numerator", True
            ),
            TypeError,
            "must be an integer",
        )
        self.assert_rejected(
            lambda payload: payload["gamma_u"].pop("denominator"),
            ValueError,
            "invalid key set",
        )

    def test_probability_list_length_must_match(self):
        self.assert_rejected(
            lambda payload: payload["nominal_probabilities"].pop(),
            ValueError,
            "one entry per coordinate",
        )

    def test_probabilities_must_lie_in_the_unit_interval(self):
        self.assert_rejected(
            lambda payload: payload["nominal_probabilities"][0].__setitem__(
                "numerator", 3
            ),
            ValueError,
            "must lie in \\[0, 1\\]",
        )

    def test_upper_below_nominal_is_rejected(self):
        def lower_upper(payload):
            payload["upper_probabilities"][0] = {
                "numerator": 0,
                "denominator": 1,
            }

        self.assert_rejected(
            lower_upper,
            ValueError,
            "greater than or equal",
        )

    def test_coordinate_entry_shape_is_validated(self):
        self.assert_rejected(
            lambda payload: payload["coordinates"][0].__setitem__(
                "time_index", True
            ),
            TypeError,
            "time_index must be an integer",
        )
        self.assert_rejected(
            lambda payload: payload["coordinates"][0].__setitem__(
                "edge_id", ""
            ),
            ValueError,
            "edge_id",
        )
        self.assert_rejected(
            lambda payload: payload["coordinates"][0].__setitem__(
                "extra", 1
            ),
            ValueError,
            "invalid key set",
        )

    def test_budget_outside_the_domain_is_rejected(self):
        self.assert_rejected(
            lambda payload: payload.__setitem__(
                "gamma_u",
                {"numerator": 10, "denominator": 1},
            ),
            ValueError,
            "0 <= gamma_u <= N",
        )

    def test_non_mapping_payloads_are_rejected(self):
        with self.assertRaises(TypeError):
            serialization.from_canonical_dict([])
        with self.assertRaises(TypeError):
            serialization.from_canonical_json(5)


if __name__ == "__main__":
    unittest.main()

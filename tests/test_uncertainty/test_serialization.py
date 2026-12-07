"""Canonical exact serialization tests for uncertainty sets."""

from __future__ import annotations

from fractions import Fraction
import json
import unittest

from rbco.uncertainty import serialization
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)


def make_set() -> BudgetedProbabilityUncertaintySet:
    return BudgetedProbabilityUncertaintySet(
        {
            EdgeTimeCoordinate("second-edge", 1): 0.25,
            EdgeTimeCoordinate("first-edge", 0): 0.5,
            EdgeTimeCoordinate("third-edge", 2): 0.0,
        },
        {
            EdgeTimeCoordinate("second-edge", 1): 0.75,
            EdgeTimeCoordinate("first-edge", 0): 1.0,
            EdgeTimeCoordinate("third-edge", 2): 0.5,
        },
        Fraction(2, 3),
    )


class TestCanonicalDictionary(unittest.TestCase):
    def test_coordinates_are_in_canonical_order(self):
        payload = serialization.to_canonical_dict(make_set())

        self.assertEqual(
            payload["coordinates"],
            [
                {"edge_id": "first-edge", "time_index": 0},
                {"edge_id": "second-edge", "time_index": 1},
                {"edge_id": "third-edge", "time_index": 2},
            ],
        )

    def test_probabilities_are_exact_binary_rationals(self):
        payload = serialization.to_canonical_dict(make_set())

        self.assertEqual(
            payload["nominal_probabilities"][0],
            {"numerator": 1, "denominator": 2},
        )
        self.assertEqual(
            payload["upper_probabilities"][1],
            {"numerator": 3, "denominator": 4},
        )

    def test_budget_keeps_the_callers_rational_value(self):
        payload = serialization.to_canonical_dict(make_set())

        self.assertEqual(
            payload["gamma_u"],
            {"numerator": 2, "denominator": 3},
        )

    def test_schema_version_is_recorded(self):
        payload = serialization.to_canonical_dict(make_set())

        self.assertEqual(payload["schema"], serialization.SCHEMA_VERSION)

    def test_json_is_deterministic_and_ascii(self):
        uncertainty = make_set()
        first = serialization.to_canonical_json(uncertainty)
        second = serialization.to_canonical_json(uncertainty)

        self.assertEqual(first, second)
        self.assertTrue(first.isascii())
        self.assertEqual(
            json.loads(first),
            serialization.to_canonical_dict(uncertainty),
        )

    def test_digest_is_stable_and_insensitive_to_insertion_order(self):
        first = make_set()
        second = BudgetedProbabilityUncertaintySet(
            {
                EdgeTimeCoordinate("third-edge", 2): 0.0,
                EdgeTimeCoordinate("first-edge", 0): 0.5,
                EdgeTimeCoordinate("second-edge", 1): 0.25,
            },
            {
                EdgeTimeCoordinate("third-edge", 2): 0.5,
                EdgeTimeCoordinate("first-edge", 0): 1.0,
                EdgeTimeCoordinate("second-edge", 1): 0.75,
            },
            Fraction(2, 3),
        )

        self.assertEqual(
            serialization.canonical_sha256(first),
            serialization.canonical_sha256(second),
        )
        self.assertEqual(len(serialization.canonical_sha256(first)), 64)

    def test_empty_set_serializes(self):
        empty = BudgetedProbabilityUncertaintySet({}, {}, 0)
        payload = serialization.to_canonical_dict(empty)

        self.assertEqual(payload["coordinates"], [])
        self.assertEqual(payload["nominal_probabilities"], [])
        self.assertEqual(payload["gamma_u"]["numerator"], 0)

    def test_wrong_type_is_rejected(self):
        with self.assertRaises(TypeError):
            serialization.to_canonical_dict({"schema": "x"})


if __name__ == "__main__":
    unittest.main()

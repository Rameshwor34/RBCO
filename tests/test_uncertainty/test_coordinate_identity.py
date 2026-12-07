"""Stable edge-time coordinate identity and canonical ordering."""

from __future__ import annotations

import unittest

from rbco.uncertainty import serialization
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
    coordinate_sort_key,
    sorted_coordinates,
)


class TestCoordinateEquality(unittest.TestCase):
    def test_same_edge_at_different_times_is_distinct(self):
        first = EdgeTimeCoordinate("edge", 0)
        second = EdgeTimeCoordinate("edge", 1)

        self.assertNotEqual(first, second)
        self.assertNotEqual(hash(first), hash(second))
        self.assertEqual(len({first, second}), 2)

    def test_different_edges_at_the_same_time_is_distinct(self):
        first = EdgeTimeCoordinate("edge-a", 0)
        second = EdgeTimeCoordinate("edge-b", 0)

        self.assertNotEqual(first, second)
        self.assertEqual(len({first, second}), 2)

    def test_equal_coordinates_hash_identically(self):
        first = EdgeTimeCoordinate("edge", 3)
        second = EdgeTimeCoordinate("edge", 3)

        self.assertEqual(first, second)
        self.assertEqual(hash(first), hash(second))
        self.assertEqual({first: "value"}[second], "value")

    def test_coordinates_are_immutable(self):
        coordinate = EdgeTimeCoordinate("edge", 0)

        with self.assertRaises(Exception):
            coordinate.edge_id = "other"

    def test_invalid_coordinates_are_rejected(self):
        with self.assertRaises(TypeError):
            EdgeTimeCoordinate(1, 0)
        with self.assertRaises(ValueError):
            EdgeTimeCoordinate("", 0)
        with self.assertRaises(ValueError):
            EdgeTimeCoordinate(" edge", 0)
        with self.assertRaises(ValueError):
            EdgeTimeCoordinate("edge", -1)
        with self.assertRaises(ValueError):
            EdgeTimeCoordinate("edge", True)
        with self.assertRaises(ValueError):
            EdgeTimeCoordinate("edge", 1.0)


class TestCanonicalOrdering(unittest.TestCase):
    def test_ordering_is_transition_first(self):
        coordinates = [
            EdgeTimeCoordinate("b", 1),
            EdgeTimeCoordinate("z", 0),
            EdgeTimeCoordinate("a", 1),
            EdgeTimeCoordinate("a", 0),
        ]
        ordered = sorted_coordinates(coordinates)

        self.assertEqual(
            [(item.time_index, item.edge_id) for item in ordered],
            [(0, "a"), (0, "z"), (1, "a"), (1, "b")],
        )

    def test_ordering_key_matches_sort_order(self):
        for coordinate in (
            EdgeTimeCoordinate("edge", 0),
            EdgeTimeCoordinate("edge", 4),
        ):
            self.assertEqual(
                coordinate_sort_key(coordinate),
                (coordinate.time_index, coordinate.edge_id),
            )

    def test_duplicates_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "unique"):
            sorted_coordinates(
                (
                    EdgeTimeCoordinate("edge", 0),
                    EdgeTimeCoordinate("edge", 0),
                )
            )

    def test_wrong_types_are_rejected(self):
        with self.assertRaises(TypeError):
            sorted_coordinates("edge")
        with self.assertRaises(TypeError):
            sorted_coordinates((("edge", 0),))
        with self.assertRaises(TypeError):
            coordinate_sort_key(("edge", 0))

    def test_uncertainty_set_uses_canonical_order(self):
        uncertainty = BudgetedProbabilityUncertaintySet(
            {
                EdgeTimeCoordinate("late", 1): 0.0,
                EdgeTimeCoordinate("early", 0): 0.0,
            },
            {
                EdgeTimeCoordinate("late", 1): 1.0,
                EdgeTimeCoordinate("early", 0): 1.0,
            },
            1.0,
        )

        self.assertEqual(
            uncertainty.coordinates,
            (
                EdgeTimeCoordinate("early", 0),
                EdgeTimeCoordinate("late", 1),
            ),
        )
        self.assertEqual(
            serialization.to_canonical_dict(uncertainty)["coordinates"],
            [
                {"edge_id": "early", "time_index": 0},
                {"edge_id": "late", "time_index": 1},
            ],
        )


if __name__ == "__main__":
    unittest.main()

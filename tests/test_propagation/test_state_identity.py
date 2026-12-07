"""Deterministic identity for the compromise-state representation.

The state is a pair of frozensets, so equality and hashing must not depend
on insertion order, and the ordered projections must be stable. These tests
pin that contract independently of the propagation engine.
"""

from __future__ import annotations

import unittest

from rbco.graphs.types import (
    GraphSnapshot,
    NetworkNode,
    NodeType,
    PropagationEdge,
)
from rbco.propagation.types import CompromiseState

OWNER = NetworkNode("owner", NodeType.AGENT, True, frozenset({"invoke"}))
SOURCE = NetworkNode("source", NodeType.AGENT, True)
MIDDLE = NetworkNode("middle", NodeType.TOOL, True)
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
NODES = (OWNER, SOURCE, MIDDLE, VAULT)


class TestSetBasedIdentity(unittest.TestCase):
    def test_equality_ignores_insertion_order(self):
        first = CompromiseState(
            frozenset({"source", "middle"}),
            frozenset({"source", "middle", "vault"}),
        )
        second = CompromiseState(
            frozenset({"middle", "source"}),
            frozenset({"vault", "source", "middle"}),
        )

        self.assertEqual(first, second)

    def test_hash_ignores_insertion_order(self):
        first = CompromiseState(
            frozenset({"source", "middle"}),
            frozenset({"source", "middle", "vault"}),
        )
        second = CompromiseState(
            frozenset({"middle", "source"}),
            frozenset({"vault", "middle", "source"}),
        )

        self.assertEqual(hash(first), hash(second))
        self.assertEqual(len({first, second}), 1)

    def test_states_differing_in_one_member_are_distinct(self):
        first = CompromiseState(
            frozenset({"source"}),
            frozenset({"source", "middle"}),
        )
        second = CompromiseState(
            frozenset({"source", "middle"}),
            frozenset({"source", "middle"}),
        )

        self.assertNotEqual(first, second)

    def test_state_is_usable_as_a_mapping_key(self):
        state = CompromiseState(
            frozenset({"source"}),
            frozenset({"source", "vault"}),
        )

        table = {state: "reachable"}

        self.assertEqual(table[state], "reachable")


class TestOrderedProjections(unittest.TestCase):
    def test_compromised_projection_is_sorted(self):
        state = CompromiseState(
            frozenset({"middle", "source"}),
            frozenset({"middle", "source", "vault"}),
        )

        self.assertEqual(state.sorted_compromised_node_ids, ("middle", "source"))

    def test_known_projection_is_sorted(self):
        state = CompromiseState(
            frozenset({"source"}),
            frozenset({"vault", "middle", "source", "owner"}),
        )

        self.assertEqual(
            state.sorted_known_eligible_node_ids,
            ("middle", "owner", "source", "vault"),
        )

    def test_projections_are_tuples_and_stable(self):
        state = CompromiseState(
            frozenset({"source", "middle"}),
            frozenset({"source", "middle"}),
        )

        first = state.sorted_compromised_node_ids
        second = state.sorted_compromised_node_ids

        self.assertIsInstance(first, tuple)
        self.assertEqual(first, second)

    def test_size_counts_compromised_members(self):
        state = CompromiseState(
            frozenset({"source", "middle"}),
            frozenset({"source", "middle", "vault"}),
        )

        self.assertEqual(state.size, 2)
        self.assertEqual(
            state.size,
            len(state.compromised_node_ids),
        )

    def test_empty_state_has_empty_projections(self):
        state = CompromiseState(frozenset(), frozenset({"vault"}))

        self.assertEqual(state.sorted_compromised_node_ids, ())
        self.assertEqual(state.size, 0)


class TestMembershipQuery(unittest.TestCase):
    def setUp(self):
        self.state = CompromiseState(
            frozenset({"source"}),
            frozenset({"source", "vault"}),
        )

    def test_compromised_member_is_true(self):
        self.assertTrue(self.state.is_compromised("source"))

    def test_known_but_uncompromised_member_is_false(self):
        self.assertFalse(self.state.is_compromised("vault"))

    def test_unknown_member_is_false(self):
        self.assertFalse(self.state.is_compromised("absent"))

    def test_non_string_query_is_rejected(self):
        with self.assertRaises(TypeError):
            self.state.is_compromised(1)

    def test_empty_query_is_rejected(self):
        with self.assertRaises(ValueError):
            self.state.is_compromised("")

    def test_padded_query_is_rejected(self):
        with self.assertRaises(ValueError):
            self.state.is_compromised(" source ")


class TestRepresentationInvariant(unittest.TestCase):
    def test_compromised_must_be_subset_of_known(self):
        with self.assertRaises(ValueError):
            CompromiseState(
                frozenset({"source"}),
                frozenset({"middle"}),
            )

    def test_initial_state_uses_the_snapshot_eligibility(self):
        edge = PropagationEdge("e0", "source", "vault", "invoke", "owner")
        snapshot = GraphSnapshot(0, NODES, (edge,), {"e0": 0.5})

        state = CompromiseState.initial(snapshot, {"source"})

        self.assertEqual(
            state.sorted_known_eligible_node_ids,
            ("middle", "owner", "source", "vault"),
        )
        self.assertEqual(state.sorted_compromised_node_ids, ("source",))


if __name__ == "__main__":
    unittest.main()

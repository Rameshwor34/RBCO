"""Regression tests that distinguish synchronous from asynchronous spread.

Every propagation decision in one transition reads the state at the
beginning of that transition. Edge order therefore cannot matter, and a
node compromised during a transition cannot propagate again in the same
transition. These tests pin those two consequences.
"""

from __future__ import annotations

import random
import unittest

from rbco.allocations.types import (
    CapabilityAllocation,
    CapabilityAllocationSchedule,
)
from rbco.graphs.types import (
    GraphSequence,
    GraphSnapshot,
    NetworkNode,
    NodeType,
    PropagationEdge,
)
from rbco.propagation.engine import transition
from rbco.propagation.types import CompromiseState

OWNER = NetworkNode("owner", NodeType.AGENT, True, frozenset({"invoke"}))
SOURCE = NetworkNode("source", NodeType.AGENT, True)
TOOL = NetworkNode("tool", NodeType.TOOL, True)
SECOND = NetworkNode("second", NodeType.TOOL, True)
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
NODES = (OWNER, SOURCE, TOOL, SECOND, VAULT)
GRANTED = CapabilityAllocation({("owner", "invoke")})


def edge(edge_id: str, source_id: str, target_id: str) -> PropagationEdge:
    return PropagationEdge(
        edge_id, source_id, target_id, "invoke", "owner"
    )


def snapshot(edges) -> GraphSnapshot:
    return GraphSnapshot(
        0,
        NODES,
        edges,
        {item.edge_id: 0.5 for item in edges},
    )


def initial_state() -> CompromiseState:
    return CompromiseState(
        compromised_node_ids=frozenset({"source"}),
        known_eligible_node_ids=frozenset(
            node.node_id for node in NODES if node.compromise_eligible
        ),
    )


class TestBeginningStateSemantics(unittest.TestCase):
    def test_edge_order_does_not_change_the_result(self):
        edges = [
            edge("source-to-tool", "source", "tool"),
            edge("tool-to-vault", "tool", "vault"),
            edge("source-to-second", "source", "second"),
            edge("second-to-vault", "second", "vault"),
        ]
        outcomes = {item.edge_id: True for item in edges}
        state = initial_state()

        reference = transition(
            snapshot(tuple(edges)),
            GRANTED,
            state,
            outcomes,
        )

        rng = random.Random(4242)

        for _ in range(8):
            shuffled = list(edges)
            rng.shuffle(shuffled)
            result = transition(
                snapshot(tuple(shuffled)),
                GRANTED,
                state,
                outcomes,
            )
            self.assertEqual(
                result.compromised_node_ids,
                reference.compromised_node_ids,
            )

        # Only the two direct hops from the beginning state may fire.
        self.assertEqual(
            reference.compromised_node_ids,
            frozenset({"source", "tool", "second"}),
        )

    def test_a_newly_compromised_node_cannot_propagate_again(self):
        edges = (
            edge("source-to-tool", "source", "tool"),
            edge("tool-to-second", "tool", "second"),
            edge("second-to-vault", "second", "vault"),
        )
        result = transition(
            snapshot(edges),
            GRANTED,
            initial_state(),
            {item.edge_id: True for item in edges},
        )

        # tool becomes compromised during this transition, so it cannot
        # propagate to second, and second therefore cannot reach vault.
        self.assertEqual(
            result.compromised_node_ids,
            frozenset({"source", "tool"}),
        )

    def test_targets_are_added_once_regardless_of_edge_count(self):
        edges = (
            edge("first", "source", "tool"),
            edge("second", "source", "tool"),
        )
        result = transition(
            snapshot(edges),
            GRANTED,
            initial_state(),
            {"first": True, "second": False},
        )

        self.assertEqual(
            result.compromised_node_ids,
            frozenset({"source", "tool"}),
        )

    def test_failed_attempt_leaves_state_unchanged(self):
        edges = (edge("only", "source", "vault"),)
        result = transition(
            snapshot(edges),
            GRANTED,
            initial_state(),
            {"only": False},
        )

        self.assertEqual(
            result.compromised_node_ids,
            frozenset({"source"}),
        )

    def test_uncompromised_source_cannot_propagate(self):
        edges = (edge("tool-to-vault", "tool", "vault"),)
        result = transition(
            snapshot(edges),
            GRANTED,
            initial_state(),
            {"tool-to-vault": True},
        )

        self.assertEqual(
            result.compromised_node_ids,
            frozenset({"source"}),
        )

    def test_self_loop_uses_the_beginning_state(self):
        loop_snapshot = GraphSnapshot(
            0,
            NODES,
            (edge("loop", "second", "second"),),
            {"loop": 0.5},
            allow_propagation_self_loops=True,
        )
        result = transition(
            loop_snapshot,
            GRANTED,
            initial_state(),
            {"loop": True},
        )

        self.assertEqual(
            result.compromised_node_ids,
            frozenset({"source"}),
        )

    def test_outcome_keys_must_match_exactly(self):
        edges = (edge("only", "source", "vault"),)

        with self.assertRaisesRegex(ValueError, "must exactly match"):
            transition(snapshot(edges), GRANTED, initial_state(), {})

        with self.assertRaisesRegex(ValueError, "must exactly match"):
            transition(
                snapshot(edges),
                GRANTED,
                initial_state(),
                {"only": True, "extra": False},
            )

    def test_outcome_values_must_be_boolean(self):
        edges = (edge("only", "source", "vault"),)

        for value in (1, 0, "yes", None):
            with self.subTest(value=value):
                with self.assertRaises(TypeError):
                    transition(
                        snapshot(edges),
                        GRANTED,
                        initial_state(),
                        {"only": value},
                    )


class TestTransitionValidation(unittest.TestCase):
    def test_compromised_but_ineligible_node_is_rejected(self):
        ineligible = NetworkNode("second", NodeType.TOOL, False)
        nodes = (OWNER, SOURCE, TOOL, ineligible, VAULT)
        bad_snapshot = GraphSnapshot(
            0,
            nodes,
            (),
            {},
        )
        state = CompromiseState(
            compromised_node_ids=frozenset({"source", "second"}),
            known_eligible_node_ids=frozenset(
                {"owner", "source", "tool", "vault", "second"}
            ),
        )

        with self.assertRaisesRegex(ValueError, "ineligible"):
            transition(bad_snapshot, GRANTED, state, {})

    def test_transition_snapshot_requires_probabilities(self):
        no_probabilities = GraphSnapshot(0, NODES, (), None)

        with self.assertRaisesRegex(
            ValueError,
            "must define propagation probabilities",
        ):
            transition(no_probabilities, GRANTED, initial_state(), {})


if __name__ == "__main__":
    unittest.main()

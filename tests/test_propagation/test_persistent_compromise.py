"""Persistent-compromise invariants.

Version one of the model has no recovery mechanism. Compromise, once
acquired, is permanent for the rest of the horizon, and the set of known
eligible identities is monotone. These tests fail if a future change
silently introduces recovery.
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
from rbco.propagation.engine import simulate_horizon, transition
from rbco.propagation.types import CompromiseState

OWNER = NetworkNode("owner", NodeType.AGENT, True, frozenset({"invoke"}))
SOURCE = NetworkNode("source", NodeType.AGENT, True)
TOOL = NetworkNode("tool", NodeType.TOOL, True)
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
NODES = (OWNER, SOURCE, TOOL, VAULT)
GRANTED = CapabilityAllocation({("owner", "invoke")})


def edge(edge_id: str, source_id: str, target_id: str) -> PropagationEdge:
    return PropagationEdge(
        edge_id, source_id, target_id, "invoke", "owner"
    )


def snapshot(time_index: int, edges) -> GraphSnapshot:
    return GraphSnapshot(
        time_index,
        NODES,
        edges,
        {item.edge_id: 0.5 for item in edges},
    )


def graph(transitions) -> GraphSequence:
    snapshots = [
        snapshot(index, edges)
        for index, edges in enumerate(transitions)
    ]
    snapshots.append(GraphSnapshot(len(transitions), NODES, (), None))
    return GraphSequence(tuple(snapshots))


def schedule(horizon: int) -> CapabilityAllocationSchedule:
    return CapabilityAllocationSchedule(
        tuple(GRANTED for _ in range(horizon))
    )


class TestPersistence(unittest.TestCase):
    def test_state_is_monotone_under_every_outcome(self):
        rng = random.Random(9091)
        transitions = (
            (
                edge("a", "source", "tool"),
                edge("b", "source", "vault"),
            ),
            (edge("c", "tool", "vault"),),
        )
        sequence = graph(transitions)
        state = CompromiseState.initial(
            sequence.initial_snapshot,
            ("source",),
        )

        for _ in range(16):
            for time_index, item in enumerate(
                sequence.transition_snapshots
            ):
                outcomes = {
                    candidate.edge_id: rng.random() < 0.5
                    for candidate in item.propagation_edges
                }
                new_state = transition(
                    item,
                    schedule(2).at(time_index),
                    state,
                    outcomes,
                )
                self.assertTrue(
                    state.compromised_node_ids
                    <= new_state.compromised_node_ids
                )
                self.assertTrue(
                    state.known_eligible_node_ids
                    <= new_state.known_eligible_node_ids
                )
                state = new_state

    def test_simulated_trajectories_are_monotone_and_complete(self):
        sequence = graph(
            (
                (edge("a", "source", "tool"),),
                (edge("b", "tool", "vault"),),
                (edge("c", "source", "vault"),),
            )
        )

        for seed in range(8):
            states = simulate_horizon(
                sequence,
                schedule(3),
                ("source",),
                seed=seed,
            )
            self.assertEqual(len(states), sequence.horizon + 1)

            for previous, current in zip(states, states[1:]):
                self.assertTrue(
                    previous.compromised_node_ids
                    <= current.compromised_node_ids
                )

    def test_compromised_target_never_recovers(self):
        edges = (edge("a", "source", "vault"),)
        state = CompromiseState.initial(
            snapshot(0, edges),
            ("source",),
        )
        for _ in range(5):
            state = transition(
                snapshot(0, edges),
                GRANTED,
                state,
                {"a": False},
            )

        self.assertEqual(
            state.compromised_node_ids,
            frozenset({"source"}),
        )

    def test_known_eligible_set_accumulates_across_snapshots(self):
        first = GraphSnapshot(0, NODES, (), {})
        second = GraphSnapshot(
            1,
            NODES + (NetworkNode("late", NodeType.TOOL, True),),
            (),
            {},
        )
        state = CompromiseState.initial(first, ("source",))
        later_state = transition(
            second,
            GRANTED,
            state,
            {},
        )

        self.assertIn("late", later_state.known_eligible_node_ids)
        self.assertNotIn("late", later_state.compromised_node_ids)


if __name__ == "__main__":
    unittest.main()

"""Independent state-transition reference for the propagation engine.

The reference recomputes each transition from first principles on plain
Python sets and never calls ``transition`` or ``simulate_horizon``. It is
compared with production both one transition at a time and over whole
seeded trajectories.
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
SECOND = NetworkNode("second", NodeType.TOOL, True)
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
NODES = (OWNER, SOURCE, TOOL, SECOND, VAULT)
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


def schedule(horizon: int, allocation: CapabilityAllocation = GRANTED):
    return CapabilityAllocationSchedule(
        tuple(allocation for _ in range(horizon))
    )


def reference_transition(
    edges,
    grants: frozenset[tuple[str, str]],
    compromised: frozenset[str],
    outcomes: dict[str, bool],
) -> frozenset[str]:
    """One synchronous step written directly from the definition."""

    beginning = set(compromised)
    result = set(beginning)

    for item in edges:
        if not outcomes[item.edge_id]:
            continue

        if item.source_id not in beginning:
            continue

        if (item.capability_owner_id, item.capability_id) not in grants:
            continue

        result.add(item.target_id)

    return frozenset(result)


def sample_outcomes(edges, rng: random.Random) -> dict[str, bool]:
    return {
        item.edge_id: rng.random() < 0.5
        for item in sorted(edges, key=lambda item: item.edge_id)
    }


class TestTransitionReference(unittest.TestCase):
    def test_hand_computed_chain(self):
        edges = (
            edge("a", "source", "tool"),
            edge("b", "tool", "second"),
            edge("c", "second", "vault"),
        )
        expected = reference_transition(
            edges,
            GRANTED.grants,
            frozenset({"source"}),
            {"a": True, "b": True, "c": True},
        )
        self.assertEqual(expected, frozenset({"source", "tool"}))

        actual = transition(
            snapshot(0, edges),
            GRANTED,
            CompromiseState(
                compromised_node_ids=frozenset({"source"}),
                known_eligible_node_ids=frozenset(
                    {"owner", "source", "tool", "second", "vault"}
                ),
            ),
            {"a": True, "b": True, "c": True},
        )
        self.assertEqual(
            actual.compromised_node_ids,
            expected,
        )

    def test_random_single_transitions_agree(self):
        rng = random.Random(777)
        edge_pool = (
            edge("a", "source", "tool"),
            edge("b", "tool", "second"),
            edge("c", "source", "second"),
            edge("d", "second", "vault"),
            edge("e", "tool", "vault"),
        )

        for case in range(20):
            chosen = tuple(
                sorted(
                    rng.sample(edge_pool, rng.randint(1, 4)),
                    key=lambda item: item.edge_id,
                )
            )
            compromised = frozenset(
                rng.choice(
                    (
                        ("source",),
                        ("source", "tool"),
                        ("source", "second"),
                        ("source", "tool", "second"),
                    )
                )
            )
            outcomes = {
                item.edge_id: rng.random() < 0.5 for item in chosen
            }
            expected = reference_transition(
                chosen,
                GRANTED.grants,
                compromised,
                outcomes,
            )
            actual = transition(
                snapshot(0, chosen),
                GRANTED,
                CompromiseState(
                    compromised_node_ids=compromised,
                    known_eligible_node_ids=frozenset(
                        {"owner", "source", "tool", "second", "vault"}
                    ),
                ),
                outcomes,
            )

            with self.subTest(case=case):
                self.assertEqual(
                    actual.compromised_node_ids,
                    expected,
                )

    def test_seeded_trajectories_agree(self):
        sequence = graph(
            (
                (
                    edge("a", "source", "tool"),
                    edge("b", "tool", "second"),
                ),
                (
                    edge("c", "source", "vault"),
                    edge("d", "tool", "vault"),
                    edge("e", "second", "vault"),
                ),
            )
        )

        for seed in range(12):
            states = simulate_horizon(
                sequence,
                schedule(2),
                ("source",),
                seed=seed,
            )

            # Replay the same random stream in the same consumption order.
            rng = random.Random(seed)
            compromised = frozenset({"source"})

            for snapshot_item in sequence.transition_snapshots:
                outcomes = sample_outcomes(
                    snapshot_item.propagation_edges,
                    rng,
                )
                compromised = reference_transition(
                    snapshot_item.propagation_edges,
                    GRANTED.grants,
                    compromised,
                    outcomes,
                )

            with self.subTest(seed=seed):
                self.assertEqual(
                    states[-1].compromised_node_ids,
                    compromised,
                )

    def test_blocked_schedule_matches_reference(self):
        sequence = graph(((edge("a", "source", "vault"),),))
        blocked = CapabilityAllocation(())
        states = simulate_horizon(
            sequence,
            schedule(1, blocked),
            ("source",),
            seed=1,
        )

        self.assertEqual(
            states[-1].compromised_node_ids,
            frozenset({"source"}),
        )


if __name__ == "__main__":
    unittest.main()

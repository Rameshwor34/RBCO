"""Allocation-propagation integration.

The allocation schedule is the only thing that authorizes a propagation
attempt. These tests vary the schedule and confirm that reachability and
risk change exactly as the authorization model predicts.
"""

from __future__ import annotations

from fractions import Fraction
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
from rbco.propagation.engine import simulate_horizon
from rbco.risk.exact import evaluate_fixed_tensor_risk_exact
from rbco.uncertainty.types import EdgeTimeCoordinate

OWNER = NetworkNode("owner", NodeType.AGENT, True, frozenset({"invoke"}))
SOURCE = NetworkNode("source", NodeType.AGENT, True)
TOOL = NetworkNode("tool", NodeType.TOOL, True)
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
NODES = (OWNER, SOURCE, TOOL, VAULT)
GRANTED = CapabilityAllocation({("owner", "invoke")})
BLOCKED = CapabilityAllocation(())


def edge(edge_id: str, source_id: str, target_id: str) -> PropagationEdge:
    return PropagationEdge(
        edge_id, source_id, target_id, "invoke", "owner"
    )


def sequence(transitions) -> GraphSequence:
    snapshots = [
        GraphSnapshot(
            index,
            NODES,
            edges,
            {item.edge_id: 0.5 for item in edges},
        )
        for index, edges in enumerate(transitions)
    ]
    snapshots.append(GraphSnapshot(len(transitions), NODES, (), None))
    return GraphSequence(tuple(snapshots))


def schedule(*allocations) -> CapabilityAllocationSchedule:
    return CapabilityAllocationSchedule(tuple(allocations))


def risk(graph, allocation_schedule) -> Fraction:
    tensor = {
        EdgeTimeCoordinate(item.edge_id, index): Fraction(1)
        for index, snapshot in enumerate(graph.transition_snapshots)
        for item in snapshot.propagation_edges
    }
    return evaluate_fixed_tensor_risk_exact(
        graph,
        allocation_schedule,
        ("vault",),
        tensor,
        ("source",),
    )


class TestAllocationControlsReachability(unittest.TestCase):
    def test_grant_makes_the_path_certain_and_block_removes_it(self):
        graph = sequence(((edge("direct", "source", "vault"),),))

        self.assertEqual(risk(graph, schedule(GRANTED)), Fraction(1))
        self.assertEqual(risk(graph, schedule(BLOCKED)), Fraction(0))

    def test_schedule_entry_is_used_at_its_own_transition_only(self):
        graph = sequence(
            (
                (edge("first", "source", "vault"),),
                (edge("second", "source", "vault"),),
            )
        )

        self.assertEqual(
            risk(graph, schedule(GRANTED, BLOCKED)),
            Fraction(1),
        )
        self.assertEqual(
            risk(graph, schedule(BLOCKED, GRANTED)),
            Fraction(1),
        )
        self.assertEqual(
            risk(graph, schedule(BLOCKED, BLOCKED)),
            Fraction(0),
        )

    def test_grant_at_a_later_transition_cannot_undo_lost_reachability(self):
        # The only route is at t=0. Blocking t=0 and granting t=1 cannot
        # help, because compromise cannot travel backwards in time.
        graph = sequence(
            (
                (edge("first", "source", "tool"),),
                (edge("second", "tool", "vault"),),
            )
        )
        blocked_first = schedule(BLOCKED, GRANTED)
        states = simulate_horizon(
            graph,
            blocked_first,
            ("source",),
            seed=0,
        )

        self.assertEqual(
            states[-1].compromised_node_ids,
            frozenset({"source"}),
        )
        self.assertEqual(risk(graph, blocked_first), Fraction(0))
        self.assertEqual(risk(graph, schedule(GRANTED, GRANTED)), Fraction(1))

    def test_revoking_mid_horizon_stops_further_spread(self):
        nodes = (
            OWNER,
            SOURCE,
            TOOL,
            NetworkNode("second", NodeType.TOOL, True),
            VAULT,
        )
        snapshots = [
            GraphSnapshot(
                index,
                nodes,
                edges,
                {item.edge_id: 0.5 for item in edges},
            )
            for index, edges in enumerate(
                (
                    (edge("first", "source", "tool"),),
                    (edge("second", "tool", "second"),),
                )
            )
        ]
        snapshots.append(GraphSnapshot(2, nodes, (), None))
        graph = GraphSequence(tuple(snapshots))

        states = simulate_horizon(
            graph,
            schedule(GRANTED, BLOCKED),
            ("source",),
            seed=0,
        )

        self.assertEqual(
            states[-1].compromised_node_ids,
            frozenset({"source"}),
        )

    def test_horizon_and_schedule_must_agree(self):
        graph = sequence(
            (
                (edge("a", "source", "vault"),),
                (edge("b", "source", "vault"),),
            )
        )

        with self.assertRaisesRegex(ValueError, "horizon"):
            risk(graph, schedule(GRANTED))

    def test_undeclared_grant_is_rejected_before_evaluation(self):
        graph = sequence(((edge("a", "source", "vault"),),))
        schedule_with_unknown_agent = schedule(
            CapabilityAllocation({("ghost", "invoke")})
        )

        with self.assertRaisesRegex(ValueError, "unknown agent"):
            risk(graph, schedule_with_unknown_agent)


if __name__ == "__main__":
    unittest.main()

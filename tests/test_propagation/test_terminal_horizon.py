"""Terminal-horizon semantics.

The uncertainty domain and the risk model are defined on the transition
snapshots G_0 .. G_(H-1). The terminal snapshot G_H creates no transition:
its edges carry no probability and are not uncertainty coordinates, and no
additional state step occurs after it.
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
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)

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


def graph(terminal_edges=()) -> GraphSequence:
    return GraphSequence(
        (
            GraphSnapshot(
                0,
                NODES,
                (edge("e0", "source", "tool"),),
                {"e0": 0.5},
            ),
            GraphSnapshot(1, NODES, terminal_edges, None),
        )
    )


def schedule() -> CapabilityAllocationSchedule:
    return CapabilityAllocationSchedule((GRANTED,))


class TestTerminalHorizon(unittest.TestCase):
    def test_terminal_edges_do_not_affect_fixed_tensor_risk(self):
        tensor = {EdgeTimeCoordinate("e0", 0): Fraction(1, 2)}
        without_terminal_edges = evaluate_fixed_tensor_risk_exact(
            graph(),
            schedule(),
            ("vault",),
            tensor,
            ("source",),
        )
        with_terminal_edges = evaluate_fixed_tensor_risk_exact(
            graph((edge("terminal", "tool", "vault"),)),
            schedule(),
            ("vault",),
            tensor,
            ("source",),
        )

        self.assertEqual(with_terminal_edges, without_terminal_edges)
        self.assertEqual(without_terminal_edges, Fraction(0))

    def test_terminal_edges_are_not_uncertainty_coordinates(self):
        graph_with_terminal = graph(
            (edge("terminal", "tool", "vault"),)
        )
        coordinates = (
            EdgeTimeCoordinate("e0", 0),
            EdgeTimeCoordinate("terminal", 1),
        )
        uncertainty = BudgetedProbabilityUncertaintySet(
            {coordinate: 0.0 for coordinate in coordinates},
            {coordinate: 1.0 for coordinate in coordinates},
            1.0,
        )

        with self.assertRaisesRegex(ValueError, "unexpected coordinates"):
            uncertainty.validate_against(graph_with_terminal)

    def test_transition_snapshots_exclude_the_terminal_graph(self):
        sequence = graph((edge("terminal", "tool", "vault"),))

        self.assertEqual(sequence.horizon, 1)
        self.assertEqual(len(sequence.transition_snapshots), 1)
        self.assertIs(
            sequence.transition_snapshots[0],
            sequence.initial_snapshot,
        )
        self.assertIs(
            sequence.terminal_snapshot,
            sequence.snapshots[-1],
        )

    def test_simulation_returns_exactly_h_plus_one_states(self):
        states = simulate_horizon(
            graph(),
            schedule(),
            ("source",),
            seed=3,
        )

        self.assertEqual(len(states), 2)
        self.assertEqual(states[-1].compromised_node_ids >= {"source"}, True)

    def test_no_state_change_happens_after_the_last_transition(self):
        sequence = graph((edge("terminal", "tool", "vault"),))
        states = simulate_horizon(
            sequence,
            schedule(),
            ("source",),
            seed=0,
        )

        # tool is compromised during the single transition, but the
        # terminal edge tool -> vault must never fire.
        self.assertNotIn("vault", states[-1].compromised_node_ids)


if __name__ == "__main__":
    unittest.main()

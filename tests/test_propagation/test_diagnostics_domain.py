"""Cross-module identity between graph diagnostics and the risk domain.

RBCO-093 ties ``summarize_temporal_graph`` to the domain the robust-risk
pipeline actually uses. The diagnostic coordinate count claims to be the
size N of the uncertainty domain; these fixtures check that claim against
the uncertainty set and the polynomial built from the same graph sequence.
"""

import unittest

from rbco.allocations.types import (
    CapabilityAllocation,
    CapabilityAllocationSchedule,
)
from rbco.graphs.diagnostics import summarize_temporal_graph
from rbco.graphs.types import (
    GraphSequence,
    GraphSnapshot,
    NetworkNode,
    NodeType,
    PropagationEdge,
)
from rbco.risk.robust_objective import build_robust_risk_polynomial
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)


OWNER = NetworkNode("owner", NodeType.AGENT, True, frozenset({"invoke"}))
SOURCE = NetworkNode("source", NodeType.AGENT, True, frozenset({"invoke"}))
TOOL = NetworkNode("tool", NodeType.TOOL, True)
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
NODES = (OWNER, SOURCE, TOOL, VAULT)

GRANTED = CapabilityAllocation({("owner", "invoke")})


def edge(edge_id: str, source: str, target: str) -> PropagationEdge:
    return PropagationEdge(edge_id, source, target, "invoke", "owner")


def transition(time_index: int, edges, probability: float = 0.5):
    return GraphSnapshot(
        time_index,
        NODES,
        tuple(edges),
        {item.edge_id: probability for item in edges},
    )


def terminal(time_index: int):
    return GraphSnapshot(time_index, NODES, (), None)


def uncertainty_for(
    sequence: GraphSequence,
    upper_probability: float = 0.75,
) -> BudgetedProbabilityUncertaintySet:
    nominal = {}
    upper = {}

    for snapshot in sequence.transition_snapshots:
        for item in snapshot.propagation_edges:
            coordinate = EdgeTimeCoordinate(item.edge_id, snapshot.time_index)
            nominal[coordinate] = snapshot.propagation_probabilities[item.edge_id]
            upper[coordinate] = upper_probability

    return BudgetedProbabilityUncertaintySet(
        nominal,
        upper,
        len(nominal),
    )


def build(sequence: GraphSequence):
    uncertainty = uncertainty_for(sequence)
    schedule = CapabilityAllocationSchedule(
        tuple(GRANTED for _ in sequence.transition_snapshots)
    )
    polynomial = build_robust_risk_polynomial(
        sequence,
        schedule,
        {"vault"},
        uncertainty,
        {"source"},
    )
    return uncertainty, polynomial


class TestDiagnosticsDomain(unittest.TestCase):
    def assert_domain_agrees(self, sequence: GraphSequence) -> None:
        diagnostics = summarize_temporal_graph(sequence)
        uncertainty, polynomial = build(sequence)

        self.assertEqual(
            diagnostics.transition_propagation_counts,
            tuple(len(snapshot.propagation_edges) for snapshot in sequence.transition_snapshots),
        )
        self.assertEqual(
            diagnostics.coordinate_count,
            sum(diagnostics.transition_propagation_counts),
        )
        self.assertEqual(diagnostics.coordinate_count, uncertainty.size)
        self.assertEqual(diagnostics.coordinate_count, len(polynomial.coordinates))
        self.assertEqual(
            tuple(sorted(polynomial.coordinates)),
            tuple(sorted(uncertainty.coordinates)),
        )
        self.assertEqual(
            diagnostics.horizon,
            len(diagnostics.transition_propagation_counts),
        )
        self.assertEqual(diagnostics.snapshot_count, diagnostics.horizon + 1)

    def test_reused_identifier_chain_produces_two_coordinates(self):
        sequence = GraphSequence(
            (
                transition(0, (edge("hop", "source", "tool"),)),
                transition(1, (edge("hop", "tool", "vault"),)),
                terminal(2),
            )
        )

        diagnostics = summarize_temporal_graph(sequence)

        self.assertEqual(diagnostics.transition_propagation_counts, (1, 1))
        self.assertEqual(diagnostics.coordinate_count, 2)
        self.assertEqual(diagnostics.reused_propagation_ids, ("hop",))
        self.assert_domain_agrees(sequence)

    def test_empty_transition_is_counted_as_zero_in_the_domain(self):
        sequence = GraphSequence(
            (
                transition(
                    0,
                    (
                        edge("left", "source", "vault"),
                        edge("right", "tool", "vault"),
                    ),
                ),
                transition(1, ()),
                transition(2, (edge("late", "tool", "vault"),)),
                terminal(3),
            )
        )

        diagnostics = summarize_temporal_graph(sequence)

        self.assertEqual(
            diagnostics.transition_propagation_counts,
            (2, 0, 1),
        )
        self.assertEqual(diagnostics.coordinate_count, 3)
        self.assertEqual(diagnostics.parallel_channel_groups, 0)
        self.assert_domain_agrees(sequence)

    def test_a_transition_without_edges_has_no_coordinates(self):
        sequence = GraphSequence((transition(0, ()), terminal(1)))

        diagnostics = summarize_temporal_graph(sequence)

        self.assertEqual(diagnostics.horizon, 1)
        self.assertEqual(diagnostics.transition_propagation_counts, (0,))
        self.assertEqual(diagnostics.coordinate_count, 0)
        self.assert_domain_agrees(sequence)

    def test_terminal_edges_never_enter_the_domain(self):
        sequence = GraphSequence(
            (
                transition(0, (edge("live", "source", "vault"),)),
                GraphSnapshot(
                    1,
                    NODES,
                    (edge("terminal-only", "tool", "vault"),),
                    None,
                ),
            )
        )

        diagnostics = summarize_temporal_graph(sequence)

        self.assertEqual(diagnostics.coordinate_count, 1)
        self.assert_domain_agrees(sequence)


if __name__ == "__main__":
    unittest.main()

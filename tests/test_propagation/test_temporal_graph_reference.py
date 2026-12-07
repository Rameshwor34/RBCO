"""Independent reference fixtures for temporal graph construction.

Each fixture declares a temporal schema as plain data and states the
expected horizon, per-transition propagation counts, and uncertainty
coordinate list as hand-written literals. The production objects are then
built from the same data and compared against those literals.

The expectations here are not produced by the production helpers
(``GraphSequence.horizon``, ``expected_coordinates``, the uncertainty
set). That is the point: an independent hand calculation catches a
regression in the construction rules that a self-consistent test would
miss.

Conventions used by every fixture:

- ``H = number_of_snapshots - 1``.
- One uncertainty coordinate per propagation edge in each transition
  snapshot ``G_0 .. G_(H-1)``.
- The terminal snapshot ``G_H`` contributes no coordinate, even when it
  carries propagation edges.
- Coordinate order is transition-first, then edge identifier.
"""

from __future__ import annotations

from fractions import Fraction
import unittest

from rbco.graphs.types import (
    GraphSequence,
    GraphSnapshot,
    NetworkNode,
    NodeType,
    PropagationEdge,
    RelationshipEdge,
    EdgeType,
)
from rbco.model import expected_coordinates
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)

OWNER = NetworkNode(
    "owner", NodeType.AGENT, True, frozenset({"invoke", "read"})
)
HUB = NetworkNode("hub", NodeType.AGENT, True, frozenset({"invoke"}))
LEAF_A = NetworkNode("leaf-a", NodeType.TOOL, True)
LEAF_B = NetworkNode("leaf-b", NodeType.MEMORY, True)
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
NODES = (OWNER, HUB, LEAF_A, LEAF_B, VAULT)


def edge(
    edge_id: str,
    source_id: str,
    target_id: str,
    capability_id: str = "invoke",
) -> PropagationEdge:
    return PropagationEdge(
        edge_id, source_id, target_id, capability_id, "owner"
    )


def transition(time_index: int, edges, nodes=NODES) -> GraphSnapshot:
    return GraphSnapshot(
        time_index,
        nodes,
        tuple(edges),
        {item.edge_id: 0.5 for item in edges},
    )


def terminal(time_index: int, edges=(), nodes=NODES) -> GraphSnapshot:
    return GraphSnapshot(time_index, nodes, tuple(edges), None)


class TestSingleTransition(unittest.TestCase):
    def test_horizon_is_one_and_single_coordinate(self):
        sequence = GraphSequence(
            (
                transition(0, (edge("e0", "hub", "leaf-a"),)),
                terminal(1),
            )
        )

        self.assertEqual(sequence.horizon, 1)
        self.assertEqual(
            expected_coordinates(sequence),
            (EdgeTimeCoordinate("e0", 0),),
        )
        self.assertEqual(len(sequence.transition_snapshots), 1)


class TestLinearChain(unittest.TestCase):
    def test_two_hops_give_two_coordinates(self):
        sequence = GraphSequence(
            (
                transition(0, (edge("e0", "hub", "leaf-a"),)),
                transition(1, (edge("e1", "leaf-a", "vault"),)),
                terminal(2),
            )
        )

        self.assertEqual(sequence.horizon, 2)
        self.assertEqual(
            expected_coordinates(sequence),
            (
                EdgeTimeCoordinate("e0", 0),
                EdgeTimeCoordinate("e1", 1),
            ),
        )


class TestFanOutAndFanIn(unittest.TestCase):
    def test_three_then_two_edges_give_five_coordinates(self):
        sequence = GraphSequence(
            (
                transition(
                    0,
                    (
                        edge("a", "hub", "leaf-a"),
                        edge("b", "hub", "leaf-b"),
                        edge("c", "hub", "vault"),
                    ),
                ),
                transition(
                    1,
                    (
                        edge("d", "leaf-a", "vault"),
                        edge("e", "leaf-b", "vault"),
                    ),
                ),
                terminal(2),
            )
        )

        counts = tuple(
            len(snapshot.propagation_edges)
            for snapshot in sequence.snapshots
        )

        self.assertEqual(counts, (3, 2, 0))
        self.assertEqual(sum(counts[:2]), 5)
        self.assertEqual(
            expected_coordinates(sequence),
            (
                EdgeTimeCoordinate("a", 0),
                EdgeTimeCoordinate("b", 0),
                EdgeTimeCoordinate("c", 0),
                EdgeTimeCoordinate("d", 1),
                EdgeTimeCoordinate("e", 1),
            ),
        )

    def test_coordinate_count_matches_uncertainty_set_size(self):
        sequence = GraphSequence(
            (
                transition(
                    0,
                    (
                        edge("a", "hub", "leaf-a"),
                        edge("b", "hub", "vault"),
                    ),
                ),
                transition(1, (edge("c", "leaf-a", "vault"),)),
                terminal(2),
            )
        )

        coordinates = (
            EdgeTimeCoordinate("a", 0),
            EdgeTimeCoordinate("b", 0),
            EdgeTimeCoordinate("c", 1),
        )
        uncertainty = BudgetedProbabilityUncertaintySet(
            {coordinate: 0.5 for coordinate in coordinates},
            {coordinate: 1.0 for coordinate in coordinates},
            Fraction(3),
        )

        self.assertEqual(uncertainty.size, 3)
        self.assertEqual(uncertainty.coordinates, coordinates)
        uncertainty.validate_against(sequence)


class TestVariableTopology(unittest.TestCase):
    def test_empty_middle_snapshot_contributes_nothing(self):
        sequence = GraphSequence(
            (
                transition(0, (edge("e0", "hub", "leaf-a"),)),
                transition(1, ()),
                transition(2, (edge("e2", "leaf-a", "vault"),)),
                terminal(3),
            )
        )

        self.assertEqual(sequence.horizon, 3)
        self.assertEqual(
            expected_coordinates(sequence),
            (
                EdgeTimeCoordinate("e0", 0),
                EdgeTimeCoordinate("e2", 2),
            ),
        )

    def test_node_disappearance_keeps_the_horizon_intact(self):
        first = GraphSnapshot(
            0,
            NODES,
            (edge("e0", "hub", "leaf-a"),),
            {"e0": 0.5},
        )
        absent = GraphSnapshot(1, (OWNER, HUB, VAULT), (), {})
        back = GraphSnapshot(
            2,
            NODES,
            (edge("e1", "leaf-a", "vault"),),
            {"e1": 0.5},
        )
        sequence = GraphSequence(
            (first, absent, back, GraphSnapshot(3, NODES, (), None))
        )

        self.assertEqual(sequence.horizon, 3)
        self.assertEqual(len(sequence.transition_snapshots), 3)


class TestTerminalSnapshotExclusion(unittest.TestCase):
    def test_terminal_edges_contribute_no_coordinate(self):
        sequence = GraphSequence(
            (
                transition(0, (edge("e0", "hub", "leaf-a"),)),
                terminal(1, (edge("never", "leaf-a", "vault"),)),
            )
        )

        self.assertEqual(len(sequence.terminal_snapshot.propagation_edges), 1)
        self.assertEqual(
            expected_coordinates(sequence),
            (EdgeTimeCoordinate("e0", 0),),
        )

    def test_terminal_relationship_edges_are_ignored(self):
        access = RelationshipEdge(
            "access", "hub", "leaf-a", EdgeType.ACCESS
        )
        sequence = GraphSequence(
            (
                transition(0, (edge("e0", "hub", "leaf-a"),)),
                terminal(1, (access,)),
            )
        )

        self.assertEqual(sequence.terminal_snapshot.propagation_edges, ())
        self.assertEqual(len(expected_coordinates(sequence)), 1)


class TestParallelChannels(unittest.TestCase):
    def test_two_parallel_edges_are_two_coordinates(self):
        sequence = GraphSequence(
            (
                transition(
                    0,
                    (
                        edge("first", "hub", "vault"),
                        edge("second", "hub", "vault"),
                    ),
                ),
                terminal(1),
            )
        )

        self.assertEqual(
            expected_coordinates(sequence),
            (
                EdgeTimeCoordinate("first", 0),
                EdgeTimeCoordinate("second", 0),
            ),
        )


class TestCoordinateOrdering(unittest.TestCase):
    def test_order_is_transition_first_then_edge_identifier(self):
        sequence = GraphSequence(
            (
                transition(
                    0,
                    (
                        edge("zeta", "hub", "leaf-a"),
                        edge("alpha", "hub", "leaf-b"),
                    ),
                ),
                transition(1, (edge("beta", "leaf-a", "vault"),)),
                terminal(2),
            )
        )

        self.assertEqual(
            [(item.edge_id, item.time_index) for item in expected_coordinates(sequence)],
            [("alpha", 0), ("zeta", 0), ("beta", 1)],
        )


if __name__ == "__main__":
    unittest.main()

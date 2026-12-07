"""Exact verification of the subset Möbius transform used for risk polynomials.

``build_robust_risk_polynomial`` computes the protected-event truth table
over all ``2**N`` edge-time attempt subsets and converts it to multilinear
coefficients with a subset Möbius transform. This module recomputes both
directions independently from the graph semantics and checks the
reconstruction in both coordinate systems.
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
from rbco.risk.robust_objective import build_robust_risk_polynomial
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)

OWNER = NetworkNode("owner", NodeType.AGENT, True, frozenset({"invoke"}))
SOURCE = NetworkNode("source", NodeType.AGENT, True)
TOOL = NetworkNode("tool", NodeType.TOOL, True)
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
ALL_NODES = (OWNER, SOURCE, TOOL, VAULT)
GRANTED = CapabilityAllocation({("owner", "invoke")})


def edge(edge_id: str, source_id: str, target_id: str) -> PropagationEdge:
    return PropagationEdge(
        edge_id, source_id, target_id, "invoke", "owner"
    )


def three_coordinate_sequence() -> GraphSequence:
    """Two transitions covering three edge-time coordinates."""

    transitions = (
        (
            edge("direct", "source", "vault"),
            edge("first", "source", "tool"),
        ),
        (edge("last", "tool", "vault"),),
    )
    snapshots = [
        GraphSnapshot(
            time_index,
            ALL_NODES,
            edges,
            {item.edge_id: 0.0 for item in edges},
        )
        for time_index, edges in enumerate(transitions)
    ]
    snapshots.append(GraphSnapshot(2, ALL_NODES, (), None))
    return GraphSequence(tuple(snapshots))


def schedule(horizon: int) -> CapabilityAllocationSchedule:
    return CapabilityAllocationSchedule(
        tuple(GRANTED for _ in range(horizon))
    )


def mobius_in_place(values: list[Fraction], coordinate_count: int):
    """Apply the subset Möbius transform (truth table -> coefficients)."""

    for index in range(coordinate_count):
        bit = 1 << index

        for mask in range(1 << coordinate_count):
            if mask & bit:
                values[mask] -= values[mask ^ bit]


def zeta_in_place(values: list[Fraction], coordinate_count: int):
    """Apply the inverse subset zeta transform (coefficients -> values)."""

    for index in range(coordinate_count):
        bit = 1 << index

        for mask in range(1 << coordinate_count):
            if mask & bit:
                values[mask] += values[mask ^ bit]


def independent_event(
    graph_sequence: GraphSequence,
    allocation_schedule: CapabilityAllocationSchedule,
    assignment: int,
    coordinates: tuple[EdgeTimeCoordinate, ...],
) -> bool:
    """Replay the synchronous semantics directly, without production code."""

    positions = {
        coordinate: index for index, coordinate in enumerate(coordinates)
    }
    compromised = {"source"}

    for time_index, snapshot in enumerate(
        graph_sequence.transition_snapshots
    ):
        beginning = set(compromised)
        newly = set()

        for item in snapshot.propagation_edges:
            if item.source_id not in beginning:
                continue

            if (
                item.capability_owner_id,
                item.capability_id,
            ) not in allocation_schedule.at(time_index).grants:
                continue

            index = positions[EdgeTimeCoordinate(item.edge_id, time_index)]

            if assignment & (1 << index):
                newly.add(item.target_id)

        compromised = beginning | newly

        if "vault" in compromised:
            return True

    return False


class TestMobiusTransform(unittest.TestCase):
    def setUp(self) -> None:
        self.graph = three_coordinate_sequence()
        self.allocation = schedule(2)
        self.coordinates = tuple(
            sorted(
                (
                    EdgeTimeCoordinate(item.edge_id, snapshot.time_index)
                    for snapshot in self.graph.transition_snapshots
                    for item in snapshot.propagation_edges
                ),
                key=lambda coordinate: (
                    coordinate.time_index,
                    coordinate.edge_id,
                ),
            )
        )
        self.assertGreaterEqual(len(self.coordinates), 3)
        self.uncertainty = BudgetedProbabilityUncertaintySet(
            {coordinate: 0.0 for coordinate in self.coordinates},
            {coordinate: 1.0 for coordinate in self.coordinates},
            float(len(self.coordinates)),
        )
        self.polynomial = build_robust_risk_polynomial(
            self.graph,
            self.allocation,
            {"vault"},
            self.uncertainty,
            {"source"},
        )
        self.truth = [
            Fraction(
                int(
                    independent_event(
                        self.graph,
                        self.allocation,
                        assignment,
                        self.coordinates,
                    )
                )
            )
            for assignment in range(1 << len(self.coordinates))
        ]

    def test_transform_reproduces_independent_truth_table(self):
        coefficients = list(self.truth)
        mobius_in_place(coefficients, len(self.coordinates))

        self.assertEqual(
            tuple(coefficients),
            self.polynomial.probability_coefficients,
        )

    def test_zeta_reconstructs_the_truth_table(self):
        recovered = list(self.polynomial.probability_coefficients)
        zeta_in_place(recovered, len(self.coordinates))

        self.assertEqual(tuple(recovered), tuple(self.truth))

    def test_mobius_twice_is_not_the_identity(self):
        # The Möbius transform is the inverse of the zeta transform, not of
        # itself; documenting this prevents a false involution assumption.
        values = list(self.truth)
        mobius_in_place(values, len(self.coordinates))
        mobius_in_place(values, len(self.coordinates))

        self.assertNotEqual(tuple(values), tuple(self.truth))

    def test_vertex_evaluation_reproduces_the_truth_table(self):
        for mask, expected in enumerate(self.truth):
            point = {
                coordinate: Fraction(
                    int(bool(mask & (1 << index)))
                )
                for index, coordinate in enumerate(self.coordinates)
            }
            with self.subTest(mask=mask):
                self.assertEqual(
                    self.polynomial.evaluate_probabilities(point),
                    expected,
                )

    def test_deviation_vertices_reproduce_the_truth_table(self):
        # With nominal 0 and upper 1 the deviation polynomial is the
        # probability polynomial, so its vertex values are the truth table.
        for mask, expected in enumerate(self.truth):
            point = {
                coordinate: Fraction(
                    int(bool(mask & (1 << index)))
                )
                for index, coordinate in enumerate(self.coordinates)
            }
            with self.subTest(mask=mask):
                self.assertEqual(
                    self.polynomial.evaluate_deviations(point),
                    expected,
                )

    def test_constant_and_empty_truth_tables(self):
        for constant in (Fraction(0), Fraction(1)):
            values = [constant] * (1 << len(self.coordinates))
            mobius_in_place(values, len(self.coordinates))
            self.assertEqual(
                values,
                [
                    constant
                    if mask == 0
                    else Fraction(0)
                    for mask in range(len(values))
                ],
            )


if __name__ == "__main__":
    unittest.main()

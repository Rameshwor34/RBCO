"""Independent reference tests for the protected-event horizon semantics.

The walk under test is ``rbco.risk.protected_event``. Its reference here is
the published simulator transition, ``rbco.propagation.engine.transition``,
driven with explicit attempt outcomes rather than the walk's own bit-mask
arithmetic. Agreement between the two is checked for every assignment on a
small graph, so the two exact risk paths are anchored to the same states the
simulator produces.

Horizon facts these fixtures pin down: the event covers t = 0 .. H, the
terminal snapshot contributes no attempt and no state, compromise is
synchronous, and an ungranted capability never propagates.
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
from rbco.model import expected_coordinates
from rbco.propagation.engine import transition
from rbco.propagation.types import CompromiseState
from rbco.risk.exact import evaluate_fixed_tensor_risk_exact
from rbco.risk.protected_event import (
    iter_compromised_states,
    protected_event_occurs,
)
from rbco.risk.robust_objective import build_robust_risk_polynomial
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)

OWNER = NetworkNode("owner", NodeType.AGENT, True, frozenset({"invoke"}))
SOURCE = NetworkNode("source", NodeType.AGENT, True)
TOOL = NetworkNode("tool", NodeType.TOOL, True)
DB = NetworkNode("db", NodeType.TOOL, True)
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
NODES = (OWNER, SOURCE, TOOL, DB, VAULT)
GRANTED = CapabilityAllocation({("owner", "invoke")})
NO_GRANTS = CapabilityAllocation(frozenset())


def edge(edge_id: str, source_id: str, target_id: str) -> PropagationEdge:
    return PropagationEdge(
        edge_id, source_id, target_id, "invoke", "owner"
    )


def graph() -> GraphSequence:
    """Two transitions over four attempt coordinates, plus a terminal edge.

    G_0: source -> tool (e0), source -> db (e1)
    G_1: tool -> vault (e2), db -> vault (e3)
    G_2: terminal tool -> vault (t), no probabilities
    """

    return GraphSequence(
        (
            GraphSnapshot(
                0,
                NODES,
                (edge("e0", "source", "tool"), edge("e1", "source", "db")),
                {"e0": 0.5, "e1": 0.5},
            ),
            GraphSnapshot(
                1,
                NODES,
                (edge("e2", "tool", "vault"), edge("e3", "db", "vault")),
                {"e2": 0.5, "e3": 0.5},
            ),
            GraphSnapshot(2, NODES, (edge("t", "tool", "vault"),), None),
        )
    )


def chain_graph() -> GraphSequence:
    """One transition whose two edges chain: source -> tool -> db."""

    return GraphSequence(
        (
            GraphSnapshot(
                0,
                (OWNER, SOURCE, TOOL, DB),
                (edge("a", "source", "tool"), edge("b", "tool", "db")),
                {"a": 0.5, "b": 0.5},
            ),
            GraphSnapshot(1, (OWNER, SOURCE, TOOL, DB), (), None),
        )
    )


def schedule(grants: CapabilityAllocation = GRANTED) -> CapabilityAllocationSchedule:
    return CapabilityAllocationSchedule((grants, grants))


def positions(graph_sequence: GraphSequence) -> dict[EdgeTimeCoordinate, int]:
    return {
        coordinate: index
        for index, coordinate in enumerate(
            expected_coordinates(graph_sequence)
        )
    }


def reference_states(
    graph_sequence: GraphSequence,
    allocation_schedule: CapabilityAllocationSchedule,
    initial_compromised_node_ids,
    coordinate_positions,
    assignment: int,
) -> tuple[CompromiseState, ...]:
    """Build the states the simulator would build for one assignment."""

    state = CompromiseState.initial(
        graph_sequence.initial_snapshot,
        initial_compromised_node_ids,
    )
    states = [state]

    for time_index, snapshot in enumerate(
        graph_sequence.transition_snapshots
    ):
        outcomes = {
            edge.edge_id: bool(
                assignment
                & (
                    1
                    << coordinate_positions[
                        EdgeTimeCoordinate(edge.edge_id, time_index)
                    ]
                )
            )
            for edge in snapshot.propagation_edges
        }
        state = transition(
            snapshot,
            allocation_schedule.at(time_index),
            state,
            outcomes,
        )
        states.append(state)

    return tuple(states)


def all_assignments(count: int) -> range:
    return range(1 << count)


class TestProtectedEventReference(unittest.TestCase):
    def test_state_walk_matches_engine_states_for_every_assignment(self):
        graph_sequence = graph()
        allocation_schedule = schedule()
        coordinate_positions = positions(graph_sequence)

        self.assertEqual(len(coordinate_positions), 4)

        for assignment in all_assignments(4):
            walked = tuple(
                iter_compromised_states(
                    graph_sequence,
                    allocation_schedule,
                    ("source",),
                    coordinate_positions,
                    assignment,
                )
            )
            expected = tuple(
                state.compromised_node_ids
                for state in reference_states(
                    graph_sequence,
                    allocation_schedule,
                    ("source",),
                    coordinate_positions,
                    assignment,
                )
            )

            self.assertEqual(
                walked,
                expected,
                msg=f"assignment {assignment:04b}",
            )

    def test_event_matches_horizon_scan_for_every_assignment(self):
        graph_sequence = graph()
        allocation_schedule = schedule()
        coordinate_positions = positions(graph_sequence)

        for assignment in all_assignments(4):
            reference = any(
                not frozenset({"vault"}).isdisjoint(
                    state.compromised_node_ids
                )
                for state in reference_states(
                    graph_sequence,
                    allocation_schedule,
                    ("source",),
                    coordinate_positions,
                    assignment,
                )
            )

            self.assertEqual(
                protected_event_occurs(
                    graph_sequence,
                    allocation_schedule,
                    ("vault",),
                    ("source",),
                    coordinate_positions,
                    assignment,
                ),
                reference,
                msg=f"assignment {assignment:04b}",
            )

    def test_each_path_is_its_own_conjunction(self):
        graph_sequence = graph()
        allocation_schedule = schedule()
        coordinate_positions = positions(graph_sequence)

        def occurs(*edge_ids: str) -> bool:
            assignment = 0
            for edge_id in edge_ids:
                index = coordinate_positions[
                    EdgeTimeCoordinate(
                        edge_id,
                        0 if edge_id in {"e0", "e1"} else 1,
                    )
                ]
                assignment |= 1 << index
            return protected_event_occurs(
                graph_sequence,
                allocation_schedule,
                ("vault",),
                ("source",),
                coordinate_positions,
                assignment,
            )

        self.assertTrue(occurs("e0", "e2"))
        self.assertTrue(occurs("e1", "e3"))
        # One half of a path is not a path.
        self.assertFalse(occurs("e0"))
        self.assertFalse(occurs("e2", "e3"))

    def test_initial_foothold_is_a_certain_event(self):
        graph_sequence = graph()
        allocation_schedule = schedule()
        coordinate_positions = positions(graph_sequence)
        zero_tensor = {
            coordinate: Fraction(0) for coordinate in coordinate_positions
        }

        for assignment in all_assignments(4):
            self.assertTrue(
                protected_event_occurs(
                    graph_sequence,
                    allocation_schedule,
                    ("vault",),
                    ("vault",),
                    coordinate_positions,
                    assignment,
                )
            )

        risk = evaluate_fixed_tensor_risk_exact(
            graph_sequence,
            allocation_schedule,
            ("vault",),
            zero_tensor,
            ("vault",),
        )

        self.assertEqual(risk, Fraction(1))

    def test_initial_foothold_state_is_the_first_walked_state(self):
        graph_sequence = graph()
        coordinate_positions = positions(graph_sequence)
        walked = tuple(
            iter_compromised_states(
                graph_sequence,
                schedule(),
                ("source", "vault"),
                coordinate_positions,
                0,
            )
        )

        self.assertEqual(len(walked), graph_sequence.horizon + 1)
        self.assertIn("vault", walked[0])

    def test_terminal_snapshot_contributes_no_attempt_and_no_state(self):
        graph_sequence = graph()
        coordinate_positions = positions(graph_sequence)

        self.assertNotIn(
            EdgeTimeCoordinate("t", 2),
            coordinate_positions,
        )
        self.assertNotIn("t", {coordinate.edge_id for coordinate in coordinate_positions})

        walked = tuple(
            iter_compromised_states(
                graph_sequence,
                schedule(),
                ("source",),
                coordinate_positions,
                # Every transition coordinate attempts.
                (1 << 4) - 1,
            )
        )

        self.assertEqual(len(walked), 3)

    def test_only_terminal_edge_to_protected_gives_zero_risk(self):
        graph_sequence = GraphSequence(
            (
                GraphSnapshot(
                    0,
                    NODES,
                    (edge("e0", "source", "tool"),),
                    {"e0": 0.5},
                ),
                GraphSnapshot(1, NODES, (edge("t", "tool", "vault"),), None),
            )
        )
        coordinate_positions = positions(graph_sequence)
        tensor = {coordinate: Fraction(1) for coordinate in coordinate_positions}

        self.assertEqual(
            evaluate_fixed_tensor_risk_exact(
                graph_sequence,
                CapabilityAllocationSchedule((GRANTED,)),
                ("vault",),
                tensor,
                ("source",),
            ),
            Fraction(0),
        )
        self.assertFalse(
            protected_event_occurs(
                graph_sequence,
                CapabilityAllocationSchedule((GRANTED,)),
                ("vault",),
                ("source",),
                coordinate_positions,
                0,
            )
        )

    def test_within_transition_compromise_does_not_propagate(self):
        graph_sequence = chain_graph()
        coordinate_positions = positions(graph_sequence)
        walked = tuple(
            iter_compromised_states(
                graph_sequence,
                CapabilityAllocationSchedule((GRANTED,)),
                ("source",),
                coordinate_positions,
                # Both source -> tool and tool -> db attempt.
                (1 << 2) - 1,
            )
        )

        self.assertEqual(walked[1], frozenset({"source", "tool"}))
        self.assertNotIn("db", walked[1])

    def test_ungranted_capability_never_propagates(self):
        graph_sequence = graph()
        allocation_schedule = schedule(NO_GRANTS)
        coordinate_positions = positions(graph_sequence)

        for assignment in all_assignments(4):
            self.assertFalse(
                protected_event_occurs(
                    graph_sequence,
                    allocation_schedule,
                    ("vault",),
                    ("source",),
                    coordinate_positions,
                    assignment,
                )
            )

        risk = evaluate_fixed_tensor_risk_exact(
            graph_sequence,
            allocation_schedule,
            ("vault",),
            {
                coordinate: Fraction(0, 1)
                for coordinate in coordinate_positions
            },
            ("source",),
        )

        self.assertEqual(risk, Fraction(0))

    def test_empty_protected_set_is_never_an_event(self):
        graph_sequence = graph()
        coordinate_positions = positions(graph_sequence)

        for assignment in all_assignments(4):
            self.assertFalse(
                protected_event_occurs(
                    graph_sequence,
                    schedule(),
                    (),
                    ("source",),
                    coordinate_positions,
                    assignment,
                )
            )

    def test_exact_evaluator_matches_degenerate_tensor(self):
        graph_sequence = graph()
        allocation_schedule = schedule()
        coordinate_positions = positions(graph_sequence)

        for assignment in all_assignments(4):
            tensor = {
                coordinate: Fraction(
                    int(bool(assignment & (1 << index)))
                )
                for coordinate, index in coordinate_positions.items()
            }
            expected = Fraction(
                int(
                    protected_event_occurs(
                        graph_sequence,
                        allocation_schedule,
                        ("vault",),
                        ("source",),
                        coordinate_positions,
                        assignment,
                    )
                )
            )

            self.assertEqual(
                evaluate_fixed_tensor_risk_exact(
                    graph_sequence,
                    allocation_schedule,
                    ("vault",),
                    tensor,
                    ("source",),
                ),
                expected,
                msg=f"assignment {assignment:04b}",
            )

    def test_robust_polynomial_matches_degenerate_probabilities(self):
        graph_sequence = graph()
        allocation_schedule = schedule()
        coordinate_positions = positions(graph_sequence)
        coordinates = tuple(coordinate_positions)
        uncertainty = BudgetedProbabilityUncertaintySet(
            {coordinate: 0.5 for coordinate in coordinates},
            {coordinate: 1.0 for coordinate in coordinates},
            2.0,
        )
        polynomial = build_robust_risk_polynomial(
            graph_sequence,
            allocation_schedule,
            ("vault",),
            uncertainty,
            ("source",),
        )

        for assignment in all_assignments(4):
            degenerate = {
                coordinate: float(
                    int(bool(assignment & (1 << index)))
                )
                for coordinate, index in coordinate_positions.items()
            }
            expected = Fraction(
                int(
                    protected_event_occurs(
                        graph_sequence,
                        allocation_schedule,
                        ("vault",),
                        ("source",),
                        coordinate_positions,
                        assignment,
                    )
                )
            )

            self.assertEqual(
                polynomial.evaluate_probabilities(degenerate),
                expected,
                msg=f"assignment {assignment:04b}",
            )

    def test_walk_agrees_with_reference_when_initial_set_is_empty(self):
        graph_sequence = graph()
        coordinate_positions = positions(graph_sequence)

        for assignment in all_assignments(4):
            walked = tuple(
                iter_compromised_states(
                    graph_sequence,
                    schedule(),
                    (),
                    coordinate_positions,
                    assignment,
                )
            )
            expected = tuple(
                state.compromised_node_ids
                for state in reference_states(
                    graph_sequence,
                    schedule(),
                    (),
                    coordinate_positions,
                    assignment,
                )
            )

            self.assertEqual(walked, expected)


if __name__ == "__main__":
    unittest.main()

from fractions import Fraction
import unittest
from unittest.mock import patch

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
from rbco.risk import (
    DEFAULT_MAX_EXACT_COORDINATES,
    evaluate_fixed_tensor_risk_exact,
)
from rbco.uncertainty import EdgeTimeCoordinate


OWNER = NetworkNode(
    "owner",
    NodeType.AGENT,
    True,
    frozenset({"invoke"}),
)
SOURCE = NetworkNode("source", NodeType.AGENT, True)
TOOL = NetworkNode("tool", NodeType.TOOL, True)
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
ALL_NODES = (OWNER, SOURCE, TOOL, VAULT)
GRANTED = CapabilityAllocation({("owner", "invoke")})
BLOCKED = CapabilityAllocation(())


def propagation_edge(
    edge_id: str,
    source_id: str = "source",
    target_id: str = "vault",
) -> PropagationEdge:
    return PropagationEdge(
        edge_id,
        source_id,
        target_id,
        "invoke",
        "owner",
    )


def make_sequence(
    transition_edges: tuple[tuple[PropagationEdge, ...], ...],
    *,
    node_sets: tuple[tuple[NetworkNode, ...], ...] | None = None,
    terminal_edges: tuple[PropagationEdge, ...] = (),
) -> GraphSequence:
    if node_sets is None:
        node_sets = tuple(ALL_NODES for _ in transition_edges) + (ALL_NODES,)

    snapshots = []

    for time_index, edges in enumerate(transition_edges):
        snapshots.append(
            GraphSnapshot(
                time_index,
                node_sets[time_index],
                edges,
                {edge.edge_id: 0.5 for edge in edges},
            )
        )

    snapshots.append(
        GraphSnapshot(
            len(transition_edges),
            node_sets[-1],
            terminal_edges,
            None,
        )
    )
    return GraphSequence(tuple(snapshots))


def make_schedule(
    horizon: int,
    allocation: CapabilityAllocation = GRANTED,
) -> CapabilityAllocationSchedule:
    return CapabilityAllocationSchedule(
        tuple(allocation for _ in range(horizon))
    )


def tensor_for(
    sequence: GraphSequence,
    values: tuple[Fraction | float | int, ...],
) -> dict[EdgeTimeCoordinate, Fraction | float | int]:
    coordinates = tuple(
        EdgeTimeCoordinate(edge.edge_id, snapshot.time_index)
        for snapshot in sequence.transition_snapshots
        for edge in snapshot.propagation_edges
    )
    if len(coordinates) != len(values):
        raise AssertionError("Fixture probability count does not match edges.")
    return dict(zip(coordinates, values))


class TestExactFixedTensorRisk(unittest.TestCase):
    def test_zero_propagation_edges_has_zero_risk(self):
        sequence = make_sequence(((),))

        result = evaluate_fixed_tensor_risk_exact(
            sequence,
            make_schedule(1),
            {"vault"},
            {},
            {"source"},
        )

        self.assertEqual(result, Fraction(0))

    def test_initially_compromised_protected_resource_has_unit_risk(self):
        edge = propagation_edge("edge")
        sequence = make_sequence(((edge,),))

        result = evaluate_fixed_tensor_risk_exact(
            sequence,
            make_schedule(1),
            {"vault"},
            tensor_for(sequence, (Fraction(1, 3),)),
            {"vault"},
        )

        self.assertEqual(result, Fraction(1))

    def test_one_edge_matches_hand_computed_probability(self):
        edge = propagation_edge("edge")
        sequence = make_sequence(((edge,),))

        result = evaluate_fixed_tensor_risk_exact(
            sequence,
            make_schedule(1),
            {"vault"},
            tensor_for(sequence, (Fraction(1, 3),)),
            {"source"},
        )

        self.assertEqual(result, Fraction(1, 3))

    def test_parallel_edges_combine_independently(self):
        edges = (
            propagation_edge("edge-a"),
            propagation_edge("edge-b"),
        )
        sequence = make_sequence((edges,))

        result = evaluate_fixed_tensor_risk_exact(
            sequence,
            make_schedule(1),
            {"vault"},
            tensor_for(sequence, (Fraction(1, 2), Fraction(1, 3))),
            {"source"},
        )

        self.assertEqual(result, Fraction(2, 3))

    def test_two_transition_chain_matches_hand_computed_probability(self):
        first = propagation_edge("first", "source", "tool")
        second = propagation_edge("second", "tool", "vault")
        sequence = make_sequence(((first,), (second,)))

        result = evaluate_fixed_tensor_risk_exact(
            sequence,
            make_schedule(2),
            {"vault"},
            tensor_for(sequence, (Fraction(1, 2), Fraction(1, 3))),
            {"source"},
        )

        self.assertEqual(result, Fraction(1, 6))

    def test_propagation_is_synchronous_within_one_transition(self):
        first = propagation_edge("first", "source", "tool")
        second = propagation_edge("second", "tool", "vault")
        sequence = make_sequence(((first, second),))

        result = evaluate_fixed_tensor_risk_exact(
            sequence,
            make_schedule(1),
            {"vault"},
            tensor_for(sequence, (Fraction(1), Fraction(1))),
            {"source"},
        )

        self.assertEqual(result, Fraction(0))

    def test_uncompromised_owner_does_not_block_propagation(self):
        edge = propagation_edge("edge")
        sequence = make_sequence(((edge,),))

        result = evaluate_fixed_tensor_risk_exact(
            sequence,
            make_schedule(1),
            {"vault"},
            tensor_for(sequence, (Fraction(2, 5),)),
            {"source"},
        )

        self.assertEqual(result, Fraction(2, 5))

    def test_allocation_disabled_propagation_has_zero_risk(self):
        edge = propagation_edge("edge")
        sequence = make_sequence(((edge,),))

        result = evaluate_fixed_tensor_risk_exact(
            sequence,
            make_schedule(1, BLOCKED),
            {"vault"},
            tensor_for(sequence, (Fraction(1),)),
            {"source"},
        )

        self.assertEqual(result, Fraction(0))

    def test_compromise_persists_through_disappearance(self):
        first = propagation_edge("to-tool", "source", "tool")
        last = propagation_edge("to-vault", "tool", "vault")
        no_tool = (OWNER, SOURCE, VAULT)
        sequence = make_sequence(
            ((first,), (), (last,)),
            node_sets=(ALL_NODES, no_tool, ALL_NODES, ALL_NODES),
        )

        result = evaluate_fixed_tensor_risk_exact(
            sequence,
            make_schedule(3),
            {"vault"},
            tensor_for(sequence, (1, 1)),
            {"source"},
        )

        self.assertEqual(result, Fraction(1))

    def test_protected_compromise_at_terminal_state_counts(self):
        first = propagation_edge("first", "source", "tool")
        second = propagation_edge("second", "tool", "vault")
        sequence = make_sequence(((first,), (second,)))

        result = evaluate_fixed_tensor_risk_exact(
            sequence,
            make_schedule(2),
            {"vault"},
            tensor_for(sequence, (Fraction(1, 2), Fraction(1, 3))),
            {"source"},
        )

        self.assertEqual(result, Fraction(1, 6))

    def test_repeated_edge_id_at_distinct_times_is_distinct(self):
        repeated = propagation_edge("repeated")
        sequence = make_sequence(((repeated,), (repeated,)))
        probabilities = {
            EdgeTimeCoordinate("repeated", 0): Fraction(1, 2),
            EdgeTimeCoordinate("repeated", 1): Fraction(1, 3),
        }

        result = evaluate_fixed_tensor_risk_exact(
            sequence,
            make_schedule(2),
            {"vault"},
            probabilities,
            {"source"},
        )

        self.assertEqual(result, Fraction(2, 3))

    def test_terminal_graph_edges_are_excluded(self):
        terminal_edge = propagation_edge("terminal-edge")
        sequence = make_sequence(
            ((),),
            terminal_edges=(terminal_edge,),
        )

        result = evaluate_fixed_tensor_risk_exact(
            sequence,
            make_schedule(1),
            {"vault"},
            {},
            {"source"},
        )

        self.assertEqual(result, Fraction(0))

    def test_incomplete_and_extra_coordinates_are_rejected(self):
        first = propagation_edge("first")
        sequence = make_sequence(((first,),))
        expected = EdgeTimeCoordinate("first", 0)

        with self.assertRaisesRegex(ValueError, "Missing coordinates"):
            evaluate_fixed_tensor_risk_exact(
                sequence,
                make_schedule(1),
                {"vault"},
                {},
                {"source"},
            )

        with self.assertRaisesRegex(ValueError, "unexpected coordinates"):
            evaluate_fixed_tensor_risk_exact(
                sequence,
                make_schedule(1),
                {"vault"},
                {
                    expected: Fraction(1, 2),
                    EdgeTimeCoordinate("extra", 0): Fraction(1, 2),
                },
                {"source"},
            )

        with self.assertRaisesRegex(TypeError, "Every probability tensor key"):
            evaluate_fixed_tensor_risk_exact(
                sequence,
                make_schedule(1),
                {"vault"},
                {"first": Fraction(1, 2)},
                {"source"},
            )

        with self.assertRaisesRegex(ValueError, "unexpected coordinates"):
            evaluate_fixed_tensor_risk_exact(
                sequence,
                make_schedule(1),
                {"vault"},
                {
                    expected: Fraction(1, 2),
                    EdgeTimeCoordinate("terminal-edge", 1): Fraction(1),
                },
                {"source"},
            )

    def test_invalid_probability_values_are_rejected(self):
        edge = propagation_edge("edge")
        sequence = make_sequence(((edge,),))
        coordinate = EdgeTimeCoordinate("edge", 0)

        for value in (True, float("nan"), float("inf"), -0.1, 1.1):
            with self.subTest(value=value):
                with self.assertRaises((TypeError, ValueError)):
                    evaluate_fixed_tensor_risk_exact(
                        sequence,
                        make_schedule(1),
                        {"vault"},
                        {coordinate: value},
                        {"source"},
                    )

    def test_probability_boundaries_zero_and_one(self):
        edge = propagation_edge("edge")
        sequence = make_sequence(((edge,),))
        coordinate = EdgeTimeCoordinate("edge", 0)

        zero = evaluate_fixed_tensor_risk_exact(
            sequence,
            make_schedule(1),
            {"vault"},
            {coordinate: 0},
            {"source"},
        )
        one = evaluate_fixed_tensor_risk_exact(
            sequence,
            make_schedule(1),
            {"vault"},
            {coordinate: 1},
            {"source"},
        )

        self.assertEqual(zero, Fraction(0))
        self.assertEqual(one, Fraction(1))

    def test_float_is_interpreted_as_exact_binary_value(self):
        edge = propagation_edge("edge")
        sequence = make_sequence(((edge,),))
        probability = 0.1

        result = evaluate_fixed_tensor_risk_exact(
            sequence,
            make_schedule(1),
            {"vault"},
            tensor_for(sequence, (probability,)),
            {"source"},
        )

        self.assertEqual(result, Fraction.from_float(probability))

    def test_evaluator_does_not_call_production_transition_or_sampler(self):
        edge = propagation_edge("edge")
        sequence = make_sequence(((edge,),))

        with (
            patch(
                "rbco.propagation.engine.transition",
                side_effect=AssertionError("production transition called"),
            ),
            patch(
                "rbco.propagation.engine.sample_attempt_outcomes",
                side_effect=AssertionError("production sampler called"),
            ),
            patch(
                "rbco.propagation.engine.simulate_horizon",
                side_effect=AssertionError("production simulator called"),
            ),
        ):
            result = evaluate_fixed_tensor_risk_exact(
                sequence,
                make_schedule(1),
                {"vault"},
                tensor_for(sequence, (Fraction(1, 3),)),
                {"source"},
            )

        self.assertEqual(result, Fraction(1, 3))

    def test_inputs_are_not_mutated(self):
        edge = propagation_edge("edge")
        sequence = make_sequence(((edge,),))
        schedule = make_schedule(1)
        coordinate = EdgeTimeCoordinate("edge", 0)
        tensor = {coordinate: Fraction(1, 2)}
        original_snapshots = sequence.snapshots
        original_grants = schedule.allocations[0].grants
        original_tensor = dict(tensor)

        evaluate_fixed_tensor_risk_exact(
            sequence,
            schedule,
            {"vault"},
            tensor,
            {"source"},
        )

        self.assertIs(sequence.snapshots, original_snapshots)
        self.assertEqual(schedule.allocations[0].grants, original_grants)
        self.assertEqual(tensor, original_tensor)

    def test_coordinate_limit_is_configurable_and_enforced(self):
        edges = tuple(
            propagation_edge(f"edge-{index}", "source", "tool")
            for index in range(DEFAULT_MAX_EXACT_COORDINATES + 1)
        )
        sequence = make_sequence((edges,))
        tensor = tensor_for(sequence, tuple(Fraction(0) for _ in edges))

        with self.assertRaisesRegex(ValueError, "supports at most"):
            evaluate_fixed_tensor_risk_exact(
                sequence,
                make_schedule(1),
                {"vault"},
                tensor,
                {"source"},
            )

        one_edge_sequence = make_sequence(
            ((propagation_edge("single", "source", "tool"),),)
        )
        one_edge_tensor = tensor_for(one_edge_sequence, (Fraction(0),))

        with self.assertRaisesRegex(ValueError, "supports at most"):
            evaluate_fixed_tensor_risk_exact(
                one_edge_sequence,
                make_schedule(1),
                {"vault"},
                one_edge_tensor,
                {"source"},
                max_coordinates=0,
            )

        result = evaluate_fixed_tensor_risk_exact(
            one_edge_sequence,
            make_schedule(1),
            {"vault"},
            one_edge_tensor,
            {"source"},
            max_coordinates=1,
        )
        self.assertEqual(result, Fraction(0))


if __name__ == "__main__":
    unittest.main()

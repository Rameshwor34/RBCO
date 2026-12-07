import math
import unittest
from dataclasses import FrozenInstanceError
from fractions import Fraction

from rbco.graphs.types import (
    GraphSequence,
    GraphSnapshot,
    NetworkNode,
    NodeType,
    PropagationEdge,
)
from rbco.uncertainty import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)


def make_graph_sequence():
    agent = NetworkNode(
        "agent",
        NodeType.AGENT,
        True,
        {"invoke"},
    )
    tool = NetworkNode("tool", NodeType.TOOL, True)
    protected = NetworkNode(
        "protected",
        NodeType.PROTECTED_RESOURCE,
        True,
    )

    nodes = (agent, tool, protected)

    edge_1 = PropagationEdge(
        "edge-1",
        "agent",
        "tool",
        "invoke",
        "agent",
    )
    edge_2 = PropagationEdge(
        "edge-2",
        "tool",
        "protected",
        "invoke",
        "agent",
    )

    snapshot_0 = GraphSnapshot(
        0, nodes, (edge_1,), {"edge-1": 0.1}
    )
    snapshot_1 = GraphSnapshot(
        1,
        nodes,
        (edge_1, edge_2),
        {"edge-1": 0.2, "edge-2": 0.3},
    )

    # Terminal edges do not define transition coordinates.
    snapshot_2 = GraphSnapshot(2, nodes, (edge_1,), None)

    return GraphSequence((snapshot_0, snapshot_1, snapshot_2))


def make_valid_uncertainty_set():
    nominal = {
        EdgeTimeCoordinate("edge-1", 0): 0.1,
        EdgeTimeCoordinate("edge-1", 1): 0.2,
        EdgeTimeCoordinate("edge-2", 1): 0.3,
    }
    upper = {
        EdgeTimeCoordinate("edge-1", 0): 0.4,
        EdgeTimeCoordinate("edge-1", 1): 0.5,
        EdgeTimeCoordinate("edge-2", 1): 0.7,
    }
    return BudgetedProbabilityUncertaintySet(nominal, upper, 1.5)


class TestEdgeTimeCoordinate(unittest.TestCase):

    def test_valid_coordinate(self):
        coordinate = EdgeTimeCoordinate("edge-1", 2)
        self.assertEqual(coordinate.edge_id, "edge-1")
        self.assertEqual(coordinate.time_index, 2)

    def test_edge_id_must_be_string(self):
        with self.assertRaises(TypeError):
            EdgeTimeCoordinate(123, 0)

    def test_empty_edge_id_rejected(self):
        with self.assertRaises(ValueError):
            EdgeTimeCoordinate("", 0)

    def test_outer_whitespace_rejected(self):
        with self.assertRaises(ValueError):
            EdgeTimeCoordinate(" edge-1", 0)

    def test_negative_time_rejected(self):
        with self.assertRaises(ValueError):
            EdgeTimeCoordinate("edge-1", -1)

    def test_boolean_time_rejected(self):
        with self.assertRaises(ValueError):
            EdgeTimeCoordinate("edge-1", True)

    def test_non_integer_time_rejected(self):
        with self.assertRaises(ValueError):
            EdgeTimeCoordinate("edge-1", 1.0)

    def test_same_edge_at_different_times_is_distinct(self):
        first = EdgeTimeCoordinate("edge-1", 0)
        second = EdgeTimeCoordinate("edge-1", 1)
        self.assertNotEqual(first, second)
        self.assertEqual(len({first, second}), 2)

    def test_coordinate_is_immutable(self):
        coordinate = EdgeTimeCoordinate("edge-1", 0)
        with self.assertRaises(FrozenInstanceError):
            coordinate.time_index = 1


class TestBudgetedProbabilityUncertaintySet(unittest.TestCase):

    def test_valid_uncertainty_set(self):
        uncertainty = make_valid_uncertainty_set()
        self.assertEqual(uncertainty.size, 3)
        self.assertEqual(uncertainty.gamma_u, 1.5)

    def test_coordinate_order_is_deterministic(self):
        self.assertEqual(
            make_valid_uncertainty_set().coordinates,
            (
                EdgeTimeCoordinate("edge-1", 0),
                EdgeTimeCoordinate("edge-1", 1),
                EdgeTimeCoordinate("edge-2", 1),
            ),
        )

    def test_nominal_mapping_is_copied(self):
        coordinate = EdgeTimeCoordinate("edge-1", 0)
        nominal = {coordinate: 0.1}
        upper = {coordinate: 0.4}
        uncertainty = BudgetedProbabilityUncertaintySet(
            nominal, upper, 0.5
        )
        nominal[coordinate] = 0.3
        self.assertEqual(
            uncertainty.nominal_probabilities[coordinate], 0.1
        )

    def test_upper_mapping_is_copied(self):
        coordinate = EdgeTimeCoordinate("edge-1", 0)
        nominal = {coordinate: 0.1}
        upper = {coordinate: 0.4}
        uncertainty = BudgetedProbabilityUncertaintySet(
            nominal, upper, 0.5
        )
        upper[coordinate] = 0.9
        self.assertEqual(
            uncertainty.upper_probabilities[coordinate], 0.4
        )

    def test_nominal_mapping_is_immutable(self):
        uncertainty = make_valid_uncertainty_set()
        coordinate = EdgeTimeCoordinate("edge-1", 0)
        with self.assertRaises(TypeError):
            uncertainty.nominal_probabilities[coordinate] = 0.2

    def test_upper_mapping_is_immutable(self):
        uncertainty = make_valid_uncertainty_set()
        coordinate = EdgeTimeCoordinate("edge-1", 0)
        with self.assertRaises(TypeError):
            uncertainty.upper_probabilities[coordinate] = 0.8

    def test_dataclass_is_immutable(self):
        uncertainty = make_valid_uncertainty_set()
        with self.assertRaises(FrozenInstanceError):
            uncertainty.gamma_u = 0.0

    def test_mappings_must_be_mappings(self):
        with self.assertRaises(TypeError):
            BudgetedProbabilityUncertaintySet([], {}, 0)

    def test_invalid_coordinate_key_rejected(self):
        with self.assertRaises(TypeError):
            BudgetedProbabilityUncertaintySet(
                {"edge-1": 0.1}, {"edge-1": 0.2}, 0
            )

    def test_mapping_coordinate_domains_must_match(self):
        first = EdgeTimeCoordinate("edge-1", 0)
        second = EdgeTimeCoordinate("edge-2", 0)
        with self.assertRaises(ValueError):
            BudgetedProbabilityUncertaintySet(
                {first: 0.1}, {second: 0.2}, 0
            )

    def test_probability_boundaries_accepted(self):
        c0 = EdgeTimeCoordinate("edge-0", 0)
        c1 = EdgeTimeCoordinate("edge-1", 0)
        uncertainty = BudgetedProbabilityUncertaintySet(
            {c0: 0.0, c1: 1.0},
            {c0: 0.0, c1: 1.0},
            1,
        )
        self.assertEqual(uncertainty.size, 2)

    def test_upper_probability_below_nominal_rejected(self):
        coordinate = EdgeTimeCoordinate("edge-1", 0)
        with self.assertRaises(ValueError):
            BudgetedProbabilityUncertaintySet(
                {coordinate: 0.5}, {coordinate: 0.4}, 0
            )

    def test_boolean_nominal_probability_rejected(self):
        coordinate = EdgeTimeCoordinate("edge-1", 0)
        with self.assertRaises(TypeError):
            BudgetedProbabilityUncertaintySet(
                {coordinate: True}, {coordinate: 1.0}, 0
            )

    def test_boolean_upper_probability_rejected(self):
        coordinate = EdgeTimeCoordinate("edge-1", 0)
        with self.assertRaises(TypeError):
            BudgetedProbabilityUncertaintySet(
                {coordinate: 0.0}, {coordinate: False}, 0
            )

    def test_nan_probability_rejected(self):
        coordinate = EdgeTimeCoordinate("edge-1", 0)
        with self.assertRaises(ValueError):
            BudgetedProbabilityUncertaintySet(
                {coordinate: math.nan}, {coordinate: 1.0}, 0
            )

    def test_infinite_probability_rejected(self):
        coordinate = EdgeTimeCoordinate("edge-1", 0)
        with self.assertRaises(ValueError):
            BudgetedProbabilityUncertaintySet(
                {coordinate: 0.0}, {coordinate: math.inf}, 0
            )

    def test_out_of_range_probability_rejected(self):
        coordinate = EdgeTimeCoordinate("edge-1", 0)
        with self.assertRaises(ValueError):
            BudgetedProbabilityUncertaintySet(
                {coordinate: -0.1}, {coordinate: 1.0}, 0
            )

    def test_boolean_budget_rejected(self):
        with self.assertRaises(TypeError):
            BudgetedProbabilityUncertaintySet({}, {}, True)

    def test_nan_budget_rejected(self):
        with self.assertRaises(ValueError):
            BudgetedProbabilityUncertaintySet({}, {}, math.nan)

    def test_infinite_budget_rejected(self):
        with self.assertRaises(ValueError):
            BudgetedProbabilityUncertaintySet({}, {}, math.inf)

    def test_negative_budget_rejected(self):
        with self.assertRaises(ValueError):
            BudgetedProbabilityUncertaintySet({}, {}, -0.1)

    def test_budget_above_coordinate_count_rejected(self):
        coordinate = EdgeTimeCoordinate("edge-1", 0)
        with self.assertRaises(ValueError):
            BudgetedProbabilityUncertaintySet(
                {coordinate: 0.1}, {coordinate: 0.5}, 1.1
            )

    def test_zero_budget_accepted(self):
        uncertainty = make_valid_uncertainty_set()
        zero_budget = BudgetedProbabilityUncertaintySet(
            uncertainty.nominal_probabilities,
            uncertainty.upper_probabilities,
            0,
        )
        self.assertEqual(zero_budget.gamma_u, 0.0)

    def test_full_budget_accepted(self):
        uncertainty = make_valid_uncertainty_set()
        full_budget = BudgetedProbabilityUncertaintySet(
            uncertainty.nominal_probabilities,
            uncertainty.upper_probabilities,
            uncertainty.size,
        )
        self.assertEqual(
            full_budget.gamma_u, float(uncertainty.size)
        )

    def test_empty_domain_only_allows_zero_budget(self):
        uncertainty = BudgetedProbabilityUncertaintySet({}, {}, 0)
        self.assertEqual(uncertainty.size, 0)
        self.assertEqual(uncertainty.coordinates, ())
        with self.assertRaises(ValueError):
            BudgetedProbabilityUncertaintySet({}, {}, 0.1)

    def test_validates_against_graph_sequence(self):
        make_valid_uncertainty_set().validate_against(
            make_graph_sequence()
        )

    def test_repeated_edge_id_has_distinct_time_coordinates(self):
        coordinates = make_valid_uncertainty_set().coordinates
        self.assertIn(EdgeTimeCoordinate("edge-1", 0), coordinates)
        self.assertIn(EdgeTimeCoordinate("edge-1", 1), coordinates)

    def test_terminal_snapshot_edge_is_excluded(self):
        coordinates = make_valid_uncertainty_set().coordinates
        self.assertNotIn(EdgeTimeCoordinate("edge-1", 2), coordinates)

    def test_missing_graph_coordinate_rejected(self):
        uncertainty = make_valid_uncertainty_set()
        nominal = dict(uncertainty.nominal_probabilities)
        upper = dict(uncertainty.upper_probabilities)
        coordinate = EdgeTimeCoordinate("edge-2", 1)
        del nominal[coordinate]
        del upper[coordinate]
        incomplete = BudgetedProbabilityUncertaintySet(
            nominal, upper, 1
        )
        with self.assertRaises(ValueError):
            incomplete.validate_against(make_graph_sequence())

    def test_unexpected_terminal_coordinate_rejected(self):
        uncertainty = make_valid_uncertainty_set()
        nominal = dict(uncertainty.nominal_probabilities)
        upper = dict(uncertainty.upper_probabilities)
        coordinate = EdgeTimeCoordinate("edge-1", 2)
        nominal[coordinate] = 0.1
        upper[coordinate] = 0.4
        terminal_set = BudgetedProbabilityUncertaintySet(
            nominal, upper, 1
        )
        with self.assertRaises(ValueError):
            terminal_set.validate_against(make_graph_sequence())

    def test_nominal_probability_mismatch_rejected(self):
        uncertainty = make_valid_uncertainty_set()
        nominal = dict(uncertainty.nominal_probabilities)
        upper = dict(uncertainty.upper_probabilities)
        nominal[EdgeTimeCoordinate("edge-1", 0)] = 0.15
        mismatched = BudgetedProbabilityUncertaintySet(
            nominal, upper, 1
        )
        with self.assertRaises(ValueError):
            mismatched.validate_against(make_graph_sequence())

    def test_wrong_graph_sequence_type_rejected(self):
        with self.assertRaises(TypeError):
            make_valid_uncertainty_set().validate_against(object())


    def test_materializes_nominal_tensor_at_zero_deviation(self):
        uncertainty = make_valid_uncertainty_set()
        deviations = {c: 0.0 for c in uncertainty.coordinates}
        probabilities = uncertainty.materialize_probabilities(deviations)
        self.assertEqual(
            dict(probabilities),
            dict(uncertainty.nominal_probabilities),
        )

    def test_materializes_upper_probability_for_unit_deviation(self):
        uncertainty = make_valid_uncertainty_set()
        coordinate = EdgeTimeCoordinate("edge-1", 0)
        deviations = {c: 0.0 for c in uncertainty.coordinates}
        deviations[coordinate] = 1.0
        probabilities = uncertainty.materialize_probabilities(deviations)
        self.assertEqual(
            probabilities[coordinate],
            uncertainty.upper_probabilities[coordinate],
        )

    def test_materializes_partial_deviation(self):
        uncertainty = make_valid_uncertainty_set()
        coordinate = EdgeTimeCoordinate("edge-1", 0)
        deviations = {c: 0.0 for c in uncertainty.coordinates}
        deviations[coordinate] = 0.5
        probabilities = uncertainty.materialize_probabilities(deviations)
        expected = 0.1 + (0.4 - 0.1) * 0.5
        self.assertAlmostEqual(probabilities[coordinate], expected)

    def test_materialization_respects_global_budget(self):
        uncertainty = make_valid_uncertainty_set()
        deviations = {c: 0.5 for c in uncertainty.coordinates}
        probabilities = uncertainty.materialize_probabilities(deviations)
        self.assertEqual(len(probabilities), uncertainty.size)

    def test_materialized_mapping_is_immutable(self):
        uncertainty = make_valid_uncertainty_set()
        deviations = {c: 0.0 for c in uncertainty.coordinates}
        probabilities = uncertainty.materialize_probabilities(deviations)
        with self.assertRaises(TypeError):
            probabilities[uncertainty.coordinates[0]] = 0.9

    def test_materialization_requires_mapping(self):
        uncertainty = make_valid_uncertainty_set()
        with self.assertRaises(TypeError):
            uncertainty.materialize_probabilities([])

    def test_materialization_rejects_missing_coordinate(self):
        uncertainty = make_valid_uncertainty_set()
        deviations = {c: 0.0 for c in uncertainty.coordinates}
        deviations.pop(uncertainty.coordinates[0])
        with self.assertRaises(ValueError):
            uncertainty.materialize_probabilities(deviations)

    def test_materialization_rejects_unexpected_coordinate(self):
        uncertainty = make_valid_uncertainty_set()
        deviations = {c: 0.0 for c in uncertainty.coordinates}
        deviations[EdgeTimeCoordinate("unexpected-edge", 0)] = 0.0
        with self.assertRaises(ValueError):
            uncertainty.materialize_probabilities(deviations)

    def test_materialization_rejects_boolean_deviation(self):
        uncertainty = make_valid_uncertainty_set()
        deviations = {c: 0.0 for c in uncertainty.coordinates}
        deviations[uncertainty.coordinates[0]] = True
        with self.assertRaises(TypeError):
            uncertainty.materialize_probabilities(deviations)

    def test_materialization_rejects_nonfinite_deviation(self):
        uncertainty = make_valid_uncertainty_set()
        deviations = {c: 0.0 for c in uncertainty.coordinates}
        deviations[uncertainty.coordinates[0]] = math.nan
        with self.assertRaises(ValueError):
            uncertainty.materialize_probabilities(deviations)

    def test_materialization_rejects_deviation_outside_unit_interval(self):
        uncertainty = make_valid_uncertainty_set()
        deviations = {c: 0.0 for c in uncertainty.coordinates}
        deviations[uncertainty.coordinates[0]] = 1.01
        with self.assertRaises(ValueError):
            uncertainty.materialize_probabilities(deviations)

    def test_materialization_rejects_budget_excess(self):
        uncertainty = make_valid_uncertainty_set()
        deviations = {c: 0.6 for c in uncertainty.coordinates}
        with self.assertRaises(ValueError):
            uncertainty.materialize_probabilities(deviations)

    def test_materialization_rejects_exact_binary_budget_excess(self):
        first = EdgeTimeCoordinate("first", 0)
        second = EdgeTimeCoordinate("second", 0)
        uncertainty = BudgetedProbabilityUncertaintySet(
            {first: 0.0, second: 0.0},
            {first: 1.0, second: 1.0},
            0.5,
        )
        deviations = {
            first: 0.5,
            second: 2.0**-55,
        }

        with self.assertRaisesRegex(ValueError, "exceeds gamma_u"):
            uncertainty.materialize_probabilities(deviations)

    def test_materialization_preserves_rational_deviations_exactly(self):
        coordinate = EdgeTimeCoordinate("only", 0)
        uncertainty = BudgetedProbabilityUncertaintySet(
            {coordinate: 0.0},
            {coordinate: 1.0},
            Fraction(1, 3),
        )

        probabilities = uncertainty.materialize_probabilities(
            {coordinate: Fraction(1, 3)}
        )
        self.assertAlmostEqual(probabilities[coordinate], 1 / 3)

        with self.assertRaisesRegex(ValueError, "exceeds gamma_u"):
            uncertainty.materialize_probabilities(
                {coordinate: Fraction(1, 3) + Fraction(1, 2**55)}
            )

    def test_materialization_rejects_huge_rationals_with_value_error(self):
        coordinate = EdgeTimeCoordinate("only", 0)
        uncertainty = BudgetedProbabilityUncertaintySet(
            {coordinate: 0.0},
            {coordinate: 1.0},
            1.0,
        )

        with self.assertRaisesRegex(ValueError, "lie in \\[0, 1\\]"):
            uncertainty.materialize_probabilities(
                {coordinate: Fraction(10**400)}
            )

        tiny = Fraction(1, 10**400)
        probabilities = uncertainty.materialize_probabilities(
            {coordinate: tiny}
        )
        self.assertGreaterEqual(probabilities[coordinate], 0.0)

    def test_materialization_does_not_mutate_uncertainty_set(self):
        uncertainty = make_valid_uncertainty_set()
        original_nominal = dict(uncertainty.nominal_probabilities)
        original_upper = dict(uncertainty.upper_probabilities)
        deviations = {c: 0.5 for c in uncertainty.coordinates}
        uncertainty.materialize_probabilities(deviations)
        self.assertEqual(
            dict(uncertainty.nominal_probabilities), original_nominal
        )
        self.assertEqual(
            dict(uncertainty.upper_probabilities), original_upper
        )

    def test_zero_budget_allows_only_nominal_tensor(self):
        base = make_valid_uncertainty_set()
        uncertainty = BudgetedProbabilityUncertaintySet(
            base.nominal_probabilities,
            base.upper_probabilities,
            0.0,
        )
        zero = {c: 0.0 for c in uncertainty.coordinates}
        uncertainty.materialize_probabilities(zero)
        positive = dict(zero)
        positive[uncertainty.coordinates[0]] = 0.01
        with self.assertRaises(ValueError):
            uncertainty.materialize_probabilities(positive)

    def test_full_budget_allows_upper_tensor(self):
        base = make_valid_uncertainty_set()
        uncertainty = BudgetedProbabilityUncertaintySet(
            base.nominal_probabilities,
            base.upper_probabilities,
            float(base.size),
        )
        full = {c: 1.0 for c in uncertainty.coordinates}
        probabilities = uncertainty.materialize_probabilities(full)
        self.assertEqual(
            dict(probabilities),
            dict(uncertainty.upper_probabilities),
        )


if __name__ == "__main__":
    unittest.main()
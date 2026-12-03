from fractions import Fraction
import unittest
from dataclasses import FrozenInstanceError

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
from rbco.risk.exact import evaluate_fixed_tensor_risk_exact
from rbco.risk.robust_objective import (
    RobustRiskPolynomial,
    build_robust_risk_polynomial,
)
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)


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


def edge(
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
    nominal_probabilities: tuple[dict[str, float], ...] | None = None,
    terminal_edges: tuple[PropagationEdge, ...] = (),
) -> GraphSequence:
    if nominal_probabilities is None:
        nominal_probabilities = tuple(
            {item.edge_id: 0.0 for item in edges}
            for edges in transition_edges
        )

    snapshots = []

    for time_index, edges in enumerate(transition_edges):
        snapshots.append(
            GraphSnapshot(
                time_index,
                ALL_NODES,
                edges,
                nominal_probabilities[time_index],
            )
        )

    snapshots.append(
        GraphSnapshot(
            len(transition_edges),
            ALL_NODES,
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


def make_uncertainty_set(
    sequence: GraphSequence,
    gamma_u: float,
    upper_probabilities: dict[EdgeTimeCoordinate, float] | None = None,
) -> BudgetedProbabilityUncertaintySet:
    nominal = {}

    for snapshot in sequence.transition_snapshots:
        for item in snapshot.propagation_edges:
            coordinate = EdgeTimeCoordinate(item.edge_id, snapshot.time_index)
            nominal[coordinate] = snapshot.propagation_probabilities[item.edge_id]

    if upper_probabilities is None:
        upper_probabilities = {
            coordinate: 1.0
            for coordinate in nominal
        }

    return BudgetedProbabilityUncertaintySet(
        nominal,
        upper_probabilities,
        gamma_u,
    )


def exact_probability(value: float) -> Fraction:
    return Fraction.from_float(value)


def probability_tensor(
    uncertainty: BudgetedProbabilityUncertaintySet,
    deviations: dict[EdgeTimeCoordinate, Fraction],
) -> dict[EdgeTimeCoordinate, Fraction]:
    return {
        coordinate: (
            exact_probability(uncertainty.nominal_probabilities[coordinate])
            + (
                exact_probability(uncertainty.upper_probabilities[coordinate])
                - exact_probability(
                    uncertainty.nominal_probabilities[coordinate]
                )
            )
            * deviations[coordinate]
        )
        for coordinate in uncertainty.coordinates
    }


def build(
    sequence: GraphSequence,
    uncertainty: BudgetedProbabilityUncertaintySet,
    initial_compromised: set[str] | frozenset[str] = frozenset({"source"}),
    allocation: CapabilityAllocation = GRANTED,
) -> RobustRiskPolynomial:
    return build_robust_risk_polynomial(
        sequence,
        make_schedule(sequence.horizon, allocation),
        {"vault"},
        uncertainty,
        initial_compromised,
    )


class TestRobustRiskPolynomial(unittest.TestCase):
    def assert_matches_fixed_tensor(
        self,
        polynomial: RobustRiskPolynomial,
        uncertainty: BudgetedProbabilityUncertaintySet,
        deviations: dict[EdgeTimeCoordinate, Fraction],
        expected: Fraction,
        sequence: GraphSequence,
        *,
        initial_compromised: set[str] | frozenset[str] = frozenset({"source"}),
        allocation: CapabilityAllocation = GRANTED,
    ) -> None:
        tensor = probability_tensor(uncertainty, deviations)

        self.assertEqual(
            polynomial.evaluate_deviations(deviations),
            expected,
        )
        self.assertEqual(
            polynomial.evaluate_probabilities(tensor),
            expected,
        )
        self.assertEqual(
            evaluate_fixed_tensor_risk_exact(
                sequence,
                make_schedule(sequence.horizon, allocation),
                {"vault"},
                tensor,
                initial_compromised,
            ),
            expected,
        )

    def test_one_coordinate_affine_probability(self):
        edge_1 = edge("edge")
        sequence = make_sequence(
            ((edge_1,),),
            nominal_probabilities=({"edge": 0.25},),
        )
        uncertainty = make_uncertainty_set(
            sequence,
            0.5,
            {EdgeTimeCoordinate("edge", 0): 0.75},
        )
        polynomial = build(sequence, uncertainty)
        coordinate = EdgeTimeCoordinate("edge", 0)
        deviations = {coordinate: Fraction(1, 2)}

        self.assertEqual(
            polynomial.probability_coefficients,
            (Fraction(0), Fraction(1)),
        )
        self.assertEqual(
            polynomial.deviation_coefficients,
            (Fraction(1, 4), Fraction(1, 2)),
        )
        self.assert_matches_fixed_tensor(
            polynomial,
            uncertainty,
            deviations,
            Fraction(1, 2),
            sequence,
        )
        self.assertEqual(
            polynomial.evaluate_deviations(
                {coordinate: Fraction(1, 2)}
            ),
            Fraction(1, 2),
        )

    def test_zero_width_uncertainty_coordinate_has_no_deviation_terms(self):
        first = edge("edge-a")
        second = edge("edge-b")
        sequence = make_sequence(
            ((first, second),),
            nominal_probabilities=({"edge-a": 0.25, "edge-b": 0.0},),
        )
        fixed = EdgeTimeCoordinate("edge-a", 0)
        variable = EdgeTimeCoordinate("edge-b", 0)
        uncertainty = make_uncertainty_set(
            sequence,
            1.0,
            {fixed: 0.25, variable: 1.0},
        )

        polynomial = build(sequence, uncertainty)

        self.assertEqual(polynomial.coordinates, (fixed, variable))
        self.assertEqual(
            polynomial.probability_coefficients,
            (Fraction(0), Fraction(1), Fraction(1), Fraction(-1)),
        )
        self.assertEqual(
            polynomial.deviation_coefficients,
            (
                Fraction(1, 4),
                Fraction(0),
                Fraction(3, 4),
                Fraction(0),
            ),
        )

        deviations = {
            fixed: Fraction(1, 2),
            variable: Fraction(1, 4),
        }
        self.assertEqual(
            polynomial.evaluate_deviations(deviations),
            Fraction(7, 16),
        )
    def test_parallel_edges_have_or_probability_polynomial(self):
        first = edge("edge-a")
        second = edge("edge-b")
        sequence = make_sequence(((first, second),))
        uncertainty = make_uncertainty_set(sequence, 0.5)
        polynomial = build(sequence, uncertainty)
        first_coordinate = EdgeTimeCoordinate("edge-a", 0)
        second_coordinate = EdgeTimeCoordinate("edge-b", 0)
        deviations = {
            first_coordinate: Fraction(1, 2),
            second_coordinate: Fraction(0),
        }

        self.assertEqual(
            polynomial.probability_coefficients,
            (
                Fraction(0),
                Fraction(1),
                Fraction(1),
                Fraction(-1),
            ),
        )
        self.assert_matches_fixed_tensor(
            polynomial,
            uncertainty,
            deviations,
            Fraction(1, 2),
            sequence,
        )
        self.assertLessEqual(
            polynomial.evaluate_deviations(deviations),
            Fraction(1, 2),
        )

    def test_two_transition_chain_has_interior_maximum(self):
        first = edge("first", "source", "tool")
        second = edge("second", "tool", "vault")
        sequence = make_sequence(((first,), (second,)))
        uncertainty = make_uncertainty_set(sequence, 1.0)
        polynomial = build(sequence, uncertainty)
        first_coordinate = EdgeTimeCoordinate("first", 0)
        second_coordinate = EdgeTimeCoordinate("second", 1)

        self.assertEqual(
            polynomial.probability_coefficients,
            (
                Fraction(0),
                Fraction(0),
                Fraction(0),
                Fraction(1),
            ),
        )

        interior = {
            first_coordinate: Fraction(1, 2),
            second_coordinate: Fraction(1, 2),
        }
        self.assert_matches_fixed_tensor(
            polynomial,
            uncertainty,
            interior,
            Fraction(1, 4),
            sequence,
        )

        for vertex in (
            {first_coordinate: Fraction(0), second_coordinate: Fraction(0)},
            {first_coordinate: Fraction(1), second_coordinate: Fraction(0)},
            {first_coordinate: Fraction(0), second_coordinate: Fraction(1)},
        ):
            self.assertEqual(
                polynomial.evaluate_deviations(vertex),
                Fraction(0),
            )
            self.assert_matches_fixed_tensor(
                polynomial,
                uncertainty,
                vertex,
                Fraction(0),
                sequence,
            )

    def test_multitransition_chain_is_synchronous(self):
        first = edge("first", "source", "tool")
        inactive_same_step = edge("same-step", "tool", "vault")
        next_transition = edge("next-step", "tool", "vault")
        sequence = make_sequence(
            ((first, inactive_same_step), (next_transition,))
        )
        uncertainty = make_uncertainty_set(sequence, 1.0)
        polynomial = build(sequence, uncertainty)
        deviations = {
            EdgeTimeCoordinate("first", 0): Fraction(1, 2),
            EdgeTimeCoordinate("same-step", 0): Fraction(0),
            EdgeTimeCoordinate("next-step", 1): Fraction(1, 2),
        }

        self.assert_matches_fixed_tensor(
            polynomial,
            uncertainty,
            deviations,
            Fraction(1, 4),
            sequence,
        )
        self.assertEqual(
            polynomial.deviation_coefficients,
            (
                Fraction(0),
                Fraction(0),
                Fraction(0),
                Fraction(0),
                Fraction(0),
                Fraction(1),
                Fraction(0),
                Fraction(0),
            ),
        )

    def test_allocation_blocked_edge_has_zero_polynomial(self):
        edge_1 = edge("blocked")
        sequence = make_sequence(((edge_1,),))
        uncertainty = make_uncertainty_set(sequence, 1.0)
        polynomial = build(sequence, uncertainty, allocation=BLOCKED)
        deviations = {EdgeTimeCoordinate("blocked", 0): Fraction(1)}

        self.assertEqual(
            polynomial.probability_coefficients,
            (Fraction(0), Fraction(0)),
        )
        self.assertEqual(
            polynomial.deviation_coefficients,
            (Fraction(0), Fraction(0)),
        )
        self.assert_matches_fixed_tensor(
            polynomial,
            uncertainty,
            deviations,
            Fraction(0),
            sequence,
            allocation=BLOCKED,
        )

    def test_repeated_edge_id_at_distinct_times_has_distinct_variables(self):
        repeated = edge("repeated")
        sequence = make_sequence(((repeated,), (repeated,)))
        uncertainty = make_uncertainty_set(sequence, 0.5)
        polynomial = build(sequence, uncertainty)
        first = EdgeTimeCoordinate("repeated", 0)
        second = EdgeTimeCoordinate("repeated", 1)
        deviations = {
            first: Fraction(1, 2),
            second: Fraction(0),
        }

        self.assertEqual(polynomial.coordinates, (first, second))
        self.assertEqual(
            polynomial.deviation_coefficients,
            (
                Fraction(0),
                Fraction(1),
                Fraction(1),
                Fraction(-1),
            ),
        )
        self.assert_matches_fixed_tensor(
            polynomial,
            uncertainty,
            deviations,
            Fraction(1, 2),
            sequence,
        )

    def test_initially_protected_event_is_constant_one(self):
        edge_1 = edge("edge")
        sequence = make_sequence(((edge_1,),))
        uncertainty = make_uncertainty_set(sequence, 0.5)
        polynomial = build(
            sequence,
            uncertainty,
            initial_compromised={"vault"},
        )
        deviations = {EdgeTimeCoordinate("edge", 0): Fraction(0)}

        self.assertEqual(
            polynomial.probability_coefficients,
            (Fraction(1), Fraction(0)),
        )
        self.assertEqual(
            polynomial.deviation_coefficients,
            (Fraction(1), Fraction(0)),
        )
        self.assert_matches_fixed_tensor(
            polynomial,
            uncertainty,
            deviations,
            Fraction(1),
            sequence,
            initial_compromised={"vault"},
        )

    def test_terminal_state_protected_event_is_included(self):
        first = edge("first", "source", "tool")
        second = edge("second", "tool", "vault")
        sequence = make_sequence(((first,), (second,)))
        uncertainty = make_uncertainty_set(sequence, 2.0)
        polynomial = build(sequence, uncertainty)
        deviations = {
            EdgeTimeCoordinate("first", 0): Fraction(1),
            EdgeTimeCoordinate("second", 1): Fraction(1),
        }

        self.assert_matches_fixed_tensor(
            polynomial,
            uncertainty,
            deviations,
            Fraction(1),
            sequence,
        )

    def test_terminal_graph_edges_are_not_polynomial_coordinates(self):
        terminal_edge = edge("terminal")
        sequence = make_sequence(
            ((),),
            terminal_edges=(terminal_edge,),
        )
        uncertainty = BudgetedProbabilityUncertaintySet({}, {}, 0)
        polynomial = build(sequence, uncertainty)

        self.assertEqual(polynomial.coordinates, ())
        self.assertEqual(
            polynomial.probability_coefficients,
            (Fraction(0),),
        )
        self.assertEqual(
            polynomial.deviation_coefficients,
            (Fraction(0),),
        )
        self.assert_matches_fixed_tensor(
            polynomial,
            uncertainty,
            {},
            Fraction(0),
            sequence,
        )

    def test_float_parameters_use_exact_binary_rational_values(self):
        edge_1 = edge("edge")
        sequence = make_sequence(
            ((edge_1,),),
            nominal_probabilities=({"edge": 0.1},),
        )
        uncertainty = make_uncertainty_set(
            sequence,
            0.5,
            {EdgeTimeCoordinate("edge", 0): 0.3},
        )
        polynomial = build(sequence, uncertainty)
        nominal = Fraction.from_float(0.1)
        upper = Fraction.from_float(0.3)

        self.assertEqual(
            polynomial.deviation_coefficients,
            (nominal, upper - nominal),
        )
        self.assertTrue(
            all(
                isinstance(coefficient, Fraction)
                for coefficient in (
                    polynomial.probability_coefficients
                    + polynomial.deviation_coefficients
                )
            )
        )

    def test_fraction_parameters_follow_uncertainty_set_normalization(self):
        coordinate = EdgeTimeCoordinate("edge", 0)
        sequence = make_sequence(
            ((edge("edge"),),),
            nominal_probabilities=({"edge": float(Fraction(1, 3))},),
        )
        uncertainty = BudgetedProbabilityUncertaintySet(
            {coordinate: Fraction(1, 3)},
            {coordinate: Fraction(2, 3)},
            Fraction(1, 2),
        )
        polynomial = build(sequence, uncertainty)
        nominal = Fraction.from_float(float(Fraction(1, 3)))
        upper = Fraction.from_float(float(Fraction(2, 3)))

        self.assertEqual(
            polynomial.deviation_coefficients,
            (nominal, upper - nominal),
        )

    def test_invalid_coordinate_coverage_is_rejected(self):
        edge_1 = edge("edge")
        sequence = make_sequence(((edge_1,),))
        coordinate = EdgeTimeCoordinate("edge", 0)

        incomplete = BudgetedProbabilityUncertaintySet(
            {},
            {},
            0,
        )
        with self.assertRaisesRegex(ValueError, "exactly match"):
            build(sequence, incomplete)

        extra_terminal = BudgetedProbabilityUncertaintySet(
            {
                coordinate: 0.0,
                EdgeTimeCoordinate("terminal", 1): 0.0,
            },
            {
                coordinate: 1.0,
                EdgeTimeCoordinate("terminal", 1): 1.0,
            },
            1,
        )
        with self.assertRaisesRegex(ValueError, "exactly match"):
            build(sequence, extra_terminal)

    def test_invalid_probability_bounds_and_budget_are_rejected(self):
        coordinate = EdgeTimeCoordinate("edge", 0)

        invalid_sets = (
            ({coordinate: -0.1}, {coordinate: 1.0}, 0),
            ({coordinate: 0.5}, {coordinate: 0.4}, 0),
            ({coordinate: 0.0}, {coordinate: 1.1}, 0),
            ({coordinate: 0.0}, {coordinate: 1.0}, 1.1),
            ({coordinate: 0.0}, {coordinate: 1.0}, True),
            ({coordinate: float("nan")}, {coordinate: 1.0}, 0),
            ({coordinate: 0.0}, {coordinate: float("inf")}, 0),
        )

        for nominal, upper, gamma_u in invalid_sets:
            with self.subTest(nominal=nominal, upper=upper, gamma=gamma_u):
                with self.assertRaises((TypeError, ValueError)):
                    BudgetedProbabilityUncertaintySet(
                        nominal,
                        upper,
                        gamma_u,
                    )

    def test_coordinate_limit_is_checked_before_enumeration(self):
        edges = (edge("first"), edge("second"))
        sequence = make_sequence((edges,))
        uncertainty = make_uncertainty_set(sequence, 1.0)

        with self.assertRaisesRegex(ValueError, "supports at most"):
            build_robust_risk_polynomial(
                sequence,
                make_schedule(1),
                {"vault"},
                uncertainty,
                {"source"},
                max_coordinates=1,
            )

    def test_inputs_are_not_mutated(self):
        edge_1 = edge("edge")
        sequence = make_sequence(((edge_1,),))
        uncertainty = make_uncertainty_set(sequence, 0.5)
        schedule = make_schedule(1)
        original_snapshots = sequence.snapshots
        original_grants = schedule.allocations[0].grants
        original_nominal = dict(uncertainty.nominal_probabilities)
        original_upper = dict(uncertainty.upper_probabilities)

        build_robust_risk_polynomial(
            sequence,
            schedule,
            {"vault"},
            uncertainty,
            {"source"},
        )

        self.assertIs(sequence.snapshots, original_snapshots)
        self.assertEqual(schedule.allocations[0].grants, original_grants)
        self.assertEqual(
            dict(uncertainty.nominal_probabilities),
            original_nominal,
        )
        self.assertEqual(
            dict(uncertainty.upper_probabilities),
            original_upper,
        )

    def test_polynomial_representation_is_immutable(self):
        sequence = make_sequence(((edge("edge"),),))
        polynomial = build(
            sequence,
            make_uncertainty_set(sequence, 0.5),
        )

        with self.assertRaises(FrozenInstanceError):
            polynomial.gamma_u = Fraction(0)


if __name__ == "__main__":
    unittest.main()

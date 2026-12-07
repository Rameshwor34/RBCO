"""Exact tests for probability endpoint and degenerate cases.

These tests cover the materialization path's endpoint and degenerate
behaviour at the exact level: d = 0 (nominal), d = 1 (upper, when the
budget allows), zero-width coordinates (nominal == upper), and the
probability boundaries p = 0 and p = 1.

They complement test_exact_conversion.py, which covers the conversion
rule and the stored-float / exact-rational boundary. This file focuses
on the materialization contract and the degenerate probability cases.
"""

from __future__ import annotations

from fractions import Fraction
import unittest

from rbco.graphs.types import GraphSequence, GraphSnapshot, NetworkNode, NodeType, PropagationEdge
from rbco.allocations.types import CapabilityAllocation, CapabilityAllocationSchedule
from rbco.uncertainty.types import BudgetedProbabilityUncertaintySet, EdgeTimeCoordinate
from rbco.risk.robust_objective import build_robust_risk_polynomial


OWNER = NetworkNode("owner", NodeType.AGENT, True, frozenset({"invoke"}))
SOURCE = NetworkNode("source", NodeType.AGENT, True)
TOOL = NetworkNode("tool", NodeType.TOOL, True)
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
NODES = (OWNER, SOURCE, TOOL, VAULT)
GRANTED = CapabilityAllocation({("owner", "invoke")})


def edge(edge_id, source="source", target="vault"):
    return PropagationEdge(edge_id, source, target, "invoke", "owner")


def make_one_edge_sequence(nominal=0.0, upper=1.0):
    e = edge("e")
    return GraphSequence((
        GraphSnapshot(0, NODES, (e,), {"e": nominal}),
        GraphSnapshot(1, NODES, (), None),
    )), {EdgeTimeCoordinate("e", 0): upper}


def make_two_edge_sequence(nominal_a=0.0, upper_a=1.0, nominal_b=0.0, upper_b=1.0):
    a = edge("a", "source", "tool")
    b = edge("b", "tool", "vault")
    return GraphSequence((
        GraphSnapshot(0, NODES, (a,), {"a": nominal_a}),
        GraphSnapshot(1, NODES, (b,), {"b": nominal_b}),
        GraphSnapshot(2, NODES, (), None),
    )), {
        EdgeTimeCoordinate("a", 0): upper_a,
        EdgeTimeCoordinate("b", 1): upper_b,
    }


class TestMaterializationEndpoints(unittest.TestCase):
    """The materialization path reproduces nominal at d = 0 and upper at d = 1."""

    def test_d_equals_zero_yields_nominal(self):
        seq, upper_map = make_one_edge_sequence(nominal=0.25, upper=0.75)
        unc = BudgetedProbabilityUncertaintySet(
            {EdgeTimeCoordinate("e", 0): 0.25},
            upper_map,
            1.0,
        )
        result = unc.materialize_probabilities(
            {EdgeTimeCoordinate("e", 0): Fraction(0)}
        )
        self.assertEqual(result[EdgeTimeCoordinate("e", 0)], 0.25)

    def test_d_equals_one_yields_upper(self):
        seq, upper_map = make_one_edge_sequence(nominal=0.25, upper=0.75)
        unc = BudgetedProbabilityUncertaintySet(
            {EdgeTimeCoordinate("e", 0): 0.25},
            upper_map,
            1.0,
        )
        result = unc.materialize_probabilities(
            {EdgeTimeCoordinate("e", 0): Fraction(1)}
        )
        self.assertEqual(result[EdgeTimeCoordinate("e", 0)], 0.75)

    def test_d_equals_one_half_yields_midpoint(self):
        seq, upper_map = make_one_edge_sequence(nominal=0.25, upper=0.75)
        unc = BudgetedProbabilityUncertaintySet(
            {EdgeTimeCoordinate("e", 0): 0.25},
            upper_map,
            1.0,
        )
        result = unc.materialize_probabilities(
            {EdgeTimeCoordinate("e", 0): Fraction(1, 2)}
        )
        self.assertEqual(result[EdgeTimeCoordinate("e", 0)], 0.5)

    def test_materialized_probability_is_in_unit_interval(self):
        seq, upper_map = make_one_edge_sequence(nominal=0.1, upper=0.9)
        unc = BudgetedProbabilityUncertaintySet(
            {EdgeTimeCoordinate("e", 0): 0.1},
            upper_map,
            1.0,
        )
        for d in (Fraction(0), Fraction(1, 4), Fraction(1, 2), Fraction(3, 4), Fraction(1)):
            result = unc.materialize_probabilities(
                {EdgeTimeCoordinate("e", 0): d}
            )
            p = result[EdgeTimeCoordinate("e", 0)]
            self.assertTrue(0.0 <= p <= 1.0, p)

    def test_materialized_probabilities_are_floats(self):
        seq, upper_map = make_one_edge_sequence(nominal=0.25, upper=0.75)
        unc = BudgetedProbabilityUncertaintySet(
            {EdgeTimeCoordinate("e", 0): 0.25},
            upper_map,
            1.0,
        )
        result = unc.materialize_probabilities(
            {EdgeTimeCoordinate("e", 0): Fraction(1, 2)}
        )
        self.assertIsInstance(result[EdgeTimeCoordinate("e", 0)], float)


class TestZeroWidthCoordinates(unittest.TestCase):
    """Zero-width coordinates: nominal == upper, so d has no effect."""

    def test_zero_width_materializes_to_nominal(self):
        seq, upper_map = make_one_edge_sequence(nominal=0.5, upper=0.5)
        unc = BudgetedProbabilityUncertaintySet(
            {EdgeTimeCoordinate("e", 0): 0.5},
            upper_map,
            1.0,
        )
        for d in (Fraction(0), Fraction(1, 2), Fraction(1)):
            result = unc.materialize_probabilities(
                {EdgeTimeCoordinate("e", 0): d}
            )
            self.assertEqual(result[EdgeTimeCoordinate("e", 0)], 0.5)

    def test_zero_width_polynomial_is_constant(self):
        seq, upper_map = make_one_edge_sequence(nominal=0.5, upper=0.5)
        unc = BudgetedProbabilityUncertaintySet(
            {EdgeTimeCoordinate("e", 0): 0.5},
            upper_map,
            1.0,
        )
        polynomial = build_robust_risk_polynomial(
            seq,
            CapabilityAllocationSchedule((GRANTED,)),
            {"vault"},
            unc,
            {"source"},
        )
        # For a zero-width coordinate, the deviation coefficient is 0, so
        # R(d) is constant in d. The constant is R(0) = nominal = 0.5.
        # deviation_coefficients = (R(0), 0).
        self.assertEqual(
            polynomial.deviation_coefficients,
            (Fraction.from_float(0.5), Fraction(0, 1)),
        )
        # The risk is 0.5 regardless of d (zero width).
        for d in (Fraction(0), Fraction(1, 2), Fraction(1)):
            self.assertEqual(
                polynomial.evaluate_deviations({EdgeTimeCoordinate("e", 0): d}),
                Fraction.from_float(0.5),
            )

    def test_zero_width_with_budget_exactly_one(self):
        seq, upper_map = make_one_edge_sequence(nominal=0.5, upper=0.5)
        unc = BudgetedProbabilityUncertaintySet(
            {EdgeTimeCoordinate("e", 0): 0.5},
            upper_map,
            1.0,
        )
        # gamma_u = 1, N = 1, so any d in [0, 1] is feasible.
        result = unc.materialize_probabilities(
            {EdgeTimeCoordinate("e", 0): Fraction(1)}
        )
        self.assertEqual(result[EdgeTimeCoordinate("e", 0)], 0.5)


class TestProbabilityBoundaries(unittest.TestCase):
    """Boundary probabilities p = 0 and p = 1 at the materialization level."""

    def test_nominal_zero_materializes_to_zero_at_d_zero(self):
        seq, upper_map = make_one_edge_sequence(nominal=0.0, upper=1.0)
        unc = BudgetedProbabilityUncertaintySet(
            {EdgeTimeCoordinate("e", 0): 0.0},
            upper_map,
            1.0,
        )
        result = unc.materialize_probabilities(
            {EdgeTimeCoordinate("e", 0): Fraction(0)}
        )
        self.assertEqual(result[EdgeTimeCoordinate("e", 0)], 0.0)

    def test_nominal_zero_materializes_to_upper_at_d_one(self):
        seq, upper_map = make_one_edge_sequence(nominal=0.0, upper=1.0)
        unc = BudgetedProbabilityUncertaintySet(
            {EdgeTimeCoordinate("e", 0): 0.0},
            upper_map,
            1.0,
        )
        result = unc.materialize_probabilities(
            {EdgeTimeCoordinate("e", 0): Fraction(1)}
        )
        self.assertEqual(result[EdgeTimeCoordinate("e", 0)], 1.0)

    def test_upper_one_materializes_to_one_at_d_one(self):
        seq, upper_map = make_one_edge_sequence(nominal=0.0, upper=1.0)
        unc = BudgetedProbabilityUncertaintySet(
            {EdgeTimeCoordinate("e", 0): 0.0},
            upper_map,
            1.0,
        )
        result = unc.materialize_probabilities(
            {EdgeTimeCoordinate("e", 0): Fraction(1)}
        )
        self.assertEqual(result[EdgeTimeCoordinate("e", 0)], 1.0)

    def test_upper_one_does_not_exceed_one(self):
        seq, upper_map = make_one_edge_sequence(nominal=0.5, upper=1.0)
        unc = BudgetedProbabilityUncertaintySet(
            {EdgeTimeCoordinate("e", 0): 0.5},
            upper_map,
            1.0,
        )
        for d in (Fraction(0), Fraction(1, 2), Fraction(1)):
            result = unc.materialize_probabilities(
                {EdgeTimeCoordinate("e", 0): d}
            )
            p = result[EdgeTimeCoordinate("e", 0)]
            self.assertLessEqual(p, 1.0)
            self.assertGreaterEqual(p, 0.0)

    def test_all_nominal_zero(self):
        seq, upper_map = make_one_edge_sequence(nominal=0.0, upper=0.5)
        unc = BudgetedProbabilityUncertaintySet(
            {EdgeTimeCoordinate("e", 0): 0.0},
            upper_map,
            0.5,
        )
        result = unc.materialize_probabilities(
            {EdgeTimeCoordinate("e", 0): Fraction(1, 2)}
        )
        self.assertEqual(result[EdgeTimeCoordinate("e", 0)], 0.25)

    def test_scaled_deviation_preserves_endpoint_identity(self):
        seq, upper_map = make_one_edge_sequence(nominal=0.2, upper=0.8)
        unc = BudgetedProbabilityUncertaintySet(
            {EdgeTimeCoordinate("e", 0): 0.2},
            upper_map,
            1.0,
        )
        # d = 3/5 is feasible (gamma_u = 1 >= 3/5).
        # nominal=0.2, upper=0.8, width=0.6; at d=3/5: 0.2 + 0.6*(3/5) = 0.56.
        result = unc.materialize_probabilities(
            {EdgeTimeCoordinate("e", 0): Fraction(3, 5)}
        )
        self.assertEqual(result[EdgeTimeCoordinate("e", 0)], 0.56)

        result_min = unc.materialize_probabilities(
            {EdgeTimeCoordinate("e", 0): Fraction(0)}
        )
        self.assertEqual(result_min[EdgeTimeCoordinate("e", 0)], 0.2)


class TestMaterializationConsistencyWithPolynomial(unittest.TestCase):
    """The materialized probabilities agree with the risk polynomial."""

    def test_materialized_probability_evaluates_consistently(self):
        seq, upper_map = make_one_edge_sequence(nominal=0.25, upper=0.75)
        unc = BudgetedProbabilityUncertaintySet(
            {EdgeTimeCoordinate("e", 0): 0.25},
            upper_map,
            1.0,
        )
        polynomial = build_robust_risk_polynomial(
            seq,
            CapabilityAllocationSchedule((GRANTED,)),
            {"vault"},
            unc,
            {"source"},
        )
        for d in (Fraction(0), Fraction(1, 4), Fraction(1, 2), Fraction(3, 4), Fraction(1)):
            tensor = unc.materialize_probabilities(
                {EdgeTimeCoordinate("e", 0): d}
            )
            materialized = tensor[EdgeTimeCoordinate("e", 0)]
            evaluated = polynomial.evaluate_probabilities(tensor)
            # For one coordinate with nominal 0.25 and upper 0.75:
            # R(p) = p (the event occurs iff the edge succeeds).
            self.assertEqual(evaluated, Fraction.from_float(materialized))
            self.assertEqual(
                polynomial.evaluate_deviations({EdgeTimeCoordinate("e", 0): d}),
                Fraction.from_float(materialized),
            )


class TestDegenerateMultiCoordinateCases(unittest.TestCase):
    """Degenerate cases with multiple coordinates."""

    def test_two_zero_width_coordinates(self):
        seq, upper_map = make_two_edge_sequence(
            nominal_a=0.5, upper_a=0.5,
            nominal_b=0.5, upper_b=0.5,
        )
        unc = BudgetedProbabilityUncertaintySet(
            {
                EdgeTimeCoordinate("a", 0): 0.5,
                EdgeTimeCoordinate("b", 1): 0.5,
            },
            upper_map,
            2.0,
        )
        result = unc.materialize_probabilities({
            EdgeTimeCoordinate("a", 0): Fraction(1, 2),
            EdgeTimeCoordinate("b", 1): Fraction(1, 2),
        })
        self.assertEqual(result[EdgeTimeCoordinate("a", 0)], 0.5)
        self.assertEqual(result[EdgeTimeCoordinate("b", 1)], 0.5)

    def test_one_active_one_zero_width(self):
        seq, upper_map = make_two_edge_sequence(
            nominal_a=0.0, upper_a=1.0,
            nominal_b=0.5, upper_b=0.5,
        )
        unc = BudgetedProbabilityUncertaintySet(
            {
                EdgeTimeCoordinate("a", 0): 0.0,
                EdgeTimeCoordinate("b", 1): 0.5,
            },
            upper_map,
            1.0,
        )
        # d_a = 1, d_b = 0: sum = 1 <= gamma_u = 1. Zero-width coordinate
        # has no effect, so only the active coordinate matters.
        result = unc.materialize_probabilities({
            EdgeTimeCoordinate("a", 0): Fraction(1),
            EdgeTimeCoordinate("b", 1): Fraction(0),
        })
        self.assertEqual(result[EdgeTimeCoordinate("a", 0)], 1.0)
        self.assertEqual(result[EdgeTimeCoordinate("b", 1)], 0.5)


if __name__ == "__main__":
    unittest.main()

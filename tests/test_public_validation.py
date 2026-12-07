"""The public input-validation contract, in one place.

Each test states one rejection rule that every public entry point must
honour. The rules exist to stop a caller from getting a plausible number
out of a model that was never valid.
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
from rbco.risk.estimator import estimate_risk
from rbco.risk.exact import evaluate_fixed_tensor_risk_exact
from rbco.risk.robust_objective import build_robust_risk_polynomial
from rbco.risk.robust_optimizer import maximize_robust_risk
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)

AGENT = NetworkNode("agent", NodeType.AGENT, True, frozenset({"invoke"}))
TOOL = NetworkNode("tool", NodeType.TOOL, True)
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
NODES = (AGENT, TOOL, VAULT)
EDGE = PropagationEdge("edge", "agent", "vault", "invoke", "agent")
COORDINATE = EdgeTimeCoordinate("edge", 0)
SCHEDULE = CapabilityAllocationSchedule(
    (CapabilityAllocation({("agent", "invoke")}),)
)
TENSOR = {COORDINATE: Fraction(1, 2)}


def graph() -> GraphSequence:
    return GraphSequence(
        (
            GraphSnapshot(0, NODES, (EDGE,), {"edge": 0.5}),
            GraphSnapshot(1, NODES, (), None),
        )
    )


def uncertainty() -> BudgetedProbabilityUncertaintySet:
    return BudgetedProbabilityUncertaintySet(
        {COORDINATE: 0.5},
        {COORDINATE: 1.0},
        1.0,
    )


class TestGraphValidation(unittest.TestCase):
    def test_snapshots_must_be_consecutive_and_terminate(self):
        with self.assertRaises(ValueError):
            GraphSequence(())

        with self.assertRaises(ValueError):
            GraphSequence((GraphSnapshot(0, NODES, (EDGE,), {"edge": 0.5}),))

    def test_snapshot_rejects_bad_time_index_and_identifiers(self):
        for index in (-1, True, 1.0):
            with self.subTest(index=index):
                with self.assertRaises((TypeError, ValueError)):
                    GraphSnapshot(index, NODES, (), {})

    def test_snapshot_rejects_duplicate_node_identifiers(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            GraphSnapshot(
                0,
                (AGENT, NetworkNode("agent", NodeType.TOOL, True)),
                (),
                {},
            )

    def test_snapshot_rejects_missing_extra_and_invalid_probabilities(self):
        with self.assertRaisesRegex(ValueError, "Missing"):
            GraphSnapshot(0, NODES, (EDGE,), {})
        with self.assertRaisesRegex(ValueError, "unknown edges"):
            GraphSnapshot(0, NODES, (), {"edge": 0.5})

        for value in (True, "0.5", None):
            with self.subTest(value=value):
                with self.assertRaises((TypeError, ValueError)):
                    GraphSnapshot(0, NODES, (EDGE,), {"edge": value})

        for value in (-0.1, 1.1, float("nan")):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    GraphSnapshot(0, NODES, (EDGE,), {"edge": value})

    def test_terminal_snapshot_has_no_probabilities(self):
        with self.assertRaises(ValueError):
            GraphSequence(
                (
                    GraphSnapshot(0, NODES, (EDGE,), {"edge": 0.5}),
                    GraphSnapshot(1, NODES, (), {"edge": 0.5}),
                )
            )


class TestAllocationValidation(unittest.TestCase):
    def test_schedule_must_match_the_graph(self):
        with self.assertRaises(ValueError):
            SCHEDULE.validate_against(
                GraphSequence(
                    (
                        GraphSnapshot(0, NODES, (EDGE,), {"edge": 0.5}),
                        GraphSnapshot(1, NODES, (EDGE,), {"edge": 0.5}),
                        GraphSnapshot(2, NODES, (), None),
                    )
                )
            )

    def test_grant_rules(self):
        for grants in (
            {("agent", "")},
            {("", "invoke")},
            {("tool", "invoke")},
            [("agent", "invoke"), ("agent", "invoke")],
        ):
            with self.subTest(grants=grants):
                try:
                    allocation = CapabilityAllocation(grants)
                except (TypeError, ValueError):
                    continue

                with self.assertRaises(ValueError):
                    CapabilityAllocationSchedule((allocation,)).validate_against(
                        graph()
                    )


class TestUncertaintyValidation(unittest.TestCase):
    def test_budget_must_be_in_range(self):
        for budget in (-0.5, 2.0, True):
            with self.subTest(budget=budget):
                with self.assertRaises((TypeError, ValueError)):
                    BudgetedProbabilityUncertaintySet(
                        {COORDINATE: 0.0},
                        {COORDINATE: 1.0},
                        budget,
                    )

    def test_upper_must_not_be_below_nominal(self):
        with self.assertRaises(ValueError):
            BudgetedProbabilityUncertaintySet(
                {COORDINATE: 0.8},
                {COORDINATE: 0.2},
                1.0,
            )

    def test_probabilities_outside_the_unit_interval_are_rejected(self):
        for value in (-0.1, 1.1):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    BudgetedProbabilityUncertaintySet(
                        {COORDINATE: value},
                        {COORDINATE: 1.0},
                        1.0,
                    )


class TestEvaluationValidation(unittest.TestCase):
    def test_identifier_iterables_must_not_be_bare_strings(self):
        with self.assertRaises(TypeError):
            evaluate_fixed_tensor_risk_exact(
                graph(), SCHEDULE, "vault", TENSOR
            )
        with self.assertRaises(TypeError):
            simulate_horizon(graph(), SCHEDULE, "agent", seed=0)

    def test_probability_tensor_must_be_exact_and_complete(self):
        with self.assertRaises(TypeError):
            evaluate_fixed_tensor_risk_exact(
                graph(), SCHEDULE, ("vault",), {COORDINATE: "0.5"}
            )
        with self.assertRaises(ValueError):
            evaluate_fixed_tensor_risk_exact(
                graph(), SCHEDULE, ("vault",), {COORDINATE: Fraction(-1, 2)}
            )
        with self.assertRaises(ValueError):
            evaluate_fixed_tensor_risk_exact(graph(), SCHEDULE, ("vault",), {})

    def test_protected_nodes_must_be_protected_resources(self):
        with self.assertRaises(ValueError):
            evaluate_fixed_tensor_risk_exact(
                graph(), SCHEDULE, ("tool",), TENSOR
            )

    def test_seed_must_be_a_non_boolean_integer(self):
        for seed in (True, "0", 1.0):
            with self.subTest(seed=seed):
                with self.assertRaises(TypeError):
                    simulate_horizon(graph(), SCHEDULE, ("agent",), seed=seed)

    def test_sampling_parameters_must_be_meaningful(self):
        for trials in (0, -1, True):
            with self.subTest(trials=trials):
                with self.assertRaises((TypeError, ValueError)):
                    estimate_risk(
                        graph(),
                        SCHEDULE,
                        ("vault",),
                        trials=trials,
                    )

        for confidence in (0.0, 1.0, -0.5, 1.5):
            with self.subTest(confidence=confidence):
                with self.assertRaises(ValueError):
                    estimate_risk(
                        graph(),
                        SCHEDULE,
                        ("vault",),
                        confidence_level=confidence,
                    )

    def test_optimizer_limits_must_be_meaningful(self):
        polynomial = build_robust_risk_polynomial(
            graph(), SCHEDULE, ("vault",), uncertainty(), ("agent",)
        )

        for tolerance in (Fraction(0), Fraction(-1, 10), True):
            with self.subTest(tolerance=tolerance):
                with self.assertRaises((TypeError, ValueError)):
                    maximize_robust_risk(polynomial, tolerance)

        for nodes in (0, -1, True):
            with self.subTest(nodes=nodes):
                with self.assertRaises((TypeError, ValueError)):
                    maximize_robust_risk(
                        polynomial,
                        Fraction(1, 100),
                        max_nodes=nodes,
                    )


if __name__ == "__main__":
    unittest.main()

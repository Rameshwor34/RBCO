"""The deterministic error order of the coded model-domain validator.

``validate_model_domain`` collects every violation in one pass. A caller
that renders the errors, diffs two runs, or compares a run against a stored
report depends on the list being a pure function of the inputs: same
inputs, same order, whatever order the graph declared its edges in or the
caller named the protected identifiers.

The order is: horizon misalignment, coordinate count, missing coordinates
in canonical (transition, edge) order, unexpected coordinates in the same
order, then the protected-resource issues in their own documented order
and finally the coordinate-limit error. Nothing pinned that before.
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
from rbco.model_validation import validate_model_domain
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)

OWNER = NetworkNode("owner", NodeType.AGENT, True, frozenset({"invoke"}))
AGENT = NetworkNode("agent", NodeType.AGENT, True)
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
NODES = (OWNER, AGENT, VAULT)

EDGE_A = PropagationEdge("a", "agent", "vault", "invoke", "owner")
EDGE_B = PropagationEdge("b", "agent", "vault", "invoke", "owner")
EDGE_C = PropagationEdge("c", "agent", "vault", "invoke", "owner")

GRANTED = CapabilityAllocation({("owner", "invoke")})
A0 = EdgeTimeCoordinate("a", 0)
B0 = EdgeTimeCoordinate("b", 0)
C1 = EdgeTimeCoordinate("c", 1)
Z0 = EdgeTimeCoordinate("z", 0)


def graph(declaration: str = "ab") -> GraphSequence:
    """Return a two-transition graph with edges declared in ``declaration``."""

    first = tuple(EDGE_A if name == "a" else EDGE_B for name in declaration)

    return GraphSequence(
        (
            GraphSnapshot(0, NODES, first, {edge.edge_id: 0.5 for edge in first}),
            GraphSnapshot(1, NODES, (EDGE_C,), {"c": 0.5}),
            GraphSnapshot(2, NODES, (), None),
        )
    )


def schedule(horizon: int = 2) -> CapabilityAllocationSchedule:
    return CapabilityAllocationSchedule(
        tuple(GRANTED for _ in range(horizon))
    )


def uncertainty() -> BudgetedProbabilityUncertaintySet:
    # The domain is missing "a" and "c" and adds an unknown "z".
    return BudgetedProbabilityUncertaintySet(
        {B0: 0.5, Z0: 0.5},
        {B0: 1.0, Z0: 1.0},
        1.0,
    )


def codes(graph_sequence: GraphSequence, protected) -> list[str]:
    result = validate_model_domain(
        graph_sequence,
        schedule(),
        uncertainty(),
        protected,
    )
    return [error.code for error in result.errors]


class TestErrorOrder(unittest.TestCase):

    def test_missing_coordinates_are_reported_in_canonical_order(self):
        result = validate_model_domain(
            graph(),
            schedule(),
            uncertainty(),
            {"vault"},
        )

        self.assertEqual(
            [error.location for error in result.errors],
            [
                "uncertainty_set.coordinates",
                "uncertainty_set.coordinates (a, 0)",
                "uncertainty_set.coordinates (c, 1)",
                "uncertainty_set.coordinates (z, 0)",
            ],
        )

        self.assertEqual(
            [error.code for error in result.errors],
            [
                "coordinate_count_mismatch",
                "coordinate_missing",
                "coordinate_missing",
                "coordinate_unexpected",
            ],
        )

    def test_horizon_misalignment_precedes_coordinate_errors(self):
        result = validate_model_domain(
            graph(),
            schedule(horizon=3),
            uncertainty(),
            {"vault"},
        )

        self.assertEqual(result.errors[0].code, "horizon_misalignment")
        self.assertEqual(result.errors[0].location, "allocation_schedule.horizon")
        self.assertEqual(result.errors[1].code, "coordinate_count_mismatch")
        self.assertEqual(
            [error.code for error in result.errors[2:]],
            [
                "coordinate_missing",
                "coordinate_missing",
                "coordinate_unexpected",
            ],
        )

    def test_edge_declaration_order_does_not_change_the_report(self):
        self.assertEqual(
            validate_model_domain(
                graph("ab"), schedule(), uncertainty(), {"vault"}
            ),
            validate_model_domain(
                graph("ba"), schedule(), uncertainty(), {"vault"}
            ),
        )

    def test_repeated_calls_produce_the_same_report(self):
        first = validate_model_domain(
            graph(), schedule(), uncertainty(), {"vault"}
        )
        second = validate_model_domain(
            graph(), schedule(), uncertainty(), {"vault"}
        )

        self.assertEqual(first, second)
        self.assertEqual(
            [error.location for error in first.errors],
            [error.location for error in second.errors],
        )

    def test_callers_protected_order_does_not_change_the_report(self):
        self.assertEqual(
            validate_model_domain(
                graph(), schedule(), uncertainty(), {"zeta", "alpha"}
            ),
            validate_model_domain(
                graph(), schedule(), uncertainty(), {"alpha", "zeta"}
            ),
        )

    def test_protected_issues_follow_the_coordinate_errors_in_sorted_order(self):
        report = codes(graph(), {"zeta", "alpha"})

        self.assertEqual(
            report,
            [
                "coordinate_count_mismatch",
                "coordinate_missing",
                "coordinate_missing",
                "coordinate_unexpected",
                "protected_missing",
                "protected_missing",
            ],
        )

        result = validate_model_domain(
            graph(), schedule(), uncertainty(), {"zeta", "alpha"}
        )
        protected_locations = [
            error.location
            for error in result.errors
            if error.code.startswith("protected_")
        ]

        self.assertEqual(
            protected_locations,
            [
                "protected_node_ids ('alpha')",
                "protected_node_ids ('zeta')",
            ],
        )

    def test_coordinate_limit_is_reported_last(self):
        result = validate_model_domain(
            graph(),
            schedule(),
            uncertainty(),
            {"vault"},
            max_coordinates=1,
        )

        self.assertEqual(
            result.errors[-1].code,
            "coordinate_limit_exceeded",
        )

    def test_a_valid_domain_reports_nothing_in_any_declaration_order(self):
        valid = BudgetedProbabilityUncertaintySet(
            {A0: 0.5, B0: 0.5, C1: 0.5},
            {A0: 1.0, B0: 1.0, C1: 1.0},
            Fraction(3, 2),
        )

        for declaration in ("ab", "ba"):
            with self.subTest(declaration=declaration):
                result = validate_model_domain(
                    graph(declaration),
                    schedule(),
                    valid,
                    {"vault"},
                )
                self.assertTrue(result.is_valid)
                self.assertEqual(result.errors, ())


if __name__ == "__main__":
    unittest.main()

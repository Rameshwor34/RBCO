"""Compatibility checks between the graph, allocation, and risk interfaces."""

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
from rbco.risk._validation import validate_operational_inputs
from rbco.risk.exact import evaluate_fixed_tensor_risk_exact
from rbco.risk.robust_objective import build_robust_risk_polynomial
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)

OWNER = NetworkNode("owner", NodeType.AGENT, True, frozenset({"invoke"}))
SOURCE = NetworkNode("source", NodeType.AGENT, True)
TOOL = NetworkNode("tool", NodeType.TOOL, True)
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
NODES = (OWNER, SOURCE, TOOL, VAULT)
GRANTED = CapabilityAllocation({("owner", "invoke")})


def edge(edge_id: str, source_id: str, target_id: str) -> PropagationEdge:
    return PropagationEdge(
        edge_id, source_id, target_id, "invoke", "owner"
    )


def graph() -> GraphSequence:
    transitions = (
        (edge("first", "source", "tool"),),
        (edge("second", "tool", "vault"),),
    )
    snapshots = [
        GraphSnapshot(
            index,
            NODES,
            edges,
            {item.edge_id: 0.0 for item in edges},
        )
        for index, edges in enumerate(transitions)
    ]
    snapshots.append(GraphSnapshot(len(transitions), NODES, (), None))
    return GraphSequence(tuple(snapshots))


def schedule(horizon: int = 2) -> CapabilityAllocationSchedule:
    return CapabilityAllocationSchedule(
        tuple(GRANTED for _ in range(horizon))
    )


def uncertainty(
    coordinates=(EdgeTimeCoordinate("first", 0), EdgeTimeCoordinate("second", 1)),
    gamma_u=2.0,
) -> BudgetedProbabilityUncertaintySet:
    return BudgetedProbabilityUncertaintySet(
        {coordinate: 0.0 for coordinate in coordinates},
        {coordinate: 1.0 for coordinate in coordinates},
        gamma_u,
    )


class TestSharedCompatibilityValidation(unittest.TestCase):
    def test_shared_helper_returns_canonical_coordinates(self):
        coordinates, protected = validate_operational_inputs(
            graph(),
            schedule(),
            ("vault",),
            max_coordinates=2,
            limit_label="test",
        )

        self.assertEqual(
            [(item.time_index, item.edge_id) for item in coordinates],
            [(0, "first"), (1, "second")],
        )
        self.assertEqual(protected, frozenset({"vault"}))

    def test_both_entry_points_agree_on_coordinate_order(self):
        model = graph()
        polynomial = build_robust_risk_polynomial(
            model,
            schedule(),
            ("vault",),
            uncertainty(),
            ("source",),
        )
        tensor = {
            coordinate: Fraction(1, 2)
            for coordinate in polynomial.coordinates
        }
        # The exact evaluator accepts the polynomial's coordinate order.
        evaluate_fixed_tensor_risk_exact(
            model,
            schedule(),
            ("vault",),
            tensor,
            ("source",),
        )

        self.assertEqual(
            polynomial.coordinates,
            tuple(tensor),
        )

    def test_non_protected_resource_is_rejected(self):
        with self.assertRaisesRegex(
            ValueError,
            "must have type PROTECTED_RESOURCE",
        ):
            build_robust_risk_polynomial(
                graph(),
                schedule(),
                ("tool",),
                uncertainty(),
                ("source",),
            )

    def test_unknown_protected_identifier_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "do not occur"):
            build_robust_risk_polynomial(
                graph(),
                schedule(),
                ("missing",),
                uncertainty(),
                ("source",),
            )

    def test_uncertainty_size_must_match_the_coordinate_count(self):
        with self.assertRaisesRegex(ValueError, "Missing coordinates"):
            build_robust_risk_polynomial(
                graph(),
                schedule(),
                ("vault",),
                uncertainty(
                    coordinates=(EdgeTimeCoordinate("first", 0),),
                    gamma_u=1.0,
                ),
                ("source",),
            )

    def test_horizon_mismatch_is_rejected_by_both_paths(self):
        with self.assertRaisesRegex(ValueError, "horizon"):
            evaluate_fixed_tensor_risk_exact(
                graph(),
                schedule(1),
                ("vault",),
                {
                    EdgeTimeCoordinate("first", 0): Fraction(1, 2),
                    EdgeTimeCoordinate("second", 1): Fraction(1, 2),
                },
                ("source",),
            )

        with self.assertRaisesRegex(ValueError, "horizon"):
            build_robust_risk_polynomial(
                graph(),
                schedule(1),
                ("vault",),
                uncertainty(),
                ("source",),
            )

    def test_coordinate_limit_errors_are_labelled(self):
        with self.assertRaisesRegex(
            ValueError,
            "Exact fixed-tensor evaluation supports at most",
        ):
            evaluate_fixed_tensor_risk_exact(
                graph(),
                schedule(),
                ("vault",),
                {
                    EdgeTimeCoordinate("first", 0): Fraction(1, 2),
                    EdgeTimeCoordinate("second", 1): Fraction(1, 2),
                },
                ("source",),
                max_coordinates=1,
            )

        with self.assertRaisesRegex(
            ValueError,
            "Exact robust-risk polynomial construction supports at most",
        ):
            build_robust_risk_polynomial(
                graph(),
                schedule(),
                ("vault",),
                uncertainty(),
                ("source",),
                max_coordinates=1,
            )

    def test_invalid_max_coordinates_is_rejected(self):
        for value in (-1, True, 1.5):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    validate_operational_inputs(
                        graph(),
                        schedule(),
                        ("vault",),
                        max_coordinates=value,
                        limit_label="test",
                    )


if __name__ == "__main__":
    unittest.main()

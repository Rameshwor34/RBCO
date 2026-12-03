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
from rbco.risk import (
    build_robust_risk_polynomial,
    evaluate_fixed_tensor_risk_exact,
    maximize_robust_risk,
    verify_robust_risk_certificate,
)
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)


class TestRobustRiskIntegration(unittest.TestCase):
    def test_chain_builder_optimizer_and_fixed_tensor_agree(self):
        owner = NetworkNode(
            "owner",
            NodeType.AGENT,
            True,
            frozenset({"invoke"}),
        )
        source = NetworkNode("source", NodeType.AGENT, True)
        tool = NetworkNode("tool", NodeType.TOOL, True)
        vault = NetworkNode(
            "vault",
            NodeType.PROTECTED_RESOURCE,
            True,
        )
        nodes = (owner, source, tool, vault)
        first = PropagationEdge(
            "first",
            "source",
            "tool",
            "invoke",
            "owner",
        )
        second = PropagationEdge(
            "second",
            "tool",
            "vault",
            "invoke",
            "owner",
        )
        graph_sequence = GraphSequence(
            (
                GraphSnapshot(0, nodes, (first,), {"first": 0.0}),
                GraphSnapshot(1, nodes, (second,), {"second": 0.0}),
                GraphSnapshot(2, nodes, (), None),
            )
        )
        allocation = CapabilityAllocation({("owner", "invoke")})
        allocation_schedule = CapabilityAllocationSchedule(
            (allocation, allocation)
        )
        first_coordinate = EdgeTimeCoordinate("first", 0)
        second_coordinate = EdgeTimeCoordinate("second", 1)
        uncertainty_set = BudgetedProbabilityUncertaintySet(
            {
                first_coordinate: 0.0,
                second_coordinate: 0.0,
            },
            {
                first_coordinate: 1.0,
                second_coordinate: 1.0,
            },
            1.0,
        )

        polynomial = build_robust_risk_polynomial(
            graph_sequence,
            allocation_schedule,
            {"vault"},
            uncertainty_set,
            {"source"},
        )
        certificate = maximize_robust_risk(
            polynomial,
            Fraction(1, 1000),
        )

        self.assertEqual(certificate.lower_bound, Fraction(1, 4))
        self.assertGreaterEqual(
            certificate.upper_bound,
            Fraction(1, 4),
        )
        self.assertLessEqual(
            certificate.optimality_gap,
            Fraction(1, 1000),
        )
        self.assertEqual(
            certificate.witness_deviations,
            (Fraction(1, 2), Fraction(1, 2)),
        )
        verify_robust_risk_certificate(polynomial, certificate)

        witness_tensor = {
            first_coordinate: Fraction(1, 2),
            second_coordinate: Fraction(1, 2),
        }
        self.assertEqual(
            evaluate_fixed_tensor_risk_exact(
                graph_sequence,
                allocation_schedule,
                {"vault"},
                witness_tensor,
                {"source"},
            ),
            certificate.lower_bound,
        )


if __name__ == "__main__":
    unittest.main()

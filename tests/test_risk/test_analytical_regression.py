"""Analytical regression and boundary-condition suite for robust optimization."""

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
from rbco.risk import (
    build_robust_risk_polynomial,
    maximize_robust_risk,
    verify_robust_risk_certificate,
)
from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)


def _nodes_and_owner():
    owner = NetworkNode("owner", NodeType.AGENT, True, frozenset({"invoke"}))
    source = NetworkNode("source", NodeType.AGENT, True)
    mid = NetworkNode("mid", NodeType.TOOL, True)
    vault = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
    return owner, source, mid, vault


class TestAnalyticalRegression(unittest.TestCase):
    def test_one_coordinate_nominal_quarter_upper_three_quarters_budget_half(self):
        owner, source, _, vault = _nodes_and_owner()
        edge = PropagationEdge("e0", "source", "vault", "invoke", "owner")
        seq = GraphSequence(
            (
                GraphSnapshot(0, (owner, source, vault), (edge,), {"e0": 0.25}),
                GraphSnapshot(1, (owner, source, vault), (), None),
            )
        )
        sched = CapabilityAllocationSchedule(
            (CapabilityAllocation({("owner", "invoke")}),)
        )
        c0 = EdgeTimeCoordinate("e0", 0)
        uset = BudgetedProbabilityUncertaintySet({c0: 0.25}, {c0: 0.75}, 0.5)
        poly = build_robust_risk_polynomial(seq, sched, {"vault"}, uset, {"source"})
        cert = maximize_robust_risk(poly, Fraction(1, 1000))
        verify_robust_risk_certificate(poly, cert)
        self.assertEqual(cert.lower_bound, Fraction(1, 2))
        self.assertLessEqual(cert.upper_bound, Fraction(1, 2) + Fraction(1, 1000))

    def test_two_parallel_or_edges_nominal_zero_budget_half(self):
        owner, source, _, vault = _nodes_and_owner()
        e0 = PropagationEdge("e0", "source", "vault", "invoke", "owner")
        e1 = PropagationEdge("e1", "source", "vault", "invoke", "owner")
        seq = GraphSequence(
            (
                GraphSnapshot(0, (owner, source, vault), (e0, e1), {"e0": 0.0, "e1": 0.0}),
                GraphSnapshot(1, (owner, source, vault), (), None),
            )
        )
        sched = CapabilityAllocationSchedule(
            (CapabilityAllocation({("owner", "invoke")}),)
        )
        c0 = EdgeTimeCoordinate("e0", 0)
        c1 = EdgeTimeCoordinate("e1", 0)
        uset = BudgetedProbabilityUncertaintySet(
            {c0: 0.0, c1: 0.0}, {c0: 1.0, c1: 1.0}, 0.5
        )
        poly = build_robust_risk_polynomial(seq, sched, {"vault"}, uset, {"source"})
        cert = maximize_robust_risk(poly, Fraction(1, 1000))
        verify_robust_risk_certificate(poly, cert)
        self.assertEqual(cert.lower_bound, Fraction(1, 2))
        self.assertLessEqual(cert.upper_bound, Fraction(1, 2) + Fraction(1, 1000))

    def test_allocation_blocked_edge_has_zero_risk(self):
        owner, source, _, vault = _nodes_and_owner()
        edge = PropagationEdge("e0", "source", "vault", "invoke", "owner")
        seq = GraphSequence(
            (
                GraphSnapshot(0, (owner, source, vault), (edge,), {"e0": 0.0}),
                GraphSnapshot(1, (owner, source, vault), (), None),
            )
        )
        sched = CapabilityAllocationSchedule((CapabilityAllocation(set()),))
        c0 = EdgeTimeCoordinate("e0", 0)
        uset = BudgetedProbabilityUncertaintySet({c0: 0.0}, {c0: 1.0}, 1.0)
        poly = build_robust_risk_polynomial(seq, sched, {"vault"}, uset, {"source"})
        cert = maximize_robust_risk(poly, Fraction(1, 1000))
        verify_robust_risk_certificate(poly, cert)
        self.assertEqual(cert.status, "exact_optimum")
        self.assertEqual(cert.lower_bound, Fraction(0))
        self.assertEqual(cert.upper_bound, Fraction(0))

    def test_repeated_edge_id_at_different_times_is_distinct_coordinates(self):
        owner, source, mid, vault = _nodes_and_owner()
        e_t0 = PropagationEdge("shared", "source", "mid", "invoke", "owner")
        e_t1 = PropagationEdge("shared", "mid", "vault", "invoke", "owner")
        seq = GraphSequence(
            (
                GraphSnapshot(0, (owner, source, mid, vault), (e_t0,), {"shared": 0.0}),
                GraphSnapshot(1, (owner, source, mid, vault), (e_t1,), {"shared": 0.0}),
                GraphSnapshot(2, (owner, source, mid, vault), (), None),
            )
        )
        alloc = CapabilityAllocation({("owner", "invoke")})
        sched = CapabilityAllocationSchedule((alloc, alloc))
        c0 = EdgeTimeCoordinate("shared", 0)
        c1 = EdgeTimeCoordinate("shared", 1)
        uset = BudgetedProbabilityUncertaintySet(
            {c0: 0.0, c1: 0.0}, {c0: 1.0, c1: 1.0}, 1.0
        )
        poly = build_robust_risk_polynomial(seq, sched, {"vault"}, uset, {"source"})
        self.assertEqual(poly.coordinates, (c0, c1))
        cert = maximize_robust_risk(poly, Fraction(1, 1000), max_nodes=20_000)
        verify_robust_risk_certificate(poly, cert)
        self.assertEqual(cert.lower_bound, Fraction(1, 4))
        self.assertEqual(cert.witness_deviations, (Fraction(1, 2), Fraction(1, 2)))

    def test_initially_compromised_protected_resource_has_exact_risk_one(self):
        owner, source, _, vault = _nodes_and_owner()
        edge = PropagationEdge("e0", "source", "vault", "invoke", "owner")
        seq = GraphSequence(
            (
                GraphSnapshot(0, (owner, source, vault), (edge,), {"e0": 0.0}),
                GraphSnapshot(1, (owner, source, vault), (), None),
            )
        )
        sched = CapabilityAllocationSchedule(
            (CapabilityAllocation({("owner", "invoke")}),)
        )
        c0 = EdgeTimeCoordinate("e0", 0)
        uset = BudgetedProbabilityUncertaintySet({c0: 0.0}, {c0: 1.0}, 1.0)
        poly = build_robust_risk_polynomial(seq, sched, {"vault"}, uset, {"vault"})
        cert = maximize_robust_risk(poly, Fraction(1, 1000))
        verify_robust_risk_certificate(poly, cert)
        self.assertEqual(cert.status, "exact_optimum")
        self.assertEqual(cert.lower_bound, Fraction(1))
        self.assertEqual(cert.upper_bound, Fraction(1))

    def test_terminal_graph_edges_are_excluded_from_coordinates(self):
        owner, source, _, vault = _nodes_and_owner()
        e0 = PropagationEdge("e0", "source", "vault", "invoke", "owner")
        e_term = PropagationEdge("e_term", "source", "vault", "invoke", "owner")
        seq = GraphSequence(
            (
                GraphSnapshot(0, (owner, source, vault), (e0,), {"e0": 0.0}),
                GraphSnapshot(1, (owner, source, vault), (e_term,), None),
            )
        )
        sched = CapabilityAllocationSchedule(
            (CapabilityAllocation({("owner", "invoke")}),)
        )
        c0 = EdgeTimeCoordinate("e0", 0)
        uset = BudgetedProbabilityUncertaintySet({c0: 0.0}, {c0: 1.0}, 1.0)
        poly = build_robust_risk_polynomial(seq, sched, {"vault"}, uset, {"source"})
        self.assertEqual(poly.coordinates, (c0,))

    def test_adversarial_polynomial_families_and_boundary_conditions(self):
        c0 = EdgeTimeCoordinate("e0", 0)
        c1 = EdgeTimeCoordinate("e1", 0)

        # Mixed-sign polynomial: R(d0, d1) = d0 - d1 + 1 on d0 + d1 <= 1 -> max 2 at (1, 0)
        mixed_coeffs = (Fraction(1), Fraction(1), Fraction(-1), Fraction(0))
        mixed_poly = RobustRiskPolynomial((c0, c1), mixed_coeffs, mixed_coeffs, Fraction(1))
        mixed_cert = maximize_robust_risk(mixed_poly, Fraction(1, 1000))
        verify_robust_risk_certificate(mixed_poly, mixed_cert)
        self.assertEqual(mixed_cert.lower_bound, Fraction(2))
        self.assertLessEqual(mixed_cert.optimality_gap, Fraction(1, 1000))

        # Monotone decreasing: R(d0, d1) = 1 - (1/2)d0 - (1/2)d1 -> exact optimum 1 at (0, 0)
        dec_coeffs = (Fraction(1), Fraction(-1, 2), Fraction(-1, 2), Fraction(0))
        dec_poly = RobustRiskPolynomial((c0, c1), dec_coeffs, dec_coeffs, Fraction(1))
        dec_cert = maximize_robust_risk(dec_poly, Fraction(1, 1000))
        verify_robust_risk_certificate(dec_poly, dec_cert)
        self.assertEqual(dec_cert.status, "exact_optimum")
        self.assertEqual(dec_cert.lower_bound, Fraction(1))

        # Large rational tolerance (root-only certification)
        chain_coeffs = (Fraction(0), Fraction(0), Fraction(0), Fraction(1))
        chain_poly = RobustRiskPolynomial((c0, c1), chain_coeffs, chain_coeffs, Fraction(1))
        root_cert = maximize_robust_risk(chain_poly, Fraction(10))
        verify_robust_risk_certificate(chain_poly, root_cert)
        self.assertEqual(root_cert.explored_boxes, 1)
        self.assertEqual(root_cert.status, "epsilon_optimal")

        # Very small tolerance with node limit 1
        tiny_tol_cert = maximize_robust_risk(
            chain_poly, Fraction(1, 10**12), max_nodes=1
        )
        verify_robust_risk_certificate(chain_poly, tiny_tol_cert)
        self.assertEqual(tiny_tol_cert.status, "resource_limit")
        self.assertEqual(tiny_tol_cert.explored_boxes, 1)


if __name__ == "__main__":
    unittest.main()

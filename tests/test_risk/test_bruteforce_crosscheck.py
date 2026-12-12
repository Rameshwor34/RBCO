"""Exhaustive brute-force cross-checks for Bernstein bounds and enclosures."""

from __future__ import annotations

from fractions import Fraction
from itertools import product
import unittest

from rbco.risk.bernstein import bernstein_box_bounds
from rbco.risk.exact import evaluate_fixed_tensor_risk_exact
from rbco.risk.interval_bounds import check_leaf_bounds, interval_enclosure
from rbco.risk.partition_audit import audit_partition_coverage
from rbco.risk.result_validation import validate_optimizer_result
from rbco.risk.robust_certificate import verify_robust_risk_certificate
from rbco.risk.robust_objective import (
    RobustRiskPolynomial,
    build_robust_risk_polynomial,
)
from rbco.risk.robust_optimizer import maximize_robust_risk
from rbco.scenarios.generators import build_scenario
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)


def _grid_points(n: int, steps: int, gamma_u: Fraction) -> list[tuple[Fraction, ...]]:
    axis = tuple(Fraction(k, steps) for k in range(steps + 1))
    points: list[tuple[Fraction, ...]] = []
    for combo in product(axis, repeat=n):
        if sum(combo, Fraction(0)) <= gamma_u:
            points.append(combo)
    return points


def _polytope_extreme_points(n: int, gamma_u: Fraction) -> list[tuple[Fraction, ...]]:
    """Enumerate all vertices of {d in [0, 1]^n : sum(d) <= gamma_u}."""
    vertices: set[tuple[Fraction, ...]] = set()
    # Vertices where d in {0, 1}^n and sum <= gamma_u
    for bits in range(1 << n):
        pt = tuple(Fraction(1) if (bits >> i) & 1 else Fraction(0) for i in range(n))
        if sum(pt, Fraction(0)) <= gamma_u:
            vertices.add(pt)
    # Vertices on hyperplane sum(d) == gamma_u with n-1 coordinates in {0, 1}
    for free in range(n):
        for bits in range(1 << (n - 1)):
            pt_list = [Fraction(0)] * n
            bit_pos = 0
            fixed_sum = Fraction(0)
            for idx in range(n):
                if idx == free:
                    continue
                val = Fraction(1) if (bits >> bit_pos) & 1 else Fraction(0)
                pt_list[idx] = val
                fixed_sum += val
                bit_pos += 1
            rem = gamma_u - fixed_sum
            if Fraction(0) <= rem <= Fraction(1):
                pt_list[free] = rem
                vertices.add(tuple(pt_list))
    return sorted(vertices)


class TestBruteForceCrossCheck(unittest.TestCase):
    def test_scenario_polynomials_match_bruteforce_grid_and_vertices(self):
        cases = [
            ("chain", {"length": 2}, 0, 8),
            ("chain", {"length": 3}, 1, 6),
            ("chain", {"length": 4}, 2, 4),
            ("fanout", {"width": 1}, 0, 8),
            ("fanout", {"width": 2}, 1, 4),
            ("erdos-renyi", {"nodes": 2, "probability_percent": 100}, 0, 4),
        ]
        tolerance = Fraction(1, 32)
        for family, params, seed, grid_steps in cases:
            with self.subTest(family=family, params=params, seed=seed):
                scenario = build_scenario(family, seed=seed, **params)
                poly = build_robust_risk_polynomial(
                    scenario.graph,
                    scenario.schedule,
                    scenario.protected_node_ids,
                    scenario.uncertainty,
                    scenario.initial_compromised_node_ids,
                )
                n = len(poly.coordinates)
                cert = maximize_robust_risk(poly, tolerance)

                verify_robust_risk_certificate(poly, cert)
                audit = audit_partition_coverage(cert)
                self.assertTrue(audit.is_complete_partition)
                leaf_check = check_leaf_bounds(poly, cert)
                self.assertTrue(leaf_check.is_sound)
                validation = validate_optimizer_result(poly, cert)
                self.assertTrue(validation.is_valid, validation.problems)

                candidates = set(_grid_points(n, grid_steps, poly.gamma_u))
                candidates.update(_polytope_extreme_points(n, poly.gamma_u))
                bf_max = Fraction(0)
                for pt in candidates:
                    val = poly.evaluate_deviations(dict(zip(poly.coordinates, pt)))
                    self.assertLessEqual(val, cert.upper_bound)
                    if val > bf_max:
                        bf_max = val

                if cert.is_epsilon_optimal:
                    self.assertGreaterEqual(cert.lower_bound + tolerance, bf_max)

    def test_resource_limited_and_9_coord_certificates_enclose_feasible_samples(self):
        # 1) max_nodes resource_limit on chain length=4 (4 coordinates)
        chain4 = build_scenario("chain", seed=3, length=4)
        poly4 = build_robust_risk_polynomial(
            chain4.graph,
            chain4.schedule,
            chain4.protected_node_ids,
            chain4.uncertainty,
            chain4.initial_compromised_node_ids,
        )
        limited = maximize_robust_risk(poly4, Fraction(1, 1024), max_nodes=7)
        self.assertEqual(limited.status, "resource_limit")
        self.assertEqual(limited.termination_reason, "max_nodes")
        verify_robust_risk_certificate(poly4, limited)
        self.assertTrue(audit_partition_coverage(limited).is_complete_partition)
        self.assertTrue(check_leaf_bounds(poly4, limited).is_sound)
        for pt in _polytope_extreme_points(len(poly4.coordinates), poly4.gamma_u):
            val = poly4.evaluate_deviations(dict(zip(poly4.coordinates, pt)))
            self.assertLessEqual(val, limited.upper_bound)

        # 2) 9-coordinate root-only resource_limit certificate (max_coordinates=8)
        coords = tuple(EdgeTimeCoordinate(f"e{i}", 0) for i in range(9))
        coeffs = [Fraction(0)] * (1 << 9)
        coeffs[0] = Fraction(1, 10)
        coeffs[1] = Fraction(1, 5)
        coeffs[2] = Fraction(1, 4)
        coeffs[1 | 2] = Fraction(-1, 20)
        coeffs[-1] = Fraction(3, 10)
        poly9 = RobustRiskPolynomial(
            coordinates=coords,
            probability_coefficients=tuple(coeffs),
            deviation_coefficients=tuple(coeffs),
            gamma_u=Fraction(5, 2),
        )
        cert9 = maximize_robust_risk(poly9, Fraction(1, 100), max_coordinates=8)
        self.assertEqual(cert9.status, "resource_limit")
        self.assertEqual(cert9.termination_reason, "max_coordinates")
        verify_robust_risk_certificate(poly9, cert9)
        self.assertTrue(audit_partition_coverage(cert9).is_complete_partition)
        self.assertTrue(check_leaf_bounds(poly9, cert9).is_sound)
        for pt in _polytope_extreme_points(9, poly9.gamma_u):
            val = poly9.evaluate_deviations(dict(zip(coords, pt)))
            self.assertLessEqual(val, cert9.upper_bound)
            self.assertGreaterEqual(val, Fraction(0))

    def test_exact_kkt_interior_optimum_matches_bnb_for_coupled_3d_chain(self):
        # 3-edge chain: R(d) = d0 * d1 * d2 on sum(d) <= gamma_u = 3/2
        # By AM-GM, unique global maximum on [0,1]^3 n {sum <= 3/2} is (1/2, 1/2, 1/2) -> 1/8.
        coords = tuple(EdgeTimeCoordinate(f"e{i}", i) for i in range(3))
        coeffs = [Fraction(0)] * 8
        coeffs[7] = Fraction(1)
        poly = RobustRiskPolynomial(
            coordinates=coords,
            probability_coefficients=tuple(coeffs),
            deviation_coefficients=tuple(coeffs),
            gamma_u=Fraction(3, 2),
        )
        tol = Fraction(1, 256)
        cert = maximize_robust_risk(poly, tol, max_nodes=20_000)
        self.assertTrue(cert.is_epsilon_optimal)
        self.assertEqual(cert.lower_bound, Fraction(1, 8))
        self.assertEqual(cert.witness_deviations, (Fraction(1, 2),) * 3)
        self.assertLessEqual(cert.upper_bound - Fraction(1, 8), tol)

        # Also check sub-box Bernstein vs interval_enclosure vs brute force
        lo = (Fraction(1, 4), Fraction(1, 4), Fraction(1, 4))
        hi = (Fraction(3, 4), Fraction(3, 4), Fraction(3, 4))
        bern = bernstein_box_bounds(
            poly,
            dict(zip(coords, lo)),
            dict(zip(coords, hi)),
        )
        enc_lo, enc_hi = interval_enclosure(poly, lo, hi)
        self.assertLessEqual(enc_lo, bern.lower_bound)
        self.assertGreaterEqual(enc_hi, bern.upper_bound)
        for g0, g1, g2 in product((Fraction(1, 4), Fraction(1, 2), Fraction(3, 4)), repeat=3):
            val = poly.evaluate_probabilities(dict(zip(coords, (g0, g1, g2))))
            self.assertLessEqual(bern.lower_bound, val)
            self.assertLessEqual(val, bern.upper_bound)

    def test_float64_to_fraction_boundary_is_explicit_and_consistent(self):
        from dataclasses import replace
        from rbco.graphs.types import GraphSequence

        scenario = build_scenario("chain", seed=0, length=2)
        c0 = EdgeTimeCoordinate("e0", 0)
        c1 = EdgeTimeCoordinate("e1", 1)
        s0 = replace(scenario.graph.snapshots[0], propagation_probabilities={"e0": 0.1})
        s1 = replace(scenario.graph.snapshots[1], propagation_probabilities={"e1": 0.2})
        s2 = scenario.graph.snapshots[2]
        graph = GraphSequence((s0, s1, s2))
        uset = BudgetedProbabilityUncertaintySet(
            {c0: 0.1, c1: 0.2},
            {c0: 0.3, c1: 0.4},
            Fraction(1, 3),
        )
        # Uncertainty set stores nominal/upper as IEEE-754 float64, while gamma_u stays exact 1/3
        self.assertEqual(uset.exact_gamma_u, Fraction(1, 3))
        self.assertNotEqual(Fraction(uset.nominal_probabilities[c0]), Fraction(1, 10))
        poly = build_robust_risk_polynomial(
            graph,
            scenario.schedule,
            scenario.protected_node_ids,
            uset,
            scenario.initial_compromised_node_ids,
        )
        nominal_eval = poly.evaluate_deviations({c0: Fraction(0), c1: Fraction(0)})
        exact_eval = evaluate_fixed_tensor_risk_exact(
            graph,
            scenario.schedule,
            scenario.protected_node_ids,
            uset.nominal_probabilities,
            scenario.initial_compromised_node_ids,
        )
        self.assertEqual(nominal_eval, exact_eval)


if __name__ == "__main__":
    unittest.main()

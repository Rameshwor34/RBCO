"""B5 holds one allocation fixed over the full horizon."""

from __future__ import annotations

from fractions import Fraction
import unittest

from rbco.baselines import (
    static_robust_candidates,
    static_robust_result,
    static_robust_schedule,
    static_schedule,
)
from rbco.graphs.types import GraphSequence, GraphSnapshot
from rbco.reallocation import ReallocationProblem
from rbco.risk.robust_certificate import verify_robust_risk_certificate
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)
from tests.test_baselines.test_comparison import (
    EDGE_A,
    EDGE_B,
    GRANT_A,
    GRANT_B,
    NODES,
    problem,
)


class TestStaticRobustBaseline(unittest.TestCase):
    def test_selects_one_certified_allocation_instead_of_static_first_choice(self):
        source = problem()
        result = static_robust_result(source)

        self.assertEqual(result.name, "static-robust")
        self.assertEqual(result.schedule, static_robust_schedule(source))
        self.assertEqual(result.schedule.allocations, (GRANT_B,))
        self.assertNotEqual(result.schedule, static_schedule(source))
        self.assertEqual(result.nominal_risk, Fraction(0.4))
        self.assertEqual(
            result.selection_objective,
            "worst-case-risk-upper-bound",
        )
        self.assertEqual(result.selection_score, result.upper_bound)
        self.assertTrue(result.selection_proven)
        verify_robust_risk_certificate(result.polynomial, result.certificate)

    def test_candidates_are_common_to_each_transition_and_deterministic(self):
        candidates = static_robust_candidates(problem())
        self.assertEqual(candidates, (GRANT_A, GRANT_B))
        self.assertEqual(candidates, static_robust_candidates(problem()))

    def test_rejects_a_problem_with_no_common_candidate(self):
        graph = GraphSequence((
            GraphSnapshot(
                0, NODES, (EDGE_A, EDGE_B), {"ea": 0.1, "eb": 0.4}
            ),
            GraphSnapshot(
                1, NODES, (EDGE_A, EDGE_B), {"ea": 0.1, "eb": 0.4}
            ),
            GraphSnapshot(2, NODES, (), None),
        ))
        uncertainty = BudgetedProbabilityUncertaintySet(
            {
                EdgeTimeCoordinate("ea", 0): 0.1,
                EdgeTimeCoordinate("eb", 0): 0.4,
                EdgeTimeCoordinate("ea", 1): 0.1,
                EdgeTimeCoordinate("eb", 1): 0.4,
            },
            {
                EdgeTimeCoordinate("ea", 0): 1.0,
                EdgeTimeCoordinate("eb", 0): 0.4,
                EdgeTimeCoordinate("ea", 1): 1.0,
                EdgeTimeCoordinate("eb", 1): 0.4,
            },
            Fraction(1),
        )
        inconsistent = ReallocationProblem(
            graph,
            uncertainty,
            frozenset({"vault"}),
            frozenset({"owner-a", "owner-b"}),
            ((GRANT_A,), (GRANT_B,)),
        )
        with self.assertRaisesRegex(
            ValueError,
            "no allocation feasible at every transition",
        ):
            static_robust_result(inconsistent)

    def test_enumeration_limit_is_explicit(self):
        with self.assertRaisesRegex(ValueError, "exceeding the enumeration limit"):
            static_robust_result(problem(), max_schedules=1)

    def test_invalid_problem_and_tolerance_are_rejected(self):
        with self.assertRaises(TypeError):
            static_robust_result({})
        with self.assertRaises(ValueError):
            static_robust_result(problem(), Fraction(0))


if __name__ == "__main__":
    unittest.main()

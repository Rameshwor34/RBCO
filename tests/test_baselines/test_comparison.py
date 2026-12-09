"""Baselines on a hand-built problem where nominal and worst case disagree.

Two owners can each reach the vault directly. Edge A is quiet at the
nominal probability 0.1 but its upper probability is 1.0, so one unit of
deviation budget makes it certain. Edge B is louder at 0.4 but has no
headroom: its worst case is exactly 0.4.

Granting only A is the best nominal choice (0.1 < 0.4) and the worst
possible robust choice (1.0 > 0.4). Granting only B is the reverse. That
makes the fixture a direct test of whether the risk-agnostic baseline is
really nominal-only and whether the proposed method is really robust.
"""

from __future__ import annotations

from fractions import Fraction
import json
import unittest

from rbco.allocations.types import CapabilityAllocation
from rbco.baselines import (
    BASELINE_NAMES,
    PROPOSED_METHOD,
    compare_baselines,
    greedy_schedule,
    random_schedule,
    risk_agnostic_schedule,
    static_schedule,
)
from rbco.graphs.types import (
    GraphSequence,
    GraphSnapshot,
    NetworkNode,
    NodeType,
    PropagationEdge,
)
from rbco.reallocation import ReallocationProblem
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)

QUIET = NetworkNode("owner-a", NodeType.AGENT, True, frozenset({"invoke"}))
LOUD = NetworkNode("owner-b", NodeType.AGENT, True, frozenset({"invoke"}))
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
NODES = (QUIET, LOUD, VAULT)

EDGE_A = PropagationEdge("ea", "owner-a", "vault", "invoke", "owner-a")
EDGE_B = PropagationEdge("eb", "owner-b", "vault", "invoke", "owner-b")

GRANT_A = CapabilityAllocation({("owner-a", "invoke")})
GRANT_B = CapabilityAllocation({("owner-b", "invoke")})

COORDINATE_A = EdgeTimeCoordinate("ea", 0)
COORDINATE_B = EdgeTimeCoordinate("eb", 0)


def problem() -> ReallocationProblem:
    return ReallocationProblem(
        graph=GraphSequence(
            (
                GraphSnapshot(0, NODES, (EDGE_A, EDGE_B), {"ea": 0.1, "eb": 0.4}),
                GraphSnapshot(1, NODES, (), None),
            )
        ),
        uncertainty=BudgetedProbabilityUncertaintySet(
            {COORDINATE_A: 0.1, COORDINATE_B: 0.4},
            {COORDINATE_A: 1.0, COORDINATE_B: 0.4},
            Fraction(1),
        ),
        protected_node_ids=frozenset({"vault"}),
        initial_compromised_node_ids=frozenset({"owner-a", "owner-b"}),
        candidates=((GRANT_A, GRANT_B),),
    )


class TestScheduleRules(unittest.TestCase):

    def test_static_takes_the_first_candidate(self):
        self.assertEqual(
            static_schedule(problem()).allocations,
            (GRANT_A,),
        )

    def test_greedy_is_pulled_to_the_nominal_choice(self):
        self.assertEqual(
            greedy_schedule(problem()).allocations,
            (GRANT_A,),
        )

    def test_risk_agnostic_is_the_nominal_optimum(self):
        self.assertEqual(
            risk_agnostic_schedule(problem()).allocations,
            (GRANT_A,),
        )

    def test_random_is_seeded_and_returns_a_candidate(self):
        first = random_schedule(problem(), seed=0)
        second = random_schedule(problem(), seed=0)

        self.assertEqual(first, second)
        self.assertIn(first.allocations[0], (GRANT_A, GRANT_B))

    def test_random_seed_must_be_an_integer_and_not_boolean(self):
        with self.assertRaises(TypeError):
            random_schedule(problem(), seed="0")

        with self.assertRaises(TypeError):
            random_schedule(problem(), seed=True)

    def test_every_rule_rejects_a_non_problem(self):
        for rule in (
            static_schedule,
            greedy_schedule,
            risk_agnostic_schedule,
        ):
            with self.subTest(rule=rule.__name__):
                with self.assertRaises(TypeError):
                    rule({})


class TestComparison(unittest.TestCase):

    def test_result_order_and_names(self):
        comparison = compare_baselines(problem())

        self.assertEqual(
            tuple(result.name for result in comparison.results),
            BASELINE_NAMES + (PROPOSED_METHOD,),
        )
        self.assertIs(comparison.proposed, comparison.results[-1])
        self.assertEqual(
            comparison.by_name("static").name,
            "static",
        )

    def test_unknown_baseline_name_is_rejected(self):
        comparison = compare_baselines(problem())

        with self.assertRaises(KeyError):
            comparison.by_name("oracle")

    def test_risk_agnostic_pays_for_its_nominal_choice(self):
        comparison = compare_baselines(problem())
        agnostic = comparison.by_name("risk-agnostic")
        proposed = comparison.proposed

        # The nominal-only rule picks the quiet edge...
        self.assertEqual(agnostic.schedule.allocations, (GRANT_A,))
        self.assertEqual(agnostic.nominal_risk, Fraction(0.1))
        self.assertEqual(agnostic.upper_bound, Fraction(1))

        # ...and the robust method rejects it for the loud, bounded edge.
        self.assertEqual(proposed.schedule.allocations, (GRANT_B,))
        self.assertEqual(proposed.nominal_risk, Fraction(0.4))
        self.assertEqual(proposed.lower_bound, Fraction(0.4))
        self.assertEqual(proposed.upper_bound, Fraction(0.4))

        self.assertLess(proposed.upper_bound, agnostic.lower_bound)

    def test_the_proposed_method_has_the_smallest_certified_worst_case(self):
        comparison = compare_baselines(problem())

        for result in comparison.results:
            self.assertLessEqual(
                comparison.proposed.upper_bound,
                result.upper_bound,
            )

        # The seeded random draw can tie with the proposed method by picking
        # the same schedule, so the tied bound is what must match, not one
        # particular object.
        self.assertEqual(
            comparison.best_by_upper_bound().upper_bound,
            comparison.proposed.upper_bound,
        )

    def test_every_schedule_is_one_of_the_candidates(self):
        comparison = compare_baselines(problem())
        candidates = problem().candidates[0]

        for result in comparison.results:
            with self.subTest(name=result.name):
                self.assertEqual(len(result.schedule.allocations), 1)
                self.assertIn(result.schedule.allocations[0], candidates)

    def test_every_result_carries_its_own_certificate(self):
        comparison = compare_baselines(problem())

        from rbco.risk.robust_certificate import (
            verify_robust_risk_certificate,
        )

        for result in comparison.results:
            with self.subTest(name=result.name):
                verify_robust_risk_certificate(
                    result.polynomial,
                    result.certificate,
                )
                self.assertEqual(
                    result.lower_bound,
                    result.polynomial.evaluate_deviations(
                        dict(
                            zip(
                                result.polynomial.coordinates,
                                result.certificate.witness_deviations,
                            )
                        )
                    ),
                )

    def test_rows_are_json_ready_and_end_with_the_proposed_method(self):
        comparison = compare_baselines(problem())
        rows = comparison.as_rows()

        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[-1]["name"], PROPOSED_METHOD)
        self.assertEqual(rows[0]["name"], "static")
        self.assertEqual(rows[0]["nominal_risk"], [3602879701896397, 36028797018963968])

        encoded = json.dumps(rows)
        self.assertIn("robust-certified", encoded)

    def test_comparison_is_deterministic(self):
        first = compare_baselines(problem(), seed=4)
        second = compare_baselines(problem(), seed=4)

        self.assertEqual(
            [result.schedule for result in first.results],
            [result.schedule for result in second.results],
        )
        self.assertEqual(
            [result.upper_bound for result in first.results],
            [result.upper_bound for result in second.results],
        )

    def test_a_non_problem_is_rejected(self):
        with self.assertRaises(TypeError):
            compare_baselines({"graph": None})


if __name__ == "__main__":
    unittest.main()

"""The outer schedule search: candidate handling, certified selection, honesty.

The fixtures use a two-transition hand graph whose risk is easy to reason
about by hand: agent-0 may pass the capability to agent-1, and agent-1 may
pass it to the vault. With the initial compromise on agent-0 and a grant at
each transition, the protected event occurs exactly when both attempts
succeed, so the worst case under a unit budget is 3/4 * 3/4 = 9/16.
"""

from __future__ import annotations

from fractions import Fraction
import json
import unittest

from rbco.allocations.types import CapabilityAllocation
from rbco.graphs.types import (
    GraphSequence,
    GraphSnapshot,
    NetworkNode,
    NodeType,
    PropagationEdge,
)
from rbco.reallocation import (
    ReallocationProblem,
    allocation_supersets,
    result_summary,
    solve_reallocation,
)
from rbco.risk.robust_certificate import verify_robust_risk_certificate
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)

OWNER = NetworkNode("agent-0", NodeType.AGENT, True, frozenset({"invoke"}))
RELAY = NetworkNode(
    "agent-1",
    NodeType.AGENT,
    True,
    frozenset({"invoke", "audit"}),
)
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
NODES = (OWNER, RELAY, VAULT)

PASS = PropagationEdge("e0", "agent-0", "agent-1", "invoke", "agent-0")
REACH = PropagationEdge("e1", "agent-1", "vault", "invoke", "agent-1")

GRANT_OWNER = CapabilityAllocation({("agent-0", "invoke")})
GRANT_RELAY = CapabilityAllocation({("agent-1", "invoke")})
NO_GRANT = CapabilityAllocation(())


def graph() -> GraphSequence:
    return GraphSequence(
        (
            GraphSnapshot(0, NODES, (PASS,), {"e0": 0.5}),
            GraphSnapshot(1, NODES, (REACH,), {"e1": 0.5}),
            GraphSnapshot(2, NODES, (), None),
        )
    )


def uncertainty() -> BudgetedProbabilityUncertaintySet:
    return BudgetedProbabilityUncertaintySet(
        {
            EdgeTimeCoordinate("e0", 0): 0.5,
            EdgeTimeCoordinate("e1", 1): 0.5,
        },
        {
            EdgeTimeCoordinate("e0", 0): 1.0,
            EdgeTimeCoordinate("e1", 1): 1.0,
        },
        Fraction(1),
    )


def problem(
    *,
    initial: frozenset[str] = frozenset({"agent-0"}),
    first: tuple[CapabilityAllocation, ...] = (GRANT_OWNER, NO_GRANT),
    second: tuple[CapabilityAllocation, ...] = (GRANT_RELAY, NO_GRANT),
) -> ReallocationProblem:
    return ReallocationProblem(
        graph=graph(),
        uncertainty=uncertainty(),
        protected_node_ids=frozenset({"vault"}),
        initial_compromised_node_ids=initial,
        candidates=(first, second),
    )


class TestProblemValidation(unittest.TestCase):

    def test_candidate_group_count_must_match_the_horizon(self):
        with self.assertRaises(ValueError):
            ReallocationProblem(
                graph=graph(),
                uncertainty=uncertainty(),
                protected_node_ids=frozenset({"vault"}),
                initial_compromised_node_ids=frozenset(),
                candidates=((GRANT_OWNER,),),
            )

    def test_every_transition_needs_a_candidate(self):
        with self.assertRaises(ValueError):
            ReallocationProblem(
                graph=graph(),
                uncertainty=uncertainty(),
                protected_node_ids=frozenset({"vault"}),
                initial_compromised_node_ids=frozenset(),
                candidates=((GRANT_OWNER,), ()),
            )

    def test_candidates_must_be_allocations(self):
        with self.assertRaises(TypeError):
            ReallocationProblem(
                graph=graph(),
                uncertainty=uncertainty(),
                protected_node_ids=frozenset({"vault"}),
                initial_compromised_node_ids=frozenset(),
                candidates=(({"agent-0"}, NO_GRANT), (NO_GRANT,)),
            )

    def test_schedule_count_is_the_cartesian_product(self):
        self.assertEqual(problem().schedule_count, 4)

    def test_schedule_limit_is_enforced(self):
        with self.assertRaises(ValueError):
            solve_reallocation(problem(), Fraction(1, 64), max_schedules=3)

    def test_tolerance_must_be_positive_and_fractional(self):
        with self.assertRaises(ValueError):
            solve_reallocation(problem(), Fraction(0))

        with self.assertRaises(TypeError):
            solve_reallocation(problem(), "tolerance")


class TestCertifiedSelection(unittest.TestCase):

    def test_the_no_grant_schedule_is_chosen_and_proven_optimal(self):
        result = solve_reallocation(problem(), Fraction(1, 64))

        self.assertEqual(len(result.assessments), 4)
        self.assertEqual(
            result.best_schedule.allocations,
            (NO_GRANT, NO_GRANT),
        )
        self.assertEqual(result.lower_bound, Fraction(0))
        self.assertEqual(result.upper_bound, Fraction(0))
        self.assertEqual(result.certificate.status, "exact_optimum")
        self.assertTrue(result.is_proven_optimal)
        self.assertEqual(result.ambiguous_pairs, ())

    def test_the_granted_schedule_certifies_the_hand_computed_worst_case(self):
        result = solve_reallocation(problem(), Fraction(1, 64))
        granted = next(
            assessment
            for assessment in result.assessments
            if assessment.schedule.allocations
            == (GRANT_OWNER, GRANT_RELAY)
        )

        self.assertLessEqual(granted.lower_bound, Fraction(9, 16))
        self.assertGreaterEqual(granted.upper_bound, Fraction(9, 16))
        self.assertGreater(granted.lower_bound, result.upper_bound)

        verify_robust_risk_certificate(
            granted.polynomial,
            granted.certificate,
        )

    def test_every_assessment_is_a_verified_certificate(self):
        result = solve_reallocation(problem(), Fraction(1, 64))

        for assessment in result.assessments:
            with self.subTest(index=result.assessments.index(assessment)):
                verify_robust_risk_certificate(
                    assessment.polynomial,
                    assessment.certificate,
                )
                self.assertLessEqual(
                    assessment.lower_bound,
                    assessment.upper_bound,
                )

    def test_every_candidate_is_worse_or_equal_to_the_chosen_bound(self):
        result = solve_reallocation(problem(), Fraction(1, 64))

        for assessment in result.assessments:
            self.assertGreaterEqual(
                assessment.lower_bound,
                result.upper_bound,
            )

    def test_a_tie_does_not_make_the_choice_unproven(self):
        # With no initial compromise no schedule can reach the vault, so all
        # four certificates are exact zeros and every schedule is optimal.
        result = solve_reallocation(
            problem(initial=frozenset()),
            Fraction(1, 64),
        )

        self.assertTrue(result.is_proven_optimal)
        self.assertEqual(result.lower_bound, Fraction(0))
        self.assertEqual(result.upper_bound, Fraction(0))
        self.assertEqual(
            result.best_schedule.allocations,
            (NO_GRANT, NO_GRANT),
        )

    def test_a_resource_limited_search_reports_the_ambiguity(self):
        # Two schedules with the same risk-bearing grant and one irrelevant
        # extra grant. One node per search cannot subdivide, so both
        # certificates keep a wide interval and the choice is unproven even
        # though a best observed schedule is still returned.
        extra = CapabilityAllocation(
            {("agent-1", "invoke"), ("agent-1", "audit")}
        )
        result = solve_reallocation(
            problem(
                first=(GRANT_OWNER,),
                second=(GRANT_RELAY, extra),
            ),
            Fraction(1, 1024),
            max_nodes=1,
        )

        self.assertEqual(len(result.assessments), 2)
        self.assertFalse(result.is_proven_optimal)
        self.assertNotEqual(result.ambiguous_pairs, ())

        for best_index, other_index in result.ambiguous_pairs:
            self.assertEqual(best_index, result.best_index)
            self.assertLess(
                result.assessments[other_index].lower_bound,
                result.upper_bound,
            )

    def test_selection_prefers_the_smaller_upper_bound(self):
        result = solve_reallocation(problem(), Fraction(1, 64))
        uppers = [
            assessment.upper_bound
            for assessment in result.assessments
        ]

        self.assertEqual(result.upper_bound, min(uppers))


class TestCapabilityFloor(unittest.TestCase):

    def test_required_grants_appear_in_every_superset(self):
        available = {
            ("agent-0", "invoke"),
            ("agent-0", "read"),
            ("agent-0", "write"),
        }
        required = {("agent-0", "invoke")}

        allocations = allocation_supersets(available, required)

        self.assertEqual(len(allocations), 4)
        self.assertEqual(
            len({allocation.grants for allocation in allocations}),
            4,
        )

        for allocation in allocations:
            self.assertIn(("agent-0", "invoke"), allocation.grants)

    def test_enumeration_order_is_deterministic(self):
        available = {("agent-0", "b"), ("agent-0", "a")}

        first = allocation_supersets(available)
        second = allocation_supersets(available)

        self.assertEqual(first, second)
        self.assertEqual(
            [len(allocation.grants) for allocation in first],
            [0, 1, 1, 2],
        )

    def test_a_floor_outside_the_available_grants_is_rejected(self):
        with self.assertRaises(ValueError):
            allocation_supersets(
                {("agent-0", "invoke")},
                {("agent-0", "admin")},
            )

    def test_too_many_optional_grants_are_rejected(self):
        available = {
            (f"agent-0", f"cap-{index}") for index in range(4)
        }

        with self.assertRaises(ValueError):
            allocation_supersets(available, max_grants=3)

    def test_a_floor_only_candidate_set_collapses_to_one_schedule(self):
        first = allocation_supersets(
            {("agent-0", "invoke")},
            {("agent-0", "invoke")},
        )
        second = allocation_supersets(
            {("agent-1", "invoke")},
            {("agent-1", "invoke")},
        )

        result = solve_reallocation(
            problem(first=first, second=second),
            Fraction(1, 64),
        )

        self.assertEqual(len(result.assessments), 1)
        self.assertTrue(result.is_proven_optimal)
        self.assertEqual(
            result.best_schedule.allocations,
            first + second,
        )


class TestSummary(unittest.TestCase):

    def test_summary_is_json_ready_and_names_the_choice(self):
        result = solve_reallocation(problem(), Fraction(1, 64))
        summary = result_summary(result)

        self.assertEqual(summary["schedules_evaluated"], 4)
        self.assertEqual(summary["is_proven_optimal"], True)
        self.assertEqual(summary["lower_bound"], [0, 1])
        self.assertEqual(summary["upper_bound"], [0, 1])
        self.assertEqual(summary["status"], "exact_optimum")
        self.assertEqual(summary["best_schedule"], [[], []])
        self.assertEqual(len(summary["rows"]), 4)

        encoded = json.dumps(summary)
        self.assertIn("best_index", encoded)

    def test_summary_rejects_a_non_result(self):
        with self.assertRaises(TypeError):
            result_summary({})


if __name__ == "__main__":
    unittest.main()

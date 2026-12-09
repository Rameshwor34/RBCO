"""The schedule certificate: it re-verifies, and forgery is rejected.

The fixture is a two-transition chain where dropping the grant gives an
exact zero worst case, so the selection is proven and the arithmetic is
easy to follow. The forgery cases change one field at a time.
"""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
import unittest

from rbco.allocations.types import CapabilityAllocation
from rbco.reallocation import (
    ScheduleCertificate,
    allocation_supersets,
    candidate_set_sha256,
    certificate_digest,
    issue_schedule_certificate,
    solve_reallocation,
    verify_schedule_certificate,
)
from rbco.reallocation.search import ReallocationProblem
from rbco.scenarios import chain_scenario


def problem() -> ReallocationProblem:
    scenario = chain_scenario(length=2, seed=0)
    candidates = []

    for snapshot in scenario.graph.transition_snapshots:
        available = {
            (edge.capability_owner_id, edge.capability_id)
            for edge in snapshot.propagation_edges
        }
        candidates.append(allocation_supersets(available))

    return ReallocationProblem(
        graph=scenario.graph,
        uncertainty=scenario.uncertainty,
        protected_node_ids=scenario.protected_node_ids,
        initial_compromised_node_ids=scenario.initial_compromised_node_ids,
        candidates=tuple(candidates),
    )


def ambiguous_problem() -> ReallocationProblem:
    """Two schedules whose certified intervals overlap at one node."""

    from rbco.graphs.types import (
        GraphSequence,
        GraphSnapshot,
        NetworkNode,
        NodeType,
        PropagationEdge,
    )
    from rbco.uncertainty.types import (
        BudgetedProbabilityUncertaintySet,
        EdgeTimeCoordinate,
    )

    quiet = NetworkNode("qa", NodeType.AGENT, True, frozenset({"invoke"}))
    loud = NetworkNode("qb", NodeType.AGENT, True, frozenset({"invoke"}))
    vault = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
    nodes = (quiet, loud, vault)
    edge_a = PropagationEdge("ea", "qa", "vault", "invoke", "qa")
    edge_b = PropagationEdge("eb", "qb", "vault", "invoke", "qb")

    return ReallocationProblem(
        graph=GraphSequence(
            (
                GraphSnapshot(
                    0,
                    nodes,
                    (edge_a, edge_b),
                    {"ea": 0.1, "eb": 0.4},
                ),
                GraphSnapshot(1, nodes, (), None),
            )
        ),
        uncertainty=BudgetedProbabilityUncertaintySet(
            {EdgeTimeCoordinate("ea", 0): 0.1,
             EdgeTimeCoordinate("eb", 0): 0.4},
            {EdgeTimeCoordinate("ea", 0): 1.0,
             EdgeTimeCoordinate("eb", 0): 0.4},
            # A zero budget makes the quiet edge undecidable at one search
            # node (0.1 at the feasible point, 1.0 for the box) while the
            # loud edge is constant, so the intervals overlap.
            Fraction(0),
        ),
        protected_node_ids=frozenset({"vault"}),
        initial_compromised_node_ids=frozenset({"qa", "qb"}),
        candidates=(
            (
                CapabilityAllocation({("qa", "invoke")}),
                CapabilityAllocation({("qb", "invoke")}),
            ),
        ),
    )


def certificate() -> tuple[ReallocationProblem, ScheduleCertificate]:
    instance = problem()
    result = solve_reallocation(instance, Fraction(1, 64))
    return instance, issue_schedule_certificate(result)


class TestIssueAndVerify(unittest.TestCase):

    def test_a_fresh_certificate_verifies(self):
        instance, issued = certificate()

        verify_schedule_certificate(instance, issued)

        # Candidate order is (empty, granted) per transition, so index 0 is
        # the schedule that grants nothing at either step.
        self.assertEqual(issued.chosen_index, 0)
        self.assertTrue(issued.is_proven_optimal)
        self.assertEqual(issued.competitor_upper_bounds[0], Fraction(0))
        self.assertEqual(
            issued.schedule.allocations,
            (CapabilityAllocation(()), CapabilityAllocation(())),
        )

    def test_the_digest_is_stable_for_one_problem(self):
        instance, first = certificate()
        second = issue_schedule_certificate(
            solve_reallocation(instance, Fraction(1, 64))
        )

        self.assertEqual(certificate_digest(first), certificate_digest(second))
        self.assertEqual(
            candidate_set_sha256(instance),
            first.candidate_set_sha256,
        )

    def test_a_different_candidate_set_changes_the_digest(self):
        first = problem()
        second = problem()
        shrunk = ReallocationProblem(
            graph=second.graph,
            uncertainty=second.uncertainty,
            protected_node_ids=second.protected_node_ids,
            initial_compromised_node_ids=second.initial_compromised_node_ids,
            candidates=tuple(group[:1] for group in second.candidates),
        )

        self.assertEqual(
            candidate_set_sha256(first),
            candidate_set_sha256(second),
        )
        self.assertNotEqual(
            candidate_set_sha256(first),
            candidate_set_sha256(shrunk),
        )


class TestForgery(unittest.TestCase):

    def test_a_schedule_that_is_not_a_candidate_is_rejected(self):
        instance, issued = certificate()
        forged = replace(
            issued,
            schedule=replace(
                issued.schedule,
                allocations=(
                    CapabilityAllocation({("agent-0", "invoke")}),
                    CapabilityAllocation(()),
                ),
            ),
        )

        with self.assertRaisesRegex(ValueError, "not the candidate"):
            verify_schedule_certificate(instance, forged)

    def test_a_certificate_for_another_candidate_set_is_rejected(self):
        instance, issued = certificate()
        shrunk = ReallocationProblem(
            graph=instance.graph,
            uncertainty=instance.uncertainty,
            protected_node_ids=instance.protected_node_ids,
            initial_compromised_node_ids=instance.initial_compromised_node_ids,
            candidates=tuple(group[:1] for group in instance.candidates),
        )

        with self.assertRaisesRegex(ValueError, "different candidate set"):
            verify_schedule_certificate(shrunk, issued)

    def test_a_tampered_bound_is_rejected(self):
        instance, issued = certificate()
        bounds = list(issued.competitor_lower_bounds)
        bounds[issued.chosen_index] = Fraction(1, 100)
        forged = replace(issued, competitor_lower_bounds=tuple(bounds))

        with self.assertRaisesRegex(ValueError, "does not agree"):
            verify_schedule_certificate(instance, forged)

    def test_a_competitor_that_beats_the_choice_is_rejected(self):
        instance, issued = certificate()
        uppers = list(issued.competitor_upper_bounds)
        uppers[(issued.chosen_index + 1) % len(uppers)] = Fraction(-1)
        forged = replace(issued, competitor_upper_bounds=tuple(uppers))

        with self.assertRaises(ValueError):
            verify_schedule_certificate(instance, forged)

    def test_a_false_optimality_claim_is_rejected(self):
        # Two risky schedules and one search node each, so the intervals
        # overlap and the selection is honestly inconclusive.
        instance = ambiguous_problem()
        limited = solve_reallocation(
            instance,
            Fraction(1, 1024),
            max_nodes=1,
        )
        self.assertFalse(limited.is_proven_optimal)

        issued = issue_schedule_certificate(limited)
        forged = replace(issued, is_proven_optimal=True)

        with self.assertRaisesRegex(ValueError, "proven optimality"):
            verify_schedule_certificate(instance, forged)

    def test_a_tampered_robust_certificate_is_rejected(self):
        instance, issued = certificate()
        forged = replace(
            issued,
            robust_certificate=replace(
                issued.robust_certificate,
                upper_bound=Fraction(1, 2),
            ),
        )

        with self.assertRaises(ValueError):
            verify_schedule_certificate(instance, forged)

    def test_the_digest_notices_a_changed_bound(self):
        _, issued = certificate()
        uppers = list(issued.competitor_upper_bounds)
        uppers[0] = uppers[0] + Fraction(1, 10)
        forged = replace(issued, competitor_upper_bounds=tuple(uppers))

        self.assertNotEqual(
            certificate_digest(issued),
            certificate_digest(forged),
        )

    def test_the_scope_label_is_fixed(self):
        _, issued = certificate()

        with self.assertRaisesRegex(ValueError, "scope"):
            replace(issued, scope="anything")


class TestRejections(unittest.TestCase):

    def test_bad_types_are_rejected(self):
        instance, issued = certificate()

        with self.assertRaises(TypeError):
            verify_schedule_certificate({}, issued)

        with self.assertRaises(TypeError):
            verify_schedule_certificate(instance, {})

        with self.assertRaises(TypeError):
            issue_schedule_certificate({})

        with self.assertRaises(TypeError):
            candidate_set_sha256({})

        with self.assertRaises(TypeError):
            certificate_digest({})


if __name__ == "__main__":
    unittest.main()

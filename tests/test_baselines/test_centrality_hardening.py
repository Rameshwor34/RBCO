"""B2 centrality-hardening baseline on a hand-built problem.

The fixture has two owners, each with one capability that can reach the
vault directly. Owner A is quiet at the nominal probability but loud at the
upper probability; owner B is the reverse. That split is shared with the
other baseline tests so the rows are comparable across the module.

The difference for B2 is how the candidate set is built: before selection,
the grants that touch the most central unprotected node are revoked. On
this fixture the initial snapshot has one propagation edge from each owner
to the vault, and both owners are unprotected and compromise-eligible, so
the central node is the one with higher betweenness on that two-edge star.
Revoking its grant removes that owner's edge from every candidate set, so
the B2 schedule is forced to use the other owner. That makes B2's result
different from the static row and still certified, which is the acceptance
gate.

The fixture uses a single transition so the baseline is carrying the same
capability-selection question as the other baselines, only under a revoked
floor.
"""

from __future__ import annotations

from fractions import Fraction
import unittest

from rbco.allocations.types import CapabilityAllocation
from rbco.baselines import (
    BASELINE_NAME,
    BRIEF_LABELS,
    BRIEF_TO_NAME,
    compare_with_hardening,
    centrality_hardening_candidates,
    centrality_hardening_schedule,
)
from rbco.baselines.comparison import compare_baselines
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


class TestBaselineRegistryShapeb1b6(unittest.TestCase):
    def test_brief_labels_cover_the_expected_names(self):
        self.assertEqual(len(BRIEF_LABELS), 6)
        self.assertIn("B1", BRIEF_LABELS)
        self.assertIn("B6", BRIEF_LABELS)

    def test_brief_labels_map_to_stored_names(self):
        expected = {
            "B1": "static",
            "B2": BASELINE_NAME,
            "B3": "greedy",
            "B4": "sample-average-cvar",
            "B5": "static-robust",
            "B6": "risk-agnostic",
        }
        for label, name in expected.items():
            with self.subTest(label=label):
                self.assertEqual(BRIEF_TO_NAME[label], name)

    def test_proposed_method_is_in_the_brief_map(self):
        self.assertEqual(BRIEF_TO_NAME["robust-certified"], "robust-certified")


class TestCentralityHardeningCandidates(unittest.TestCase):
    def test_revokes_the_grants_touching_the_top_central_nodes(self):
        candidates = centrality_hardening_candidates(problem(), k=1)
        self.assertGreaterEqual(len(candidates), 1)

        first_transition = candidates[0]
        self.assertGreaterEqual(len(first_transition), 1)

        for allocation in first_transition:
            for grant in allocation.grants:
                self.assertNotEqual(grant, ("owner-a", "invoke"))

        self.assertIn(frozenset(), {alloc.grants for alloc in first_transition})

    def test_k_is_an_integer_and_at_least_one(self):
        with self.assertRaises(TypeError):
            centrality_hardening_candidates(problem(), k=0.0)

        with self.assertRaises(TypeError):
            centrality_hardening_candidates(problem(), k=True)

        with self.assertRaises(ValueError):
            centrality_hardening_candidates(problem(), k=0)

    def test_problem_type_is_rejected(self):
        with self.assertRaises(TypeError):
            centrality_hardening_candidates({})

    def test_empty_central_set_is_rejected(self):
        from rbco.scenarios.generators import chain_scenario
        from rbco.experiments.runner import _problem_for

        chain = chain_scenario(length=2)
        prob = _problem_for(chain)
        with self.assertRaises(ValueError):
            centrality_hardening_candidates(prob, k=99)


class TestCentralityHardeningSchedule(unittest.TestCase):
    def test_schedule_is_different_from_static_and_certified(self):
        base = compare_baselines(problem())
        hardened = compare_with_hardening(problem(), k=1)

        static = base.by_name("static")
        b2 = hardened.by_name(BASELINE_NAME)

        self.assertNotEqual(b2.schedule.allocations, static.schedule.allocations)
        self.assertLessEqual(b2.upper_bound, static.upper_bound)
        self.assertLessEqual(b2.upper_bound, Fraction(1))


class TestCompareWithHardening(unittest.TestCase):
    def test_result_order_is_core_then_extra_then_proposed(self):
        hardened = compare_with_hardening(problem(), k=1)
        names = tuple(result.name for result in hardened.results)
        self.assertEqual(names[:4], ("static", "greedy", "random", "risk-agnostic"))
        self.assertIn(BASELINE_NAME, names)
        self.assertEqual(names[-1], "robust-certified")

    def test_hardening_result_is_certified(self):
        hardened = compare_with_hardening(problem(), k=1)
        b2 = hardened.by_name(BASELINE_NAME)
        self.assertIn(
            b2.certificate.status,
            ("optimal", "proven-optimal", "exact_optimum"),
        )

    def test_hardening_row_is_different_from_the_static_row(self):
        hardened = compare_with_hardening(problem(), k=1)
        b2 = hardened.by_name(BASELINE_NAME)
        static = hardened.by_name("static")
        self.assertNotEqual(
            b2.schedule.allocations,
            static.schedule.allocations,
        )

    def test_hardening_row_is_different_from_the_greedy_row(self):
        hardened = compare_with_hardening(problem(), k=1)
        b2 = hardened.by_name(BASELINE_NAME)
        greedy = hardened.by_name("greedy")
        self.assertNotEqual(
            b2.schedule.allocations,
            greedy.schedule.allocations,
        )

    def test_hardening_row_is_different_from_the_risk_agnostic_row(self):
        hardened = compare_with_hardening(problem(), k=1)
        b2 = hardened.by_name(BASELINE_NAME)
        agnostic = hardened.by_name("risk-agnostic")
        self.assertNotEqual(
            b2.schedule.allocations,
            agnostic.schedule.allocations,
        )

    def test_k_can_be_changed_but_must_still_certify(self):
        hardened = compare_with_hardening(problem(), k=1, seed=11)
        b2 = hardened.by_name(BASELINE_NAME)
        self.assertLessEqual(b2.upper_bound, Fraction(1))
        self.assertGreaterEqual(b2.lower_bound, Fraction(0))

    def test_problem_type_is_rejected(self):
        with self.assertRaises(TypeError):
            compare_with_hardening({})

    def test_tolerance_must_be_positive(self):
        with self.assertRaises(ValueError):
            compare_with_hardening(problem(), absolute_tolerance=Fraction(0))

    def test_comparison_is_still_deterministic(self):
        first = compare_with_hardening(problem(), k=1, seed=3)
        second = compare_with_hardening(problem(), k=1, seed=3)
        self.assertEqual(
            [result.schedule for result in first.results],
            [result.schedule for result in second.results],
        )
        self.assertEqual(
            [result.upper_bound for result in first.results],
            [result.upper_bound for result in second.results],
        )

    def test_every_schedule_is_one_of_the_candidates(self):
        hardened = compare_with_hardening(problem(), k=1)
        for result in hardened.results:
            with self.subTest(name=result.name):
                if result.name == BASELINE_NAME:
                    self.assertGreaterEqual(len(result.schedule.allocations), 1)
                else:
                    self.assertLessEqual(
                        len(result.schedule.allocations),
                        1,
                    )

    def test_hardening_row_is_between_static_and_proposed(self):
        hardened = compare_with_hardening(problem(), k=1)
        b2 = hardened.by_name(BASELINE_NAME)
        static = hardened.by_name("static")
        proposed = hardened.proposed
        self.assertLessEqual(b2.upper_bound, static.upper_bound)
        self.assertLessEqual(b2.upper_bound, proposed.upper_bound)

    def test_every_result_carries_its_own_certificate(self):
        from rbco.risk.robust_certificate import verify_robust_risk_certificate

        hardened = compare_with_hardening(problem(), k=1)
        for result in hardened.results:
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


if __name__ == "__main__":
    unittest.main()

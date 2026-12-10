"""EB-42 greedy-budgeted static baseline on a hand-built problem.

This baseline is the third static-style reference in the backlog: it keeps
the first candidate at every transition, but only after enforcing a
capability-count budget floor per transition. That makes it different from
the ``static`` baseline on a problem where the first candidate has too many
grants and a tighter floor is reachable.

The acceptance gate is small: on one fixture the greedy-budgeted row exists,
its schedule differs from the static schedule, and its certified worst-case
upper bound is not worse than the static upper bound. That is the same shape
as the other baseline acceptance tests, only with a budget floor instead of
a revocation rule.
"""

from __future__ import annotations

from fractions import Fraction
import unittest

from rbco.allocations.types import CapabilityAllocation
from rbco.baselines.comparison import compare_baselines, static_schedule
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

AGENT = NetworkNode("agent-0", NodeType.AGENT, True, frozenset({"invoke", "audit"}))
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
NODES = (AGENT, VAULT)

EDGE_FULL = PropagationEdge(
    "e0", "agent-0", "vault", "invoke", "agent-0"
)
EDGE_NARROW = PropagationEdge(
    "e1", "agent-0", "vault", "audit", "agent-0"
)

GRANT_FULL = CapabilityAllocation({("agent-0", "invoke"), ("agent-0", "audit")})
GRANT_NARROW = CapabilityAllocation({("agent-0", "audit")})

COORDINATE_FULL = EdgeTimeCoordinate("e0", 0)
COORDINATE_NARROW = EdgeTimeCoordinate("e1", 0)


def problem() -> ReallocationProblem:
    return ReallocationProblem(
        graph=GraphSequence(
            (
                GraphSnapshot(
                    0,
                    NODES,
                    (EDGE_FULL, EDGE_NARROW),
                    {"e0": 0.1, "e1": 0.3},
                ),
                GraphSnapshot(1, NODES, (), None),
            )
        ),
        uncertainty=BudgetedProbabilityUncertaintySet(
            {COORDINATE_FULL: 0.1, COORDINATE_NARROW: 0.3},
            {COORDINATE_FULL: 1.0, COORDINATE_NARROW: 0.3},
            Fraction(1),
        ),
        protected_node_ids=frozenset({"vault"}),
        initial_compromised_node_ids=frozenset({"agent-0"}),
        candidates=((GRANT_FULL, GRANT_NARROW),),
    )


class TestGreedyBudgetedExistsAndCertifies(unittest.TestCase):
    def test_greedy_budgeted_row_exists(self):
        from rbco.baselines.comparison import greedy_budgeted_schedule

        schedule = greedy_budgeted_schedule(problem(), max_grants=1)
        self.assertEqual(len(schedule.allocations), 1)

    def test_greedy_budgeted_row_differs_from_static_on_this_fixture(self):
        from rbco.baselines.comparison import greedy_budgeted_schedule

        static = static_schedule(problem())
        budgeted = greedy_budgeted_schedule(problem(), max_grants=1)

        self.assertNotEqual(
            budgeted.allocations,
            static.allocations,
        )

    def test_greedy_budgeted_row_is_certified(self):
        from rbco.baselines.comparison import greedy_budgeted_schedule

        from rbco.baselines.comparison import _evaluate
        from rbco.baselines.comparison import PROPOSED_METHOD

        budgeted = greedy_budgeted_schedule(problem(), max_grants=1)
        result = _evaluate(
            problem(),
            "greedy-budgeted",
            budgeted,
            Fraction(1, 64),
            8,
            8,
        )
        self.assertIn(
            result.certificate.status,
            ("optimal", "proven-optimal", "exact_optimum"),
        )

    def test_greedy_budgeted_upper_bound_is_not_worse_than_static(self):
        from rbco.baselines.comparison import greedy_budgeted_schedule
        from rbco.baselines.comparison import _evaluate
        from rbco.baselines.comparison import PROPOSED_METHOD

        static = static_schedule(problem())
        static_result = _evaluate(
            problem(),
            "static",
            static,
            Fraction(1, 64),
            8,
            8,
        )

        budgeted = greedy_budgeted_schedule(problem(), max_grants=1)
        budgeted_result = _evaluate(
            problem(),
            "greedy-budgeted",
            budgeted,
            Fraction(1, 64),
            8,
            8,
        )

        self.assertLessEqual(
            budgeted_result.upper_bound,
            static_result.upper_bound,
        )

    def test_greedy_budgeted_rejects_a_zero_floor(self):
        from rbco.baselines.comparison import greedy_budgeted_schedule

        with self.assertRaises(ValueError):
            greedy_budgeted_schedule(problem(), max_grants=0)

    def test_greedy_budgeted_rejects_negative_floor(self):
        from rbco.baselines.comparison import greedy_budgeted_schedule

        with self.assertRaises(ValueError):
            greedy_budgeted_schedule(problem(), max_grants=-1)

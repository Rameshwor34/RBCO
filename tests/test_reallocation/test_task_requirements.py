"""Task feasibility and grant churn remain explicit problem metadata."""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
import unittest

from rbco.reallocation.search import (
    ReallocationProblem,
    schedule_reconfiguration_cost,
    schedule_task_utility,
)
from rbco.allocations.types import CapabilityAllocationSchedule
from tests.test_baselines.test_comparison import GRANT_A, GRANT_B, problem


class TestTaskRequirements(unittest.TestCase):
    def test_utility_and_reconfiguration_cost_are_exact_for_a_schedule(self):
        source = replace(
            problem(),
            task_grant_options=(
                frozenset({("owner-a", "invoke"), ("owner-b", "invoke")}),
            ),
            static_candidates=(GRANT_A, GRANT_B),
            initial_allocation=GRANT_A,
        )
        self.assertEqual(
            schedule_task_utility(source, CapabilityAllocationSchedule((GRANT_A,))),
            Fraction(1),
        )
        self.assertEqual(
            schedule_reconfiguration_cost(
                source,
                CapabilityAllocationSchedule((GRANT_A,)),
            ),
            0,
        )
        self.assertEqual(
            schedule_reconfiguration_cost(
                source,
                CapabilityAllocationSchedule((GRANT_B,)),
            ),
            2,
        )

    def test_task_constraints_reject_empty_or_noncovering_candidates(self):
        source = problem()
        with self.assertRaisesRegex(ValueError, "meet the task grant requirement"):
            ReallocationProblem(
                source.graph,
                source.uncertainty,
                source.protected_node_ids,
                source.initial_compromised_node_ids,
                ((GRANT_A,),),
                task_grant_options=(frozenset({("owner-b", "invoke")}),),
            )

    def test_static_candidates_must_cover_every_transition(self):
        source = problem()
        with self.assertRaisesRegex(ValueError, "does not meet every task"):
            ReallocationProblem(
                source.graph,
                source.uncertainty,
                source.protected_node_ids,
                source.initial_compromised_node_ids,
                ((GRANT_A,),),
                task_grant_options=(
                    frozenset({("owner-a", "invoke")}),
                ),
                static_candidates=(GRANT_B,),
            )


if __name__ == "__main__":
    unittest.main()

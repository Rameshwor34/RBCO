"""Receding-horizon decisions are repeated, bounded and observable."""

from dataclasses import replace
from fractions import Fraction
import unittest

from rbco.experiments.runner import problem_for_scenario
from rbco.reallocation.controller import run_receding_horizon
from rbco.scenarios import chain_scenario, mesh_scenario


class TestRecedingHorizonController(unittest.TestCase):
    def test_safe_plan_replans_and_applies_one_action_per_transition(self):
        problem = problem_for_scenario(mesh_scenario(agents=3, horizon=2))

        result = run_receding_horizon(
            problem,
            risk_budget=Fraction(1),
            seed=11,
        )

        self.assertEqual(len(result.steps), problem.graph.horizon)
        self.assertEqual(len(result.states), problem.graph.horizon + 1)
        self.assertTrue(all(step.controller_status == "accepted" for step in result.steps))
        self.assertTrue(all(step.risk_upper_bound <= Fraction(1) for step in result.steps))
        self.assertTrue(all(step.allocation is not None for step in result.steps))
        self.assertEqual(result.states[0].sorted_compromised_node_ids,
                         tuple(sorted(problem.initial_compromised_node_ids)))
        self.assertEqual(result.evidence_class, "simulation_estimate")

        repeated = run_receding_horizon(
            problem,
            risk_budget=Fraction(1),
            seed=11,
        )
        self.assertEqual(result, repeated)

    def test_budget_failure_uses_explicit_critical_task_fallback(self):
        problem = problem_for_scenario(chain_scenario(length=2))

        result = run_receding_horizon(
            problem,
            risk_budget=Fraction(0),
            seed=0,
        )

        self.assertTrue(result.steps)
        self.assertEqual(result.steps[0].controller_status, "fallback_budget")
        self.assertTrue(result.steps[0].risk_budget_violated)
        self.assertEqual(
            result.steps[0].fallback_reason,
            "no candidate schedule met the risk budget",
        )
        self.assertEqual(result.steps[0].task_utility, Fraction(1))
        self.assertTrue(result.steps[0].critical_task_fallback)
        self.assertEqual(
            result.steps[0].critical_task,
            tuple(sorted(problem.task_grant_options[0])),
        )
        self.assertTrue(result.steps[0].critical_task)

    def test_budget_failure_without_a_critical_task_stays_generic(self):
        problem = replace(
            problem_for_scenario(chain_scenario(length=2)),
            critical_task_options=None,
        )
        result = run_receding_horizon(
            problem,
            risk_budget=Fraction(0),
            seed=0,
        )
        self.assertEqual(result.steps[0].controller_status, "fallback_budget")
        self.assertIsNone(result.steps[0].critical_task)
        self.assertFalse(result.steps[0].critical_task_fallback)

    def test_schedule_limit_falls_back_to_a_certified_one_step_choice(self):
        problem = problem_for_scenario(mesh_scenario(agents=3, horizon=2))

        result = run_receding_horizon(
            problem,
            risk_budget=Fraction(1),
            max_schedules=1,
        )

        self.assertEqual(result.steps[0].controller_status, "fallback_resource")
        self.assertEqual(result.steps[0].risk_bound_horizon, 1)
        self.assertIsNone(result.steps[0].risk_budget_violated)
        self.assertIn("candidate schedule count", result.steps[0].fallback_reason)


if __name__ == "__main__":
    unittest.main()

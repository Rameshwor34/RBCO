"""Structural controls and small, exact witnesses for the runner's task proxy."""

from dataclasses import replace
from itertools import product
import unittest

from rbco.allocations.types import CapabilityAllocation, CapabilityAllocationSchedule
from rbco.experiments.runner import problem_for_scenario
from rbco.reallocation.search import (
    schedule_reconfiguration_cost,
    schedule_task_utility,
    solve_reallocation,
)
from rbco.scenarios.generators import SCENARIO_FAMILIES, build_scenario


class TaskProxyTests(unittest.TestCase):
    def test_candidate_counts_and_utility(self):
        # Family -> (seed, dynamic schedule count, minimal fixed count)
        cases = {
            'chain': (0, 1, 1), 'fanout': (0, 1, 1), 'layered': (0, 1, 1),
            'mesh': (0, 9, 3), 'exposure': (0, 16, 4),
            'erdos-renyi': (1, 6, 2),
            'barabasi-albert': (0, 16, 4), 'watts-strogatz': (0, 16, 4),
            'stochastic-block': (0, 12, 3),
        }
        self.assertEqual(set(cases), set(SCENARIO_FAMILIES))
        for family, (seed, dynamic, fixed) in cases.items():
            with self.subTest(family=family):
                p = problem_for_scenario(build_scenario(family, seed))
                self.assertEqual(p.schedule_count, dynamic)
                self.assertEqual(len(p.static_candidates), fixed)
                schedules = list(product(*p.candidates))
                schedules.extend((a,) * p.graph.horizon for a in p.static_candidates)
                for allocations in schedules:
                    self.assertTrue(all(a.grants for a in allocations))
                    schedule = CapabilityAllocationSchedule(allocations)
                    self.assertEqual(schedule_task_utility(p, schedule), 1)

    def test_empty_grants_cannot_enter_either_candidate_space(self):
        p = problem_for_scenario(build_scenario('chain'))
        empty = CapabilityAllocation(frozenset())
        for t in range(p.graph.horizon):
            groups = list(p.candidates)
            groups[t] = (empty,)
            with self.assertRaisesRegex(ValueError, 'task grant requirement'):
                replace(p, candidates=tuple(groups))
        with self.assertRaisesRegex(ValueError, 'task grant requirement'):
            replace(p, static_candidates=(empty,))

    def test_empty_topology_is_not_a_zero_risk_solution(self):
        with self.assertRaisesRegex(ValueError, 'no active task grant'):
            problem_for_scenario(build_scenario('erdos-renyi', 0))

    def test_risk_separation_depends_on_footholds_not_just_cardinality(self):
        p = problem_for_scenario(build_scenario('erdos-renyi', 1))
        for owners, static_zero in [(('agent-0',), True),
                                    (('agent-0', 'agent-1'), False)]:
            with self.subTest(owners=owners):
                case = replace(p, initial_compromised_node_ids=frozenset(owners))
                rows = solve_reallocation(case, max_nodes=1).assessments
                fixed = [r for r in rows if len(set(r.schedule.allocations)) == 1]
                self.assertEqual(len(fixed), 2)
                self.assertEqual(min(r.upper_bound for r in rows), 0)
                if static_zero:
                    self.assertEqual(min(r.upper_bound for r in fixed), 0)
                else:
                    self.assertGreater(min(r.lower_bound for r in fixed), 0)
                    self.assertEqual({schedule_reconfiguration_cost(case, r.schedule)
                                      for r in rows if r.upper_bound == 0}, {3})
                    self.assertEqual({schedule_reconfiguration_cost(case, r.schedule)
                                      for r in fixed}, {1})

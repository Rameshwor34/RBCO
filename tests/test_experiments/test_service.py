from fractions import Fraction as F
from itertools import product
import unittest

from rbco.allocations.types import CapabilityAllocation, CapabilityAllocationSchedule
from rbco.experiments.service import Service, certificate, instance, path, tasks
from rbco.risk.exact import evaluate_fixed_tensor_risk_exact
from rbco.scenarios.generators import build_scenario


class ServiceTests(unittest.TestCase):
    def test_service_is_not_edge_coverage(self):
        service, edges, degree, _ = instance('erdos-renyi', 3, 0, 'random')
        self.assertEqual(degree, (0, 0, 0))
        self.assertEqual(service, tasks(3, 0))
        self.assertEqual(len(service.schedules()), 4)
        for invalid in [(), (None, 1), (-1, 1), (0,), (True, 1), (1, 2, 0)]:
            with self.assertRaises(ValueError):
                service.score(invalid)

    def test_optional_service_and_churn(self):
        s = Service(((1, 5, -1), (5, -1, 1)), 0)
        self.assertEqual(s.score((0, 0)), (F(3, 5), 0))
        self.assertEqual(s.score((1, 0)), (1, 4))
        with self.assertRaises(ValueError):
            s.score((2, 0))
        for n in (3, 4, 5):
            for seed in range(20):
                pairs = tasks(n, seed).schedules()
                self.assertEqual(len(pairs), (n - 1)**2)
                self.assertTrue(any(i == j for i, j in pairs))

    def test_grid_and_witness(self):
        for d, e in product((F(0), F(1, 2)), repeat=2):
            edges = {0: (F(1, 4), d), 1: (F(1, 4), e)}
            for g in [0, F(1, 2), 1, F(3, 2), 2]:
                value, (u, v) = certificate(edges, (0, 1), g)
                self.assertEqual(u + v, g)
                self.assertTrue(0 <= u <= 1 and 0 <= v <= 1)
                grid = [F(i, 8) for i in range(9)]
                self.assertEqual(value, max((F(1, 4)+d*x)*(F(1, 4)+e*y)
                                            for x, y in product(grid, repeat=2) if x+y <= g))

    def test_exact_engine_at_worst_witness(self):
        scenario = build_scenario('erdos-renyi', 1, nodes=3)

        _, edges, _, _ = instance('erdos-renyi', 3, 1, 'degree')
        for a, b in product(range(3), repeat=2):
            route = path(edges, 3, 0, (a, b))
            bound, deviations = certificate(edges, route, 1)
            delta = dict(zip(route, deviations))
            schedule = CapabilityAllocationSchedule(tuple(
                CapabilityAllocation({(f'agent-{i}', 'invoke')}) for i in (a, b)))
            tensor = {}
            for key in scenario.uncertainty.coordinates:
                i, j = map(int, key.edge_id.split('-')[1:] + ([3] if key.time_index else []))
                p, d = edges[i, j]
                tensor[key] = p + d * delta.get((i, j), 0)
            self.assertEqual(evaluate_fixed_tensor_risk_exact(
                scenario.graph, schedule, {'vault'}, tensor, {'agent-0'}), bound)


class ExposureTests(unittest.TestCase):
    def test_exposure_family_accepted_and_unknown_rejected(self):
        self.assertEqual(build_scenario('exposure', seed=0).family, 'exposure')
        with self.assertRaises(ValueError):
            instance('not-a-family', 3, 0, 'random')

    def test_exposure_forces_a_single_foothold_pair_for_seed(self):
        for seed in range(20):
            if seed % 2 != 0:
                continue
            service, edges, degree, foothold = instance('exposure', 4, seed, 'degree')
            self.assertEqual(service.start, foothold)
            schedules = service.schedules()
            self.assertEqual(len(schedules), 1)
            self.assertEqual(schedules[0][0], foothold)
            self.assertEqual(schedules[0][1], (foothold + 1) % 4)

    def test_exposure_other_seeds_keep_proxy_control(self):
        for seed in range(20):
            if seed % 2 == 0:
                continue
            service, _, degree, foothold = instance('exposure', 4, seed, 'degree')
            self.assertEqual(service, tasks(4, seed))
            schedules = service.schedules()
            self.assertTrue(any(a == b for a, b in schedules))

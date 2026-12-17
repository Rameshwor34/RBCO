import json
from pathlib import Path
import unittest
from fractions import Fraction as F
from rbco.experiments.service import instance, certificate, path
from rbco.experiments.service_study import METHODS, RHO, LAMBDA, TRIALS, run_cell, select


class StudyTests(unittest.TestCase):
    def test_plan(self):
        plan = json.loads((Path(__file__).parents[2]/'configs/confirmatory_plan.json').read_text(encoding='utf-8'))
        self.assertEqual(tuple(plan['methods']), METHODS)
        self.assertEqual((F(plan['rho']), F(plan['lambda']), plan['mc_trials']), (RHO, LAMBDA, TRIALS))
        self.assertGreater(plan['first_seed'], 2011)

    def test_enumeration_and_determinism(self):
        for seed in range(5):
            args = ('barabasi-albert', 3, 'degree', seed)
            cell = run_cell(*args)
            self.assertEqual(cell, run_cell(*args))
            data = instance(args[0], 3, seed, 'degree')
            service, edges, _, f = data
            self.assertEqual(len(cell['rows']), len(METHODS))
            for row in cell['rows']:
                if row['status'] == 'abstained':
                    self.assertEqual(row['method'], 'no-fallback')
                    continue
                service.score(row['pair'])
                self.assertTrue(0 <= row['hits'] <= TRIALS)
                if row['method'] == 'replan':
                    self.assertNotIn('risk', row)
                else:
                    self.assertLessEqual(row['nominal'], float(F(row['risk'])))
                    self.assertLessEqual(float(F(row['risk'])), row['stress'])
            for name in ('robust', 'fixed-robust'):
                chosen, fallback = select(data, name, seed)
                possibilities = []
                for pair in service.schedules():
                    if name == 'fixed-robust' and pair[0] != pair[1]:
                        continue
                    u, c = service.score(pair)
                    r, _ = certificate(edges, path(edges, 3, f, pair), 1)
                    possibilities.append((max(0, r-RHO), LAMBDA*c-u, r, pair))
                self.assertEqual((chosen, fallback), (min(possibilities)[-1], min(possibilities)[0]>0))

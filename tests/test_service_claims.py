"""Check results from raw fields rather than calling the policy or risk oracle."""
from fractions import Fraction as F
from itertools import product
import unittest
from scripts.service_run import load, METHODS
from scripts.service_analysis import analyze


class ClaimAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cells = load()

    def test_attainment_and_first_order_optimality(self):
        count = 0
        for cell in self.cells:
            n, f = cell['key'][1], cell['foothold']
            edges = {(i,j): (F(p), F(d)) for i,j,p,d in cell['edges']}
            for row in cell['rows']:
                if row['status'] == 'simulation_only':
                    self.assertNotIn('risk', row)
                    continue
                count += 1
                a, b = row['pair']
                v, w = edges[b, n]
                witness = tuple(map(F, row['witness']))
                self.assertTrue(all(0 <= x <= 1 for x in witness))
                self.assertLessEqual(sum(witness), 1)
                if b == f:
                    self.assertEqual(witness, (1,))
                    value = v+w
                elif a != f or (f,b) not in edges:
                    self.assertFalse(witness)
                    value = 0
                else:
                    p, d = edges[f,b]
                    x, y = witness
                    self.assertEqual(x+y, 1)
                    value = (p+d*x)*(v+w*y)
                    slope = d*(v+w*y)-w*(p+d*x)
                    # A tangent of this concave restriction majorizes the curve.
                    self.assertLessEqual(slope*(1-x), 0)
                    self.assertLessEqual(-slope*x, 0)
                self.assertEqual(F(row['risk']), value)
                self.assertEqual(row['feasible'], value <= F(1,5))
                self.assertGreater(cell['points'][0][a], 0)
                self.assertGreater(cell['points'][1][b], 0)
                u = (cell['points'][0][a]+cell['points'][1][b])/10
                c = 2*((cell['start']!=a)+(a!=b))
                self.assertEqual((row['utility'], row['churn']), (u,c))
                self.assertAlmostEqual(row['net'], (u-c/40)*row['feasible'])
        self.assertEqual(count, 12000)

    def test_descriptive_counters(self):
        varying = 0
        for cell in self.cells:
            scores = {x+y for x,y in product(*cell['points']) if min(x,y)>0}
            varying += len(scores)>1
        self.assertEqual(varying, 780)
        rows = dict(zip(METHODS, zip(*(c['rows'] for c in self.cells))))
        r = rows['robust']
        self.assertEqual(sum(F(x['risk'])==0 for x in r), 717)
        self.assertEqual(sum(len(set(x['pair']))>1 for x in r), 476)
        self.assertEqual(sum(x['stress']>.2 for x in r), 70)
        self.assertEqual(sum(x['pair']==y['pair'] for x,y in zip(r,rows['greedy'])), 733)
        self.assertEqual(sum(x['utility']<y['utility'] for x,y in zip(r,rows['nominal'])), 88)
        self.assertEqual([sum(x['hits'] for x in rows[m]) for m in ('robust','replan')], [1383,588])
        tests, _ = analyze(self.cells)
        primary = [t for t in tests if t['against']=='fixed-robust']
        self.assertEqual(sum(t['wins'] for t in primary),435)
        self.assertEqual(sum(t['delta']<.10 for t in primary),10)
        self.assertTrue(all(t['bounded_low']<=0<=t['bounded_high'] for t in primary))

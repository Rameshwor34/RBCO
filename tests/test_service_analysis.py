import unittest
from scripts.service_analysis import analyze, holm, paired, load


class AnalysisTests(unittest.TestCase):
    def test_all_zero_and_midrank(self):
        tied = paired([0]*50)
        self.assertEqual(tied['p'], 1)
        self.assertIsNone(tied['rank_biserial'])
        self.assertIsNone(tied['dz'])
        self.assertEqual(paired([.1]*5)['p'], 1/16)
        self.assertEqual(paired([-.1, .1, .3, 0])['rank_biserial'], .5)

    def test_holm_monotonicity(self):
        rows = [{'p': x} for x in (.9,.01,.012)]
        holm(rows)
        self.assertEqual([x['holm'] for x in rows], [.9,.03,.03])

    def test_full_design(self):
        cells = load()
        tests, strata = analyze(cells)
        self.assertEqual((len(tests), len(strata)), (96, 256))
        self.assertTrue(all(t['wins']+t['ties']+t['losses']==50 for t in tests))
        self.assertEqual(sum(t['holm']<=.05 for t in tests), 48)
        with self.assertRaises(ValueError):
            analyze(cells[:-1])

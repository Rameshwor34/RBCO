"""Guard the pre-freeze input denominator and distinguish structural failures."""

from collections import Counter
import unittest

from scripts.preflight_matrix import classify, pilot_bytes, preflight


class MatrixPreflightTests(unittest.TestCase):
    def test_storage_proposal_denominator(self):
        strata = preflight()
        self.assertEqual(len(strata), 10)
        total = Counter()
        for counts in strata.values():
            self.assertEqual(sum(counts.values()), 30)
            total.update(counts)
        self.assertEqual(total, dict(unsupported=142, choice=121, control=30, no_task=7))
        self.assertEqual(strata['erdos-renyi:6'], dict(choice=8, unsupported=22))

    def test_bad_parameters_are_not_resource_limits(self):
        with self.assertRaises(ValueError):
            classify('erdos-renyi', 1, 0)

    def test_pilot_validates_replays_and_measures_payloads(self):
        sizes = pilot_bytes()
        self.assertEqual(set(sizes), {'events.jsonl', 'manifest.json', 'results.csv',
                                      'certificate_jsonl'})
        self.assertTrue(all(value > 0 for value in sizes.values()))

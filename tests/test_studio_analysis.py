"""Contracts for the frozen-study browser, what-if ranking and limits/status taxonomy."""
import csv
import io
import json
from fractions import Fraction
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest import mock

from rbco_studio import insights
from rbco_studio.server import handler


class StudyWhatIf(unittest.TestCase):
    def test_whatif_ranks_frozen_cell_and_scores_match_csv(self):
        data = insights.whatif(0)
        self.assertEqual((data['cells'], data['rows']), (800, 12800))
        self.assertEqual(len(data['candidates']), 16)
        self.assertEqual(data['certified_count'] + data['simulation_only_count'], 16)
        chosen = next(c for c in data['candidates'] if c['chosen'])
        self.assertEqual(chosen['rank'], 1)
        self.assertTrue(chosen['certified'])
        self.assertEqual(data['chosen_index'], chosen['index'])
        self.assertEqual([c['rank'] for c in data['candidates']], list(range(1, 17)))
        self.assertTrue(all(c['binding'] or c['chosen'] for c in data['candidates']))
        self.assertTrue(all(c['binding'] in {
            'risk', 'task utility', 'reconfiguration cost', 'selection score',
            'risk not certified'} for c in data['candidates'] if not c['chosen']))
        replan = next(c for c in data['candidates'] if c['method'] == 'replan')
        self.assertFalse(replan['certified'])
        self.assertIsNone(replan['risk'])
        self.assertEqual(replan['binding'], 'risk not certified')
        # Independent recomputation from the stored selection fields.
        parsed = []
        for row in data['candidates']:
            risk = Fraction(row['risk']) if row['risk'] is not None else None
            utility = Fraction(str(row['utility']))
            churn = row['churn']
            violation = max(Fraction(0), risk - Fraction(1, 5)) if risk is not None else None
            penalty = Fraction(1, 40) * churn - utility if risk is not None else None
            parsed.append((risk, utility, churn, violation, penalty, row['pair'], row['method']))
        certified = [item for item in parsed if item[0] is not None]
        expected = min(certified, key=lambda item: (
            item[3], item[4], item[0], item[5], item[6]))
        self.assertEqual(expected[6], data['chosen_method'])
        expected_order = sorted(parsed, key=lambda item: (
            0 if item[0] is not None else 1,
            item[3] or Fraction(0), item[4] or Fraction(0),
            item[0] or Fraction(0), item[5], item[6]))
        self.assertEqual([item[6] for item in expected_order],
                         [c['method'] for c in sorted(data['candidates'], key=lambda c: c['rank'])])
        rows = list(csv.DictReader(io.StringIO(insights.whatif_csv(0))))
        self.assertEqual([int(row['rank']) for row in rows], list(range(1, 17)))
        by_method = {row['method']: row for row in rows}
        for candidate in data['candidates']:
            row = by_method[candidate['method']]
            self.assertEqual(int(row['rank']), candidate['rank'])
            self.assertEqual(row['certified'], str(candidate['certified']).lower())
            self.assertEqual(row['binding'], candidate['binding'] or '')
            self.assertEqual(row['evidence_class'], candidate['evidence_class'])
            self.assertEqual(row['risk_evidence_class'], candidate['risk_evidence_class'])
            self.assertEqual(row['utility_evidence_class'], candidate['utility_evidence_class'])
            self.assertEqual(row['violation_evidence_class'], candidate['violation_evidence_class'])
            self.assertEqual(row['penalty_evidence_class'], candidate['penalty_evidence_class'])
            if candidate['risk'] is not None:
                self.assertEqual(row['risk'], candidate['risk'])
                self.assertEqual(Fraction(row['violation']), Fraction(candidate['violation']))
                self.assertEqual(Fraction(row['penalty']), Fraction(candidate['penalty']))
                self.assertEqual(float(row['utility']), candidate['utility'])
                self.assertEqual(int(row['churn']), candidate['churn'])

    def test_whatif_rejects_bad_indices(self):
        for index in (-1, 800, 1.0, '0', True, None):
            with self.subTest(index=index):
                with self.assertRaises(ValueError):
                    insights.whatif(index)

    def test_study_cell_matches_whatif(self):
        cell = insights.study_cell(0)
        self.assertEqual(cell['key'], ['erdos-renyi', 3, 'random', 3000])
        self.assertEqual(len(cell['cell']['rows']), 16)
        self.assertEqual(cell['whatif']['chosen_method'], insights.whatif(0)['chosen_method'])
        self.assertEqual(cell['whatif']['candidates'][0]['rank'], 1)

    def test_study_rejects_tampered_cells(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            shutil.copytree(insights.SERVICE, root / 'reports' / 'service')
            with (root / 'reports/service/cells.jsonl.gz').open('ab') as handle:
                handle.write(b'tamper')
            with mock.patch.object(insights, 'ROOT', root), \
                    mock.patch.object(insights, 'SERVICE', root / 'reports' / 'service'):
                with self.assertRaisesRegex(ValueError, 'SHA256SUMS'):
                    insights.whatif(0)


class Routes(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), handler(Path(temp.name), 'test'))
        self.addCleanup(self.server.server_close)
        Thread(target=self.server.serve_forever, args=(.02,), daemon=True).start()
        self.addCleanup(self.server.shutdown)

    def call(self, url, expected=200):
        client = HTTPConnection(*self.server.server_address, timeout=30)
        try:
            client.request('GET', url)
            response = client.getresponse()
            body = response.read()
            self.assertEqual(response.status, expected, body[:300])
            return body
        finally:
            client.close()

    def test_study_metadata_and_browser_routes(self):
        study = json.loads(self.call('/studio/study'))
        self.assertEqual((study['cells'], study['rows']), (800, 12800))
        self.assertEqual(len(study['cell_keys']), 800)
        self.assertEqual(len(study['strata_rows']), 256)
        self.assertEqual(len(study['paired_rows']), 96)
        self.assertIn('F1-budget.svg', study['assets'])
        whatif = json.loads(self.call('/studio/whatif?index=0'))
        self.assertEqual(whatif['chosen_method'], insights.whatif(0)['chosen_method'])
        cell = json.loads(self.call('/studio/study/cell/0'))
        self.assertEqual(cell['key'], ['erdos-renyi', 3, 'random', 3000])
        self.assertEqual(len(cell['cell']['rows']), 16)
        self.assertEqual(cell['whatif']['chosen_index'], whatif['chosen_index'])
        self.assertIn('out of range', json.loads(self.call('/studio/study/cell/9999', 404))['error'])
        asset = self.call('/studio/study/assets/F1-budget.svg')
        self.assertTrue(asset.startswith(b'<svg'))
        self.assertIn('error', json.loads(self.call('/studio/study/assets/../manifest.json', 404)))

    def test_whatif_csv_order_and_scores(self):
        whatif = json.loads(self.call('/studio/whatif?index=0'))
        rows = list(csv.DictReader(io.StringIO(self.call('/studio/whatif.csv?index=0').decode())))
        self.assertEqual([int(row['rank']) for row in rows], list(range(1, 17)))
        by_method = {row['method']: row for row in rows}
        for candidate in whatif['candidates']:
            row = by_method[candidate['method']]
            self.assertEqual(int(row['rank']), candidate['rank'])
            self.assertEqual(row['certified'], str(candidate['certified']).lower())
            self.assertEqual(row['binding'], candidate['binding'] or '')
            self.assertEqual(row['evidence_class'], candidate['evidence_class'])
            self.assertEqual(row['risk_evidence_class'], candidate['risk_evidence_class'])
            self.assertEqual(row['utility_evidence_class'], candidate['utility_evidence_class'])
            self.assertEqual(row['violation_evidence_class'], candidate['violation_evidence_class'])
            self.assertEqual(row['penalty_evidence_class'], candidate['penalty_evidence_class'])
            if candidate['risk'] is not None:
                self.assertEqual(row['risk'], candidate['risk'])
                self.assertEqual(Fraction(row['violation']), Fraction(candidate['violation']))
                self.assertEqual(Fraction(row['penalty']), Fraction(candidate['penalty']))

    def test_limits_status_labels(self):
        limits = json.loads(self.call('/studio/limits'))
        statuses = {row['status']: row['meaning'] for row in limits['statuses']}
        for status in ('exact_optimum', 'epsilon_optimal', 'resource_limit',
                       'refused', 'infeasible', 'unknown'):
            self.assertIn(status, statuses)
            self.assertTrue(statuses[status])


if __name__ == '__main__':
    unittest.main()
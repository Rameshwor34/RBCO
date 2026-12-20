"""Exposure workload archive contract (R1)."""
from pathlib import Path
import unittest

from scripts.service_run import load, EXPOSURE_OUT, EXPOSURE_PLAN, EXPOSURE_FREEZE


class ExposureArchiveTests(unittest.TestCase):
    def setUp(self):
        self.cells = load(out=EXPOSURE_OUT, plan=EXPOSURE_PLAN, freeze=EXPOSURE_FREEZE)

    def test_archive_has_declared_cells_and_rows(self):
        methods = [row['method'] for row in self.cells[0]['rows']]
        self.assertEqual(len(self.cells), 100)
        self.assertEqual(sum(len(cell['rows']) for cell in self.cells), 1600)
        self.assertEqual(len(methods), 16)

    def test_freeze_and_keys_match_manifest(self):
        import json

        manifest = json.loads((EXPOSURE_OUT / 'manifest.json').read_text(encoding='utf-8'))
        self.assertEqual(manifest['freeze'], EXPOSURE_FREEZE)
        self.assertEqual(manifest['cells'], len(self.cells))
        self.assertEqual(manifest['rows'], 1600)
        for key, cell in zip([(c['key'][0], c['key'][1], c['key'][2], c['key'][3]) for c in self.cells], self.cells):
            self.assertEqual(list(cell['key']), list(key))

    def test_distribution_sums_to_all_cells(self):
        distribution = {'feasible': 0, 'infeasible': 0, 'uncertified': 0}
        for cell in self.cells:
            certified_feasible = any(
                row.get('status') == 'exact' and row.get('feasible') is True
                for row in cell['rows']
            )
            any_certificate = any(row.get('status') == 'exact' for row in cell['rows'])
            if certified_feasible:
                distribution['feasible'] += 1
            elif any_certificate:
                distribution['infeasible'] += 1
            else:
                distribution['uncertified'] += 1
        self.assertEqual(sum(distribution.values()), len(self.cells))

"""Contracts for studio certificates, calibration, limits and the study view."""
from copy import deepcopy
from fractions import Fraction
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import random
import shutil
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest import mock

from rbco.reallocation.search import DEFAULT_MAX_SCHEDULES
from rbco.risk import (DEFAULT_MAX_BNB_COORDINATES, DEFAULT_MAX_BNB_NODES,
                       DEFAULT_MAX_EXACT_COORDINATES, build_robust_risk_polynomial)
from rbco_studio import calibration, certify, engine, insights
from rbco_studio.server import handler
from rbco_studio.templates import PRESETS

TINY = dict(name='Tiny', seed=1, steps=3, budget=50, policy='Open grants',
            nodes=[dict(name='Entry', type='agent', initial=True, x=0, y=0, z=0),
                   dict(name='Tool', type='tool', initial=False, x=0, y=0, z=0),
                   dict(name='Helper', type='agent', initial=False, x=0, y=0, z=0),
                   dict(name='Vault', type='vault', initial=False, x=0, y=0, z=0)],
            edges=[[0, 1, .3], [1, 3, .2], [0, 2, .25], [2, 3, .15]])


def request(scenario, horizon, radius=.5, gamma=2, cal=None):
    return dict(scenario=scenario, horizon=horizon, radius=radius, gamma=gamma, calibration=cal)


def preset2_with_edge(probability=.05):
    edges = list(PRESETS[2]['edges']) + [[3, 4, probability]]
    return dict(PRESETS[2], edges=edges)


class ReductionIdentity(unittest.TestCase):
    """The reduced polynomial is the unreduced one restricted to kept coordinates."""

    def polynomials(self, cfg, horizon):
        grants = engine.select_grants(cfg)
        out = []
        for reduce in (True, False):
            seq, sched, prot, unc, init, keep = certify.build_problem(
                cfg, grants, horizon, .5, 16, reduce=reduce)
            out.append((build_robust_risk_polynomial(seq, sched, prot, unc, init), keep))
        return out

    def test_values_agree_at_random_rational_deviations(self):
        cases = [(TINY, 3), (dict(TINY, edges=[[0, 1, .3], [1, 3, .2], [3, 2, .4], [2, 1, .1]]), 3),
                 (dict(TINY, edges=[[0, 1, .9], [1, 2, .5], [2, 3, .5], [0, 3, .05]]), 3)]
        rng = random.Random(7)
        for cfg, horizon in cases:
            (small, keep), (full, _) = self.polynomials(cfg, horizon)
            self.assertLessEqual(len(small.coordinates), len(full.coordinates))
            for _ in range(25):
                d = {c: Fraction(rng.randint(0, 8), 8) for c in full.coordinates}
                self.assertEqual(small.evaluate_deviations({c: d[c] for c in small.coordinates}),
                                 full.evaluate_deviations(d))

    def test_robust_maxima_agree_inside_the_branch_and_bound_cap(self):
        cfg = dict(TINY, edges=[[0, 1, .3], [1, 3, .2], [0, 2, .25], [2, 3, .15]])
        reduced = certify.certify(request(cfg, 2, gamma=1))
        with mock.patch.object(certify, 'relevant_coordinates',
                               lambda c, g, h: [(i, t) for t in range(h) for i in sorted(g)]):
            unreduced = certify.certify(request(cfg, 2, gamma=1))
        self.assertGreater(unreduced['coordinates'], reduced['coordinates'])
        tol = Fraction(reduced['tolerance']['exact'])
        lo = [Fraction(r['lower']['exact']) for r in (reduced, unreduced)]
        hi = [Fraction(r['upper']['exact']) for r in (reduced, unreduced)]
        self.assertLessEqual(max(lo), min(hi))
        self.assertLessEqual(abs(lo[0] - lo[1]), tol)


class Certificates(unittest.TestCase):
    def test_preset_certifies_with_four_passing_audits(self):
        result = certify.certify(request(PRESETS[0], 3))
        self.assertEqual(result['evidence'], 'exact-certificate')
        self.assertEqual([a['verdict'] for a in result['audits']], ['pass'] * 4)
        lower, upper = Fraction(result['lower']['exact']), Fraction(result['upper']['exact'])
        self.assertLessEqual(Fraction(result['nominal']['exact']), lower)
        self.assertLessEqual(upper - lower, certify.TOLERANCE)
        self.assertLessEqual(sum(Fraction(w['d']['exact']) for w in result['witness']), 2)
        self.assertEqual(len(result['polynomial_sha256']), 64)

    def test_refuses_above_the_exact_cap_without_substitution(self):
        result = certify.certify(request(PRESETS[0], 5))
        self.assertGreater(result['coordinates'], DEFAULT_MAX_EXACT_COORDINATES)
        self.assertEqual((result['status'], result['evidence']), ('refused', 'none'))
        self.assertIn(str(DEFAULT_MAX_EXACT_COORDINATES), result['reason'])
        for key in ('lower', 'upper', 'nominal', 'witness'):
            self.assertNotIn(key, result)

    def test_unreachable_vault_is_exactly_zero(self):
        result = certify.certify(request(PRESETS[0], 2))
        self.assertEqual(result['coordinates'], 0)
        self.assertEqual(result['upper']['exact'], '0/1')

    def test_root_bound_above_bnb_cap_is_not_called_a_certificate(self):
        result = certify.certify(request(PRESETS[2], 5))
        self.assertGreater(result['coordinates'], DEFAULT_MAX_BNB_COORDINATES)
        self.assertEqual(result['evidence'], 'analytical-bound')
        self.assertIn('known_defect', result['audits'][3])

    def test_calibrated_links_use_the_dataset_interval(self):
        row = calibration.table()['rows'][14]
        result = certify.certify(request(PRESETS[2], 3, cal=row['id']))
        self.assertEqual(result['calibration']['p_hat'], row['p_hat'])
        uncal = certify.certify(request(PRESETS[2], 3))
        self.assertNotEqual(result['nominal'], uncal['nominal'])

    def test_rejects_malformed_requests(self):
        good = request(PRESETS[0], 3)
        for change in [dict(horizon=0), dict(horizon=7), dict(radius=-1), dict(gamma=True),
                       dict(calibration='agentdojo-99'), dict(extra=1)]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                certify.certify({**good, **change})


class Calibration(unittest.TestCase):
    def test_reference_intervals(self):
        self.assertEqual(calibration.clopper_pearson(5, 10), (0.187086, 0.812914))
        self.assertEqual(calibration.clopper_pearson(0, 10)[0], 0.0)
        self.assertEqual(calibration.clopper_pearson(10, 10)[1], 1.0)

    def test_every_row_reproduces_its_published_rate(self):
        rows = calibration.table()['rows']
        self.assertEqual(len(rows), 28)
        for row in rows:
            self.assertEqual(row['status'], 'accepted', row)
            self.assertEqual(f"{100 * row['k'] / 629:.2f}", f"{row['shown_asr']:.2f}")
            self.assertLessEqual(row['p_lower'], row['p_hat'])
            self.assertLessEqual(row['p_hat'], row['p_upper'])

    def test_recover_refuses_ambiguous_or_impossible_rates(self):
        self.assertIsNone(calibration.recover(50.0, n=3))
        self.assertEqual(calibration.recover(47.69), 300)


class Views(unittest.TestCase):
    def test_limits_are_the_code_constants(self):
        values = {row['source']: row['value'] for row in insights.limits()['limits']}
        self.assertEqual(values['rbco.risk.DEFAULT_MAX_EXACT_COORDINATES'], DEFAULT_MAX_EXACT_COORDINATES)
        self.assertEqual(values['rbco.risk.DEFAULT_MAX_BNB_COORDINATES'], DEFAULT_MAX_BNB_COORDINATES)
        self.assertEqual(values['rbco.risk.DEFAULT_MAX_BNB_NODES'], DEFAULT_MAX_BNB_NODES)
        self.assertEqual(values['rbco.reallocation.search.DEFAULT_MAX_SCHEDULES'], DEFAULT_MAX_SCHEDULES)
        self.assertEqual(values['rbco_studio.engine.TRIALS'], engine.TRIALS)
        statuses = {row['status'] for row in insights.limits()['statuses']}
        self.assertTrue({'infeasible', 'resource_limit', 'unknown', 'refused'} <= statuses)

    def test_study_matches_manifest_and_published_summary(self):
        view = insights.study()
        self.assertEqual((view['manifest']['rows'], view['strata'], view['paired_tests']), (12800, 256, 96))
        methods = {m['method']: m for m in view['methods']}
        self.assertEqual(methods['static']['met'], 550)
        self.assertAlmostEqual(methods['static']['risk'], 0.163662, places=5)
        self.assertIsNone(methods['replan']['risk'])
        self.assertIsNone(methods['replan']['Y'])

    def test_study_refuses_tampered_artifacts(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            shutil.copytree(insights.SERVICE, root / 'reports' / 'service')
            (root / 'reports/service/strata.csv').write_text('family\n', encoding='utf-8')
            with mock.patch.object(insights, 'ROOT', root), \
                    mock.patch.object(insights, 'SERVICE', root / 'reports' / 'service'):
                with self.assertRaisesRegex(ValueError, 'SHA256SUMS'):
                    insights.study()


class Routes(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), handler(Path(temp.name), 'test'))
        self.addCleanup(self.server.server_close)
        Thread(target=self.server.serve_forever, args=(.02,), daemon=True).start()
        self.addCleanup(self.server.shutdown)
        self.token = self.call('/studio/bootstrap')['token']

    def call(self, url, data=None, expected=200, token=None):
        client = HTTPConnection(*self.server.server_address, timeout=30)
        try:
            if data is None:
                client.request('GET', url)
            else:
                client.request('POST', url, json.dumps(data), {
                    'Content-Type': 'application/json', 'X-Studio-Token': token or self.token})
            response = client.getresponse()
            body = response.read()
            self.assertEqual(response.status, expected, body[:300])
            return json.loads(body)
        finally:
            client.close()

    def test_views_and_certificate_endpoint(self):
        self.assertEqual(len(self.call('/studio/limits')['limits']), 9)
        self.assertEqual(self.call('/studio/study')['manifest']['cells'], 800)
        self.assertEqual(len(self.call('/studio/calibration')['rows']), 28)
        body = request(deepcopy(PRESETS[0]), 3)
        self.call('/studio/certificate', body, 403, 'bad')
        self.call('/studio/certificate', dict(body, horizon=9), 400)
        result = self.call('/studio/certificate', body)
        self.assertEqual(result['evidence'], 'exact-certificate')

    def test_certificate_panel_certifies_at_eight_coordinates(self):
        result = self.call('/studio/certificate/panel', request(preset2_with_edge(), 5))
        self.assertTrue(result['certificate'])
        self.assertEqual(result['panel'], 'certificate')
        self.assertEqual(result['status'], 'certificate')
        self.assertEqual(result['evidence'], 'exact-certificate')
        self.assertEqual(result['coordinates'], 8)
        self.assertEqual([a['verdict'] for a in result['audits']], ['pass'] * 4)
        self.assertLessEqual(Fraction(result['upper']['exact']),
                             Fraction(result['lower']['exact']) + Fraction(result['tolerance']['exact']))

    def test_certificate_panel_refuses_nine_with_bnb_cap(self):
        result = self.call('/studio/certificate/panel', request(PRESETS[2], 5))
        self.assertEqual(result['coordinates'], 9)
        self.assertFalse(result['certificate'])
        self.assertEqual(result['status'], 'refused')
        self.assertEqual(result['panel'], 'bound-only')
        self.assertEqual(result['evidence'], 'analytical-bound')
        self.assertIn(str(DEFAULT_MAX_BNB_COORDINATES), result['reason'])
        self.assertIn('branch-and-bound', result['reason'])
        self.assertNotIn('estimate', result)

    def test_certificate_panel_refuses_above_exact_cap(self):
        result = self.call('/studio/certificate/panel', request(PRESETS[0], 4))
        self.assertFalse(result['certificate'])
        self.assertEqual(result['status'], 'refused')
        self.assertEqual(result['panel'], 'refused')
        self.assertIn(str(DEFAULT_MAX_EXACT_COORDINATES), result['reason'])
        self.assertIn('exact-evaluator', result['reason'])

    def test_certificate_panel_allows_exact_certificate_above_bnb_cap(self):
        result = self.call('/studio/certificate/panel', request(PRESETS[1], 5))
        self.assertTrue(result['certificate'])
        self.assertEqual(result['status'], 'certificate')
        self.assertEqual(result['evidence'], 'exact-certificate')
        self.assertGreater(result['coordinates'], DEFAULT_MAX_BNB_COORDINATES)

    def test_certificate_panel_rejects_malformed(self):
        self.call('/studio/certificate/panel', dict(request(PRESETS[0], 9)), 400)


if __name__ == '__main__':
    unittest.main()

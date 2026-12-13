"""End-to-end studio contracts independent of the frozen service benchmark."""
from copy import deepcopy
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from rbco_studio.engine import Archive, POLICIES, TRIALS, simulate, validate
from rbco_studio.server import ASSETS, handler
from rbco_studio.templates import PRESETS


class TestSimulation(unittest.TestCase):
    def test_paired_policies_are_replayable_and_retain_incoming_grants(self):
        for config in PRESETS:
            outcomes = {}
            for policy in POLICIES:
                cfg = dict(config, policy=policy, budget=1)
                run = simulate(cfg, 'test')
                self.assertEqual(run, simulate(cfg, 'test'))
                self.assertEqual(run['evidence'], 'simulation_estimate')
                self.assertEqual({b for _, b, _ in cfg['edges']},
                                 {cfg['edges'][i][1] for i in run['grants']})
                hits = [f['hits'] for f in run['frames']]
                self.assertEqual(sorted(hits), hits)
                outcomes[policy] = hits[-1]
            self.assertLessEqual(outcomes['Minimum grants'], outcomes['Budget-aware'])
            self.assertLessEqual(outcomes['Budget-aware'], outcomes['Open grants'])

    def test_no_same_step_cascade_in_either_engine(self):
        cfg = dict(PRESETS[0], edges=[[0, 1, 1], [1, 9, 1]], steps=2)
        frames = simulate(cfg, 'test')['frames']
        self.assertEqual([f['compromised'] for f in frames], [[0], [0, 1], [0, 1, 9]])
        self.assertEqual([f['hits'] for f in frames], [0, 0, TRIALS])

    def test_rejects_invalid_or_unbounded_inputs(self):
        cfg = deepcopy(PRESETS[0])
        for change in [dict(seed=True), dict(steps=49), dict(budget=0), dict(edges=[]),
                       dict(nodes=cfg['nodes'] * 3), dict(policy='other'), dict(name='<tag>'),
                       dict(edges=[[1, 9, float('nan')]]), dict(edges=[[0, 9, 1]] * 2)]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate({**cfg, **change})
        cfg['nodes'][9]['initial'] = True
        with self.assertRaisesRegex(ValueError, 'clean'):
            validate(cfg)

    def test_bounded_integrity_checked_archive(self):
        with TemporaryDirectory() as folder:
            store = Archive(folder)
            for seed in range(102):
                store.save(dict(seed=seed))
            self.assertEqual(len(store.paths()), 100)
            path = store.paths()[0]
            path.write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError, 'integrity'):
                store.read(path.stem)
            with self.assertRaises(ValueError):
                store.read('../outside')


class TestStudioHTTP(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), handler(self.root, 'test'))
        self.addCleanup(self.server.server_close)
        Thread(target=self.server.serve_forever, args=(.02,), daemon=True).start()
        self.addCleanup(self.server.shutdown)
        self.token = self.call('/studio/bootstrap')['token']

    def call(self, url, data=None, expected=200, token=None):
        client = HTTPConnection(*self.server.server_address, timeout=5)
        try:
            if data is None:
                client.request('GET', url)
            else:
                client.request('POST', url, json.dumps(data), {
                    'Content-Type': 'application/json', 'X-Studio-Token': token or self.token})
            response = client.getresponse()
            body = response.read()
            self.assertEqual(response.status, expected, body[:200])
            return json.loads(body) if 'json' in response.getheader('Content-Type') else body
        finally:
            client.close()

    def test_routes_and_saved_runs(self):
        for path in [*ASSETS, '/', '/classic']:
            self.assertTrue(self.call(path))
        self.assertEqual(self.call('/api/health')['status'], 'ok')
        self.call('/studio/run', PRESETS[0], 403, 'bad')
        self.call('/studio/run', {}, 400)
        self.call('/studio/run', 'x' * 17000, 400)
        self.assertEqual(self.call('/studio/history'), [])
        result = self.call('/studio/run', PRESETS[0])
        key = self.call('/studio/history')[0]['id']
        self.assertEqual(self.call('/studio/runs/' + key), result)
        self.call('/studio/runs/bad', expected=404)

    def test_controller_replays_validated_logs_only(self):
        self.call('/studio/control', dict(family='invalid', seed=0, budget=10), 400)
        run = self.call('/studio/control', dict(family='chain', seed=7, budget=10))
        self.assertEqual(len(run['frames']), 5)
        decision = run['frames'][1]['event']
        self.assertEqual(decision['risk_budget'], '1/10')
        self.assertEqual(decision['risk_evidence_class'], 'analytical_bound')
        url = '/studio/control/' + run['id']
        self.assertEqual(self.call(url), run)
        (self.root / run['id'] / 'events.jsonl').write_text('{}')
        self.call(url, expected=422)

"""Pinned deployment inputs and health endpoint contract."""

import json
from pathlib import Path
import unittest

from rbco.command_center import RunStore, handle


ROOT = Path(__file__).resolve().parents[1]


class TestContainerDeployment(unittest.TestCase):
    def test_hosted_docker_receipt_is_consistent(self):
        self.check_receipt('docker.json', {'chain', 'mesh'})

    def test_hosted_studio_receipt_is_consistent(self):
        receipt = self.check_receipt('studio-docker.json', {'chain', 'mesh', 'studio'})
        self.assertIn('camera, editor, launch, playback, comparison, history and controller passed',
                      receipt['browser'])
        self.assertEqual(receipt['versions'], '3.12.10 2.5.5 10001 10001')

    def check_receipt(self, filename, screenshots):
        # Historical evidence integrity, not a replacement for running Docker.
        data = json.loads((ROOT / 'reports/verification' / filename).read_bytes())
        run, receipt = data['run'], data['receipt']
        self.assertEqual(run['conclusion'], 'success')
        self.assertEqual(run['head_sha'], receipt['revision'])
        self.assertEqual(data['artifact']['name'], 'docker-verification-'+run['head_sha'])
        self.assertRegex(data['artifact']['digest'], r'^sha256:[0-9a-f]{64}$')
        self.assertNotEqual(receipt['first']['id'], receipt['second']['id'])
        self.assertEqual(receipt['first']['image'], receipt['second']['image'])
        self.assertRegex(receipt['first']['image'], r'^sha256:[0-9a-f]{64}$')
        for phase in ('first', 'second'):
            self.assertEqual(receipt[phase]['checks'], dict.fromkeys(
                ('drop_all', 'health', 'loopback', 'no_new_privileges',
                 'read_only', 'results_volume', 'user'), True))
        for kind in ('traces', 'screenshots'):
            self.assertEqual(set(receipt[kind]), screenshots if kind == 'screenshots' else {'chain', 'mesh'})
            for value in receipt[kind].values():
                self.assertRegex(value, r'^[0-9a-f]{64}$')
        self.assertIn('8 panels, two trajectories, forward and rewind; errors: []', receipt['browser'])
        return receipt

    def test_runtime_and_build_inputs_are_version_pinned(self):
        dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")

        self.assertIn("FROM python:3.12.10-slim", dockerfile)
        self.assertIn('"numpy==2.5.5"', dockerfile)
        self.assertIn('"setuptools==75.8.0"', dockerfile)
        self.assertIn('"rbco", "serve", "--results", "/results"', dockerfile)

    def test_compose_keeps_host_port_local_and_probes_the_api(self):
        compose = (ROOT / "compose.yaml").read_text(encoding="utf-8")

        self.assertIn('"127.0.0.1:8765:8765"', compose)
        self.assertIn("/api/health", compose)
        self.assertIn("rbco-results:/results", compose)

    def test_health_route_is_available_for_container_probe(self):
        status, payload = handle(RunStore(ROOT), "GET", "/api/health")

        self.assertEqual(status, 200)
        self.assertEqual(payload["status"], "ok")


class TestRuntimeInspection(unittest.TestCase):
    def test_requires_health_isolation_and_persistence(self):
        from copy import deepcopy
        from scripts.check_deployment import check_runtime
        container = {
            'State': {'Health': {'Status': 'healthy'}},
            'Config': {'User': '10001:10001'},
            'HostConfig': {'ReadonlyRootfs': True, 'CapDrop': ['ALL'],
                           'SecurityOpt': ['no-new-privileges:true']},
            'NetworkSettings': {'Ports': {'8765/tcp': [{'HostIp': '127.0.0.1', 'HostPort': '8765'}]}},
            'Mounts': [{'Destination': '/results', 'RW': True, 'Type': 'volume'}],
        }
        self.assertTrue(all(check_runtime(container).values()))
        for part, field, value, label in [
            ('State', 'Health', {'Status': 'unhealthy'}, 'health'),
            ('Config', 'User', '0', 'user'),
            ('HostConfig', 'ReadonlyRootfs', False, 'read_only'),
            ('HostConfig', 'CapDrop', None, 'drop_all'),
            ('HostConfig', 'SecurityOpt', [], 'no_new_privileges'),
            ('NetworkSettings', 'Ports', {'8765/tcp': [{'HostIp':'0.0.0.0','HostPort':'8765'}]}, 'loopback'),
            ('Mounts', 0, {'Destination': '/results', 'RW': False}, 'results_volume'),
        ]:
            with self.subTest(label=label):
                bad = deepcopy(container)
                bad[part][field] = value
                with self.assertRaisesRegex(RuntimeError, label):
                    check_runtime(bad)


if __name__ == "__main__":
    unittest.main()

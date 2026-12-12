"""Pinned deployment inputs and health endpoint contract."""

from pathlib import Path
import unittest

from rbco.command_center import RunStore, handle


ROOT = Path(__file__).resolve().parents[1]


class TestContainerDeployment(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()

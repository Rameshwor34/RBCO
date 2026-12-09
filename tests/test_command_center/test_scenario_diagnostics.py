"""The scenario diagnostics route: counts, flags, and error paths."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from rbco.command_center import RunStore, handle
from rbco.graphs.diagnostics import summarize_temporal_graph
from rbco.scenarios import build_scenario


class TestScenarioDiagnosticsRoute(unittest.TestCase):
    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.store = RunStore(Path(self._temporary.name))

    def tearDown(self):
        self._temporary.cleanup()

    def test_the_route_returns_the_diagnostics(self):
        expected = summarize_temporal_graph(build_scenario("chain", seed=0).graph)
        status, payload = handle(
            self.store,
            "GET",
            "/api/scenarios/chain/diagnostics?seed=0",
        )

        self.assertEqual(status, 200)
        self.assertEqual(payload["family"], "chain")
        self.assertEqual(payload["seed"], 0)
        self.assertEqual(payload["diagnostics"], expected.as_dict())
        self.assertEqual(
            payload["diagnostics"]["coordinate_count"],
            expected.coordinate_count,
        )

    def test_parameters_are_passed_to_the_generator(self):
        expected = summarize_temporal_graph(
            build_scenario("fanout", seed=3, width=2).graph
        )
        status, payload = handle(
            self.store,
            "GET",
            "/api/scenarios/fanout/diagnostics?seed=3&width=2",
        )

        self.assertEqual(status, 200)
        self.assertEqual(payload["diagnostics"], expected.as_dict())

    def test_an_unknown_family_is_a_404(self):
        status, payload = handle(
            self.store,
            "GET",
            "/api/scenarios/torus/diagnostics?seed=0",
        )

        self.assertEqual(status, 404)
        self.assertIn("Unknown scenario family", payload["error"])

    def test_a_non_integer_seed_is_a_400(self):
        status, payload = handle(
            self.store,
            "GET",
            "/api/scenarios/chain/diagnostics?seed=half",
        )

        self.assertEqual(status, 400)
        self.assertIn("seed", payload["error"])

    def test_an_unknown_action_is_a_404(self):
        status, _ = handle(
            self.store,
            "GET",
            "/api/scenarios/chain/unknown?seed=0",
        )

        self.assertEqual(status, 404)

    def test_the_plain_scenario_route_still_answers(self):
        status, payload = handle(
            self.store,
            "GET",
            "/api/scenarios/chain?seed=0",
        )

        self.assertEqual(status, 200)
        self.assertIn("nodes", payload)


if __name__ == "__main__":
    unittest.main()

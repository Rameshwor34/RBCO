"""The JSON API: routing, stored-run discovery, and safe identifiers.

Every fixture drives the router directly, so no socket is opened and the
status codes are read as data. The run used by the fixtures is written by
the real experiment runner into a temporary directory.
"""

from __future__ import annotations

from fractions import Fraction
import json
from pathlib import Path
import tempfile
import unittest

from rbco.command_center import RunStore, fixtures_query, handle, serve
from rbco.experiments import GridConfig, execute


class CommandCenterTest(unittest.TestCase):

    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.root = Path(self._temporary.name) / "results"
        self.summary = execute(
            GridConfig(
                families=("chain",),
                seeds=(0,),
                family_parameters={"chain": {"length": 2}},
                absolute_tolerance=Fraction(1, 64),
            ),
            self.root / "run-a",
        )
        self.store = RunStore(self.root)

    def tearDown(self):
        self._temporary.cleanup()

    def get(self, target):
        return handle(self.store, "GET", target)


class TestDiscovery(CommandCenterTest):

    def test_a_stored_run_is_discovered(self):
        self.assertEqual(self.store.run_ids(), ("run-a",))

    def test_the_run_list_names_the_configuration_and_commit(self):
        status, payload = self.get("/api/runs")

        self.assertEqual(status, 200)
        self.assertEqual(len(payload["runs"]), 1)

        row = payload["runs"][0]
        self.assertEqual(row["run_id"], "run-a")
        self.assertEqual(row["families"], ["chain"])
        self.assertEqual(row["seeds"], [0])
        self.assertEqual(row["cell_count"], 1)
        self.assertEqual(
            row["commit"],
            self.summary.manifest["commit"],
        )

    def test_a_directory_without_a_manifest_is_not_a_run(self):
        (self.root / "not-a-run").mkdir()
        (self.root / "not-a-run" / "results.csv").write_text("", encoding="utf-8")

        self.assertEqual(self.store.run_ids(), ("run-a",))

        with self.assertRaises(FileNotFoundError):
            RunStore(self.root / "absent")


class TestRoutes(CommandCenterTest):

    def test_health(self):
        status, payload = self.get("/api/health")

        self.assertEqual(status, 200)
        self.assertEqual(payload, {"status": "ok", "runs": 1})

    def test_manifest_route(self):
        status, payload = self.get("/api/runs/run-a")

        self.assertEqual(status, 200)
        self.assertEqual(payload["run_id"], "run-a")
        self.assertEqual(payload["manifest"]["cell_count"], 1)

    def test_results_route_returns_five_method_rows(self):
        status, payload = self.get("/api/runs/run-a/results")

        self.assertEqual(status, 200)
        self.assertEqual(len(payload["rows"]), 5)
        self.assertEqual(
            [row["method"] for row in payload["rows"]],
            ["static", "greedy", "random", "risk-agnostic", "robust-certified"],
        )
        self.assertIn("upper_bound", payload["rows"][0])

    def test_summary_route_returns_intervals(self):
        status, payload = self.get("/api/runs/run-a/summary")

        self.assertEqual(status, 200)
        self.assertEqual(payload["run_id"], "run-a")
        self.assertEqual(len(payload["methods"]), 5)
        entry = payload["methods"][0]
        self.assertEqual(entry["method"], "static")
        self.assertLessEqual(entry["lower"], entry["mean"])
        self.assertGreaterEqual(entry["upper"], entry["mean"])

    def test_the_payload_is_json_serialisable(self):
        for target in (
            "/api/health",
            "/api/runs",
            "/api/runs/run-a",
            "/api/runs/run-a/results",
            "/api/runs/run-a/summary",
        ):
            with self.subTest(target=target):
                status, payload = self.get(target)
                self.assertEqual(status, 200)
                json.dumps(payload)

    def test_a_trailing_slash_is_ignored(self):
        self.assertEqual(self.get("/api/runs/")[0], 200)

    def test_a_query_string_does_not_change_the_route(self):
        self.assertEqual(
            self.get("/api/runs?kind=all")[0],
            200,
        )
        self.assertEqual(fixtures_query({"seed": ["3"]}, "seed"), "3")
        self.assertIsNone(fixtures_query({}, "seed"))


class TestErrors(CommandCenterTest):

    def test_an_unknown_path_is_a_404(self):
        status, payload = self.get("/api/nope")

        self.assertEqual(status, 404)
        self.assertIn("No route", payload["error"])

    def test_an_unknown_run_is_a_404(self):
        status, payload = self.get("/api/runs/absent")

        self.assertEqual(status, 404)
        self.assertIn("Unknown run", payload["error"])

    def test_a_path_traversal_cannot_escape_the_root(self):
        for target in (
            "/api/runs/../run-a",
            "/api/runs/..%2Frun-a/results",
        ):
            with self.subTest(target=target):
                status, _ = self.get(target)
                self.assertEqual(status, 404)

    def test_a_non_get_method_is_a_405(self):
        status, payload = handle(self.store, "POST", "/api/runs")

        self.assertEqual(status, 405)
        self.assertIn("GET", payload["error"])


class TestServerWrapper(unittest.TestCase):

    def test_a_non_loopback_host_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "run").mkdir()
            store = RunStore(directory)

            with self.assertRaises(ValueError):
                serve(store, host="0.0.0.0")

    def test_a_bad_port_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            store = RunStore(directory)

            with self.assertRaises(ValueError):
                serve(store, port=0)

    def test_bad_argument_types_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            store = RunStore(directory)

            with self.assertRaises(TypeError):
                handle({}, "GET", "/api/health")

            with self.assertRaises(TypeError):
                handle(store, 1, "/api/health")


if __name__ == "__main__":
    unittest.main()

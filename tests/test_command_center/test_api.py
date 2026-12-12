"""The JSON API: routing, stored-run discovery, and safe identifiers.

Every fixture drives the router directly, so no socket is opened and the
status codes are read as data. The run used by the fixtures is written by
the real experiment runner into a temporary directory.
"""

from __future__ import annotations

import csv
from fractions import Fraction
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from rbco.command_center import RunStore, fixtures_query, handle, serve
from rbco.experiments import GridConfig, RESULTS_NAME, execute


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

    def test_results_route_returns_seven_registered_method_rows(self):
        status, payload = self.get("/api/runs/run-a/results")

        self.assertEqual(status, 200)
        self.assertEqual(len(payload["rows"]), 7)
        self.assertEqual(
            [row["method"] for row in payload["rows"]],
            [
                "static",
                "centrality-hardening",
                "greedy",
                "sample-average-cvar",
                "static-robust",
                "risk-agnostic",
                "robust-certified",
            ],
        )
        self.assertIn("upper_bound", payload["rows"][0])

    def test_summary_route_returns_intervals(self):
        status, payload = self.get("/api/runs/run-a/summary")

        self.assertEqual(status, 200)
        self.assertEqual(payload["run_id"], "run-a")
        self.assertEqual(len(payload["methods"]), 7)
        entry = payload["methods"][0]
        self.assertEqual(entry["method"], "static")
        self.assertLessEqual(entry["lower"], entry["mean"])
        self.assertGreaterEqual(entry["upper"], entry["mean"])

    def test_report_route_returns_markdown(self):
        status, payload = self.get("/api/runs/run-a/report")

        self.assertEqual(status, 200)
        self.assertEqual(payload["content_type"], "text/markdown; charset=utf-8")
        self.assertTrue(payload["text"].startswith("# Run report: run-a"))

    def test_validation_route_returns_a_clean_result(self):
        status, payload = self.get("/api/runs/run-a/validation")

        self.assertEqual(status, 200)
        self.assertTrue(payload["valid"])
        self.assertEqual(payload["manifest_cells"], 1)
        self.assertEqual(payload["result_rows"], 7)
        self.assertEqual(payload["issues"], [])

    def test_validation_route_names_the_row_in_a_doctored_results_file(self):
        results_path = self.root / "run-a" / RESULTS_NAME
        with results_path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            fieldnames = reader.fieldnames
            rows = list(reader)

        rows[0]["upper_bound"] = "2/1"
        with results_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

        status, payload = self.get("/api/runs/run-a/validation")

        self.assertEqual(status, 200)
        self.assertFalse(payload["valid"])
        self.assertTrue(
            any(
                issue["source"] == "results"
                and issue["row"] == 1
                and issue["field"] == "upper_bound"
                for issue in payload["issues"]
            )
        )

    def test_the_payload_is_json_serialisable(self):
        for target in (
            "/api/health",
            "/api/runs",
            "/api/runs/run-a",
            "/api/runs/run-a/results",
            "/api/runs/run-a/summary",
            "/api/runs/run-a/report",
            "/api/runs/run-a/validation",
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
        for target in (
            "/api/runs/absent",
            "/api/runs/absent/report",
            "/api/runs/absent/validation",
        ):
            with self.subTest(target=target):
                status, payload = self.get(target)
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

    def test_remote_bind_requires_and_accepts_explicit_opt_in(self):
        class FakeServer:
            def __init__(self, address, handler):
                self.address = address
                self.handler = handler

        with tempfile.TemporaryDirectory() as directory:
            store = RunStore(directory)
            with patch("http.server.ThreadingHTTPServer", FakeServer):
                server = serve(store, host="0.0.0.0", allow_remote=True)

        self.assertEqual(server.address, ("0.0.0.0", 8765))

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

"""Comparison over shared cells only, and its two front ends."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from rbco.command_center import RunStore, handle
from rbco.command_center.api import compare_runs
from rbco.experiments import execute, GridConfig
from rbco.experiments.statistics import summarize_methods


class TestCommonCellComparison(unittest.TestCase):
    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.root = Path(self._temporary.name) / "results"
        execute(GridConfig(families=("chain",), seeds=(0, 1)), self.root / "wide")
        execute(GridConfig(families=("chain",), seeds=(0,)), self.root / "narrow")
        self.store = RunStore(self.root)

    def tearDown(self):
        self._temporary.cleanup()

    def _expected_means(self, run_id):
        rows = self.store.results(run_id)
        shared = set(row["cell_fingerprint"] for row in self.store.results("wide"))
        shared &= set(row["cell_fingerprint"] for row in self.store.results("narrow"))
        used = [row for row in rows if row["cell_fingerprint"] in shared]
        return {str(entry["method"]): float(entry["mean"]) for entry in summarize_methods(used)}

    def test_the_restricted_means_come_from_shared_cells_only(self):
        payload = compare_runs(self.store, ["wide", "narrow"], True)

        self.assertTrue(payload["only_common_cells"])
        self.assertEqual(payload["common_cells"], 1)

        for summary in payload["runs"]:
            self.assertEqual(summary["cells_used"], 1)

        wide = [item for item in payload["runs"] if item["run_id"] == "wide"][0]
        self.assertLess(wide["rows_used"], wide["rows"])

        for entry in payload["methods"]:
            for run_id in ("wide", "narrow"):
                self.assertAlmostEqual(
                    entry["mean_upper_bound"][run_id],
                    self._expected_means(run_id)[entry["method"]],
                )

    def test_the_default_is_unchanged(self):
        payload = compare_runs(self.store, ["wide", "narrow"])

        self.assertFalse(payload["only_common_cells"])

        for summary in payload["runs"]:
            self.assertEqual(summary["rows_used"], summary["rows"])

    def test_a_non_bool_flag_is_rejected(self):
        with self.assertRaises(TypeError):
            compare_runs(self.store, ["wide", "narrow"], "yes")

    def test_the_route_accepts_the_flag(self):
        status, payload = handle(
            self.store,
            "GET",
            "/api/compare?runs=wide,narrow&common=1",
        )

        self.assertEqual(status, 200)
        self.assertTrue(payload["only_common_cells"])
        self.assertEqual(payload["runs"][0]["cells_used"], 1)

    def test_the_route_rejects_a_bad_flag(self):
        status, payload = handle(
            self.store,
            "GET",
            "/api/compare?runs=wide,narrow&common=2",
        )

        self.assertEqual(status, 400)
        self.assertIn("common", payload["error"])

    def test_the_command_prints_the_restriction(self):
        completed = subprocess.run(
            [
                sys.executable,
                "-m",
                "rbco",
                "compare",
                "--root",
                str(self.root),
                "--runs",
                "wide,narrow",
                "--common-only",
            ],
            capture_output=True,
            text=True,
            timeout=300,
        )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("restricted to common cells yes", completed.stdout)
        self.assertIn("cells used 1", completed.stdout)


if __name__ == "__main__":
    unittest.main()

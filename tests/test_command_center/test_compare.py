"""The cross-run comparison route: alignment, and the error paths.

The fixture drives the router directly, so no socket is opened and the status
codes are read as data. The two runs used by the fixtures are written by the
real experiment runner into a temporary directory.
"""

from __future__ import annotations

from fractions import Fraction
from pathlib import Path
import tempfile
import unittest

from rbco.command_center import RunStore, handle
from rbco.experiments import execute, GridConfig


class TestCompareRoutes(unittest.TestCase):

    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.root = Path(self._temporary.name) / "results"
        execute(
            GridConfig(
                families=("chain",),
                seeds=(0,),
                family_parameters={"chain": {"length": 2}},
                absolute_tolerance=Fraction(1, 64),
            ),
            self.root / "run-a",
        )
        execute(
            GridConfig(
                families=("chain",),
                seeds=(1,),
                family_parameters={"chain": {"length": 2}},
                absolute_tolerance=Fraction(1, 64),
            ),
            self.root / "run-b",
        )
        self.store = RunStore(self.root)

    def tearDown(self):
        self._temporary.cleanup()

    def test_two_runs_are_aligned_by_method(self):
        status, payload = handle(
            self.store, "GET", "/api/compare?runs=run-a,run-b"
        )

        self.assertEqual(status, 200)
        self.assertEqual(len(payload["runs"]), 2)
        self.assertIsInstance(payload["common_cells"], int)

        methods = payload["methods"]
        names = [row["method"] for row in methods]
        self.assertEqual(len(names), 5)

        expected = {
            "static",
            "greedy",
            "random",
            "risk-agnostic",
            "robust-certified",
        }
        self.assertEqual(set(names), expected)

        for row in methods:
            self.assertIn("mean_upper_bound", row)
            self.assertIsInstance(row["mean_upper_bound"], dict)
            for run_id in ("run-a", "run-b"):
                self.assertIn(run_id, row["mean_upper_bound"])

    def test_fewer_than_two_runs_is_a_400(self):
        for text in ("", "run-a"):
            status = handle(
                self.store, "GET", f"/api/compare?runs={text}"
            )[0]

            self.assertEqual(status, 400)

    def test_a_repeated_name_is_a_400(self):
        status = handle(
            self.store, "GET", "/api/compare?runs=run-a,run-a"
        )[0]

        self.assertEqual(status, 400)

    def test_the_repeated_name_error_message_says_itself(self):
        _, payload = handle(
            self.store, "GET", "/api/compare?runs=run-a,run-a"
        )

        self.assertIn("itself", payload["error"])

    def test_an_unknown_run_name_is_a_404(self):
        status, payload = handle(
            self.store, "GET", "/api/compare?runs=run-a,run-x"
        )

        self.assertEqual(status, 404)
        self.assertTrue(payload["error"].startswith("Unknown run"))

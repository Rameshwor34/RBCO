"""The results route pages the stored rows."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from rbco.command_center import RunStore, handle
from rbco.experiments import execute, GridConfig


class TestResultsPaging(unittest.TestCase):
    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        root = Path(self._temporary.name)
        execute(GridConfig(families=("chain",), seeds=(0,)), root / "run")
        self.store = RunStore(root)

    def tearDown(self):
        self._temporary.cleanup()

    def test_without_paging_every_row_is_returned(self):
        status, payload = handle(self.store, "GET", "/api/runs/run/results")

        self.assertEqual(status, 200)
        self.assertEqual(payload["total"], 5)
        self.assertEqual(len(payload["rows"]), 5)
        self.assertIsNone(payload["limit"])
        self.assertEqual(payload["offset"], 0)

    def test_a_limit_returns_at_most_that_many_rows(self):
        status, payload = handle(
            self.store, "GET", "/api/runs/run/results?limit=2"
        )

        self.assertEqual(status, 200)
        self.assertEqual(payload["total"], 5)
        self.assertEqual(payload["limit"], 2)
        self.assertEqual(len(payload["rows"]), 2)

    def test_an_offset_moves_the_window(self):
        _, first = handle(self.store, "GET", "/api/runs/run/results?limit=2")
        _, second = handle(
            self.store,
            "GET",
            "/api/runs/run/results?limit=2&offset=2",
        )

        self.assertEqual(second["offset"], 2)
        self.assertEqual(len(second["rows"]), 2)
        self.assertNotEqual(first["rows"], second["rows"])

    def test_an_offset_past_the_end_returns_no_rows(self):
        status, payload = handle(
            self.store, "GET", "/api/runs/run/results?offset=99"
        )

        self.assertEqual(status, 200)
        self.assertEqual(payload["total"], 5)
        self.assertEqual(payload["rows"], [])

    def test_a_negative_value_is_a_400(self):
        for name in ("limit", "offset"):
            status = handle(
                self.store,
                "GET",
                f"/api/runs/run/results?{name}=-1",
            )[0]

            self.assertEqual(status, 400)

    def test_a_non_integer_value_is_a_400(self):
        status, payload = handle(
            self.store, "GET", "/api/runs/run/results?limit=half"
        )

        self.assertEqual(status, 400)
        self.assertIn("limit", payload["error"])

    def test_an_unknown_run_is_still_a_404(self):
        status = handle(
            self.store, "GET", "/api/runs/absent/results?limit=2"
        )[0]

        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()

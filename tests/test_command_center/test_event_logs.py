"""The API exposes only controller traces that pass event-log validation."""

import json
from math import isfinite
from pathlib import Path
import tempfile
import unittest

from rbco.command_center import RunStore, handle
from rbco.experiments.runner import problem_for_scenario
from rbco.reallocation import run_receding_horizon, write_event_log
from rbco.scenarios import chain_scenario


class TestStoredEventLogRoutes(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.event_id = "controller-demo"
        self.path = self.root / self.event_id / "events.jsonl"
        problem = problem_for_scenario(chain_scenario(length=2))
        result = run_receding_horizon(problem, seed=5)
        write_event_log(
            self.path,
            problem,
            result,
            metadata={
                "family": "chain",
                "seed": 4,
                "source_commit": "a" * 40,
                "config_sha256": "b" * 64,
            },
        )
        self.store = RunStore(self.root)

    def tearDown(self):
        self.temporary.cleanup()

    def test_list_and_detail_routes_return_validated_stored_events(self):
        status, listing = handle(self.store, "GET", "/api/event-logs")
        self.assertEqual(status, 200)
        self.assertEqual(listing["event_logs"][0]["event_id"], self.event_id)
        self.assertEqual(listing["event_logs"][0]["steps"], 2)

        status, detail = handle(
            self.store,
            "GET",
            f"/api/event-logs/{self.event_id}",
        )
        self.assertEqual(status, 200)
        self.assertEqual(len(detail["header"]["graph"]), 3)
        self.assertEqual(len(detail["events"]), 2)
        self.assertEqual(detail["events"][0]["risk_evidence_class"], "analytical_bound")

    def test_unknown_and_corrupt_logs_are_reported(self):
        status, payload = handle(self.store, "GET", "/api/event-logs/missing")
        self.assertEqual(status, 404)
        self.assertIn("Unknown", payload["error"])

        rows = self.path.read_text(encoding="utf-8").splitlines()
        row = json.loads(rows[1])
        row["compromised_after"] = []
        rows[1] = json.dumps(row)
        self.path.write_text("\n".join(rows) + "\n", encoding="utf-8")
        status, payload = handle(
            self.store,
            "GET",
            f"/api/event-logs/{self.event_id}",
        )
        self.assertEqual(status, 422)
        self.assertIn("checksum", payload["error"])

    def test_projection_route_returns_backend_projected_finite_points(self):
        status, payload = handle(
            self.store,
            "GET",
            f"/api/event-logs/{self.event_id}/projection?step=1&width=640&height=360",
        )

        expected = {
            node["node_id"]
            for snapshot in self.store.event_log(self.event_id)["header"]["graph"]
            for node in snapshot["nodes"]
        }
        self.assertEqual(status, 200)
        self.assertEqual(payload["projection"], "golden-angle-perspective-v1")
        self.assertEqual({point["node_id"] for point in payload["points"]}, expected)
        for point in payload["points"]:
            with self.subTest(node=point["node_id"]):
                self.assertTrue(all(isfinite(point[key]) for key in ("x", "y", "z")))
        self.assertTrue(all(0 <= point["x"] <= 640 for point in payload["points"]))
        self.assertTrue(all(0 <= point["y"] <= 360 for point in payload["points"]))

    def test_projection_rejects_a_step_outside_the_stored_horizon(self):
        status, payload = handle(
            self.store,
            "GET",
            f"/api/event-logs/{self.event_id}/projection?step=2",
        )

        self.assertEqual(status, 400)
        self.assertIn("horizon", payload["error"])


if __name__ == "__main__":
    unittest.main()

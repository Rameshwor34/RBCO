"""Stored controller events retain backend state and bind their bytes."""

import json
from fractions import Fraction
from pathlib import Path
import tempfile
import unittest

from rbco.experiments.runner import problem_for_scenario
from rbco.reallocation.controller import run_receding_horizon
from rbco.reallocation.events import read_event_log, write_event_log
from rbco.scenarios import chain_scenario, mesh_scenario


class TestReallocationEventLog(unittest.TestCase):
    def setUp(self):
        self.problem = problem_for_scenario(mesh_scenario(agents=3, horizon=2))
        self.result = run_receding_horizon(self.problem, seed=17)
        self.temporary = tempfile.TemporaryDirectory()
        self.path = Path(self.temporary.name) / "events.jsonl"

    def tearDown(self):
        self.temporary.cleanup()

    def test_round_trip_keeps_graph_outcomes_allocation_and_risk(self):
        written = write_event_log(
            self.path,
            self.problem,
            self.result,
            metadata={"family": "mesh", "seed": 0, "source_commit": "abc"},
        )
        loaded = read_event_log(self.path)

        self.assertEqual(written, loaded)
        self.assertEqual(len(loaded.events), self.problem.graph.horizon)
        self.assertEqual(loaded.header["run_metadata"]["family"], "mesh")
        self.assertEqual(loaded.header["risk_evidence_class"], "analytical_bound")
        self.assertEqual(
            set(loaded.events[0]["edge_outcomes"]),
            {
                edge.edge_id
                for edge in self.problem.graph.transition_snapshots[0].propagation_edges
            },
        )
        self.assertEqual(
            loaded.events[0]["grants"],
            [list(grant) for grant in sorted(self.result.steps[0].allocation.grants)],
        )

    def test_critical_task_fallback_is_stored_and_reloaded(self):
        problem = problem_for_scenario(chain_scenario(length=2))
        result = run_receding_horizon(problem, risk_budget=Fraction(0), seed=0)
        write_event_log(self.path, problem, result)
        loaded = read_event_log(self.path)
        self.assertTrue(loaded.events[0]["critical_task_fallback"])
        self.assertEqual(
            loaded.events[0]["critical_task"],
            [list(grant) for grant in sorted(problem.task_grant_options[0])],
        )

    def test_corrupt_json_and_changed_event_are_rejected(self):
        write_event_log(self.path, self.problem, self.result)
        original = self.path.read_text(encoding="utf-8").splitlines()

        corrupt = json.loads(original[1])
        corrupt["controller_status"] = "tampered"
        original[1] = json.dumps(corrupt)
        self.path.write_text("\n".join(original) + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "checksum"):
            read_event_log(self.path)

        self.path.write_text("{bad json}\n{}\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "JSON"):
            read_event_log(self.path)

    def test_missing_file_is_reported(self):
        with self.assertRaises(FileNotFoundError):
            read_event_log(self.path)


if __name__ == "__main__":
    unittest.main()

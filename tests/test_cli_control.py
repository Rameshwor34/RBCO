"""A controller command binds its stored trajectory to its inputs."""

import subprocess
import sys
import tempfile
from pathlib import Path
import unittest

from rbco.reallocation import read_event_log


def run_cli(*arguments: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "rbco", *arguments],
        capture_output=True,
        text=True,
        timeout=180,
    )


class TestControlCommand(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.out = Path(self.temporary.name) / "controller"

    def tearDown(self):
        self.temporary.cleanup()

    def test_writes_a_provenance_bound_log_that_trace_can_read(self):
        control = run_cli(
            "control",
            "--family", "chain",
            "--seed", "3",
            "--risk-budget", "1/2",
            "--out", str(self.out),
        )
        self.assertEqual(control.returncode, 0, control.stderr)
        event_path = self.out / "events.jsonl"
        self.assertTrue(event_path.is_file())
        event_log = read_event_log(event_path)
        self.assertEqual(event_log.header["run_metadata"]["family"], "chain")
        self.assertEqual(len(event_log.header["run_metadata"]["config_sha256"]), 64)
        self.assertTrue(event_log.header["run_metadata"]["source_commit"])
        self.assertIn("steps=4", control.stdout)

        trace = run_cli("trace", "--file", str(event_path))
        self.assertEqual(trace.returncode, 0, trace.stderr)
        self.assertIn("step=0", trace.stdout)
        self.assertIn("risk=", trace.stdout)

    def test_rejects_out_of_range_budget_and_unknown_family(self):
        bad_budget = run_cli(
            "control", "--risk-budget", "2", "--out", str(self.out)
        )
        self.assertEqual(bad_budget.returncode, 2)
        self.assertIn("ERROR", bad_budget.stderr)

        bad_family = run_cli(
            "control", "--family", "no-such-family", "--out", str(self.out)
        )
        self.assertEqual(bad_family.returncode, 2)


if __name__ == "__main__":
    unittest.main()

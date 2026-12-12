"""The trace command prints only a verified stored event timeline."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from rbco.experiments.runner import problem_for_scenario
from rbco.reallocation.controller import run_receding_horizon
from rbco.reallocation.events import write_event_log
from rbco.scenarios import chain_scenario


def run_cli(*arguments: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "rbco", *arguments],
        capture_output=True,
        text=True,
        timeout=120,
    )


class TestTraceCommand(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.path = self.root / "trace.jsonl"
        problem = problem_for_scenario(chain_scenario(length=2))
        result = run_receding_horizon(problem, seed=9)
        write_event_log(
            self.path,
            problem,
            result,
            metadata={"family": "chain", "seed": 0},
        )

    def tearDown(self):
        self.temporary.cleanup()

    def test_prints_one_verified_line_per_step_with_grants_and_risk(self):
        completed = run_cli("trace", "--file", str(self.path))

        self.assertEqual(completed.returncode, 0, completed.stderr)
        lines = completed.stdout.splitlines()
        self.assertEqual(len(lines), 3)
        self.assertIn("trajectory family=chain seed=0 steps=2", lines[0])
        self.assertIn("grants=[", lines[1])
        self.assertIn("risk=", lines[1])
        self.assertIn("evidence=analytical_bound", lines[1])

    def test_missing_or_corrupt_file_exits_two(self):
        missing = run_cli("trace", "--file", str(self.root / "missing.jsonl"))
        self.assertEqual(missing.returncode, 2)
        self.assertIn("ERROR", missing.stderr)

        self.path.write_text("{bad json}\n{}\n", encoding="utf-8")
        corrupt = run_cli("trace", "--file", str(self.path))
        self.assertEqual(corrupt.returncode, 2)
        self.assertIn("ERROR", corrupt.stderr)


if __name__ == "__main__":
    unittest.main()

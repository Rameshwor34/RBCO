"""EB-39: the attacker choice reaches the run, its rows and its manifest.

The point of the milestone is not a parsed flag. Each test below reads a
real run: the manifest must name the strategy and the chosen set, the
chosen set must be the one the risk evaluation used, and a replay must
rebuild the same numbers.
"""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from rbco.experiments import (
    MANIFEST_NAME,
    RESULTS_NAME,
    GridConfig,
    execute,
    read_results,
)


def run_cli(*arguments: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "rbco", *arguments],
        capture_output=True,
        text=True,
        timeout=300,
    )


def manifest(directory: Path) -> dict:
    return json.loads((directory / MANIFEST_NAME).read_text(encoding="utf-8"))


class TestCentralityFoothold(unittest.TestCase):
    """One chain run with ``--attacker centrality``, read back three ways."""

    @classmethod
    def setUpClass(cls):
        cls._temporary = tempfile.TemporaryDirectory()
        cls.out = Path(cls._temporary.name) / "centrality"
        cls.completed = run_cli(
            "run",
            "--families",
            "chain",
            "--seeds",
            "0",
            "--attacker",
            "centrality",
            "--out",
            str(cls.out),
        )

    @classmethod
    def tearDownClass(cls):
        cls._temporary.cleanup()

    def test_the_command_prints_the_choice(self):
        self.assertEqual(self.completed.returncode, 0, self.completed.stderr)
        self.assertIn("attacker centrality size=1 seed=0", self.completed.stdout)
        self.assertIn("strategy=centrality", self.completed.stdout)
        self.assertIn("nodes=agent-1", self.completed.stdout)

    def test_the_manifest_records_the_strategy_and_the_chosen_set(self):
        payload = manifest(self.out)

        self.assertEqual(payload["config"]["attacker"], "centrality")
        self.assertEqual(payload["config"]["attacker_size"], 1)
        self.assertEqual(payload["cells"][0]["attacker"], "centrality")

        self.assertEqual(len(payload["footholds"]), 1)
        record = next(iter(payload["footholds"].values()))

        self.assertEqual(record["strategy"], "centrality")
        self.assertEqual(record["node_ids"], ["agent-1"])
        self.assertEqual(record["candidates_checked"], 4)
        self.assertEqual(len(record["risk"]), 2)
        self.assertGreater(record["risk"][0], 0)

        self.assertEqual(len(read_results(self.out / RESULTS_NAME)), 5)

    def test_replay_and_validation_reproduce_the_run(self):
        replayed = run_cli("replay", "--run", str(self.out))
        self.assertEqual(replayed.returncode, 0, replayed.stderr)
        self.assertIn("matches", replayed.stdout)

        validated = run_cli("validate", "--run", str(self.out))
        self.assertEqual(validated.returncode, 0, validated.stderr)


class TestAttackerDefaultsAndErrors(unittest.TestCase):

    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.root = Path(self._temporary.name)

    def tearDown(self):
        self._temporary.cleanup()

    def test_the_default_keeps_the_generator_set_and_no_extra_keys(self):
        out = self.root / "default"
        completed = run_cli("run", "--families", "chain", "--out", str(out))

        self.assertEqual(completed.returncode, 0, completed.stderr)
        payload = manifest(out)

        self.assertNotIn("attacker", payload["config"])
        self.assertNotIn("attacker", payload["cells"][0])
        self.assertNotIn("footholds", payload)
        self.assertNotIn("attacker ", completed.stdout)

    def test_an_unknown_attacker_is_a_usage_error(self):
        out = self.root / "unknown"
        completed = run_cli(
            "run",
            "--families",
            "chain",
            "--attacker",
            "teleport",
            "--out",
            str(out),
        )

        self.assertEqual(completed.returncode, 2)
        self.assertIn("invalid choice", completed.stderr)
        self.assertFalse(out.exists())

    def test_a_random_choice_of_two_survives_a_resumed_run(self):
        out = self.root / "random"
        arguments = (
            "run",
            "--families",
            "chain",
            "--attacker",
            "random",
            "--attacker-size",
            "2",
            "--attacker-seed",
            "5",
            "--out",
            str(out),
        )

        first = run_cli(*arguments)
        self.assertEqual(first.returncode, 0, first.stderr)

        stored = manifest(out)
        record = next(iter(stored["footholds"].values()))
        self.assertEqual(record["strategy"], "random")
        self.assertEqual(len(record["node_ids"]), 2)
        self.assertEqual(record["node_ids"], sorted(record["node_ids"]))
        self.assertEqual(stored["config"]["attacker_seed"], 5)
        self.assertEqual(stored["cells"][0]["attacker_size"], 2)

        again = run_cli(*arguments)
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertIn("run=0 skipped=1", again.stdout)

        # The resumed manifest still names the set the skipped cell used.
        self.assertEqual(manifest(out)["footholds"], stored["footholds"])


class TestTheFootholdChangesTheNumbers(unittest.TestCase):
    """The chosen set must reach the risk evaluation, not only the file.

    On a two-wide fanout the generator starts at ``agent-0``. Seed 0 of the
    random strategy starts at ``tool-0`` instead, which stores a different
    value for the sampling baseline. That difference is the evidence that
    the flag is not decorative.
    """

    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.root = Path(self._temporary.name)

    def tearDown(self):
        self._temporary.cleanup()

    def _run(self, name: str, **attacker) -> dict[str, str]:
        directory = self.root / name
        execute(
            GridConfig(
                families=("fanout",),
                seeds=(0,),
                family_parameters={"fanout": {"width": 2}},
                **attacker,
            ),
            directory,
        )
        return {
            row["method"]: row["upper_bound"]
            for row in read_results(directory / RESULTS_NAME)
        }

    def test_a_different_initial_set_moves_a_stored_bound(self):
        plain = self._run("plain")
        chosen = self._run("chosen", attacker="random", attacker_seed=0)

        self.assertNotEqual(plain["random"], chosen["random"])
        self.assertGreater(len(plain["random"]), 0)

        payload = manifest(self.root / "chosen")
        record = next(iter(payload["footholds"].values()))
        self.assertEqual(record["node_ids"], ["tool-0"])


if __name__ == "__main__":
    unittest.main()

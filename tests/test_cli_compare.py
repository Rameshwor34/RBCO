"""The compare command aligns stored runs by method."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from rbco.experiments import GridConfig, execute


def run_cli(*arguments: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "rbco", *arguments],
        capture_output=True,
        text=True,
        timeout=300,
    )


class TestCompareCommand(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._temporary = tempfile.TemporaryDirectory()
        cls.root = Path(cls._temporary.name)

        execute(GridConfig(families=("chain",), seeds=(0,)), cls.root / "one")
        execute(
            GridConfig(families=("chain",), seeds=(0, 1)),
            cls.root / "two",
        )

    @classmethod
    def tearDownClass(cls):
        cls._temporary.cleanup()

    def test_two_runs_print_aligned_method_rows(self):
        completed = run_cli(
            "compare",
            "--root",
            str(self.root),
            "--runs",
            "one,two",
        )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("common cells 1", completed.stdout)
        self.assertIn("run one commit", completed.stdout)
        self.assertIn("run two commit", completed.stdout)

        lines = [line for line in completed.stdout.splitlines() if line.strip()]
        header = [line for line in lines if line.startswith("method")][0]
        self.assertIn("method", header)
        self.assertIn("one", header)
        self.assertIn("two", header)

        proposed = [
            line for line in lines if line.split()[0] == "robust-certified"
        ]
        self.assertEqual(len(proposed), 1)
        self.assertEqual(len(proposed[0].split()), 3)
        self.assertNotIn("-", proposed[0].split()[1:])

    def test_one_run_name_is_a_usage_error(self):
        completed = run_cli(
            "compare",
            "--root",
            str(self.root),
            "--runs",
            "one",
        )

        self.assertEqual(completed.returncode, 2)
        self.assertIn("at least two run names", completed.stderr)

    def test_a_duplicate_run_name_is_rejected(self):
        completed = run_cli(
            "compare",
            "--root",
            str(self.root),
            "--runs",
            "one,one",
        )

        self.assertEqual(completed.returncode, 2)
        self.assertTrue(completed.stderr.startswith("ERROR "))

    def test_an_unknown_run_is_rejected(self):
        completed = run_cli(
            "compare",
            "--root",
            str(self.root),
            "--runs",
            "one,absent",
        )

        self.assertEqual(completed.returncode, 2)
        self.assertIn("Unknown run", completed.stderr)

    def test_a_missing_results_root_is_an_error(self):
        completed = run_cli(
            "compare",
            "--root",
            str(self.root / "absent"),
            "--runs",
            "one,two",
        )

        self.assertEqual(completed.returncode, 2)
        self.assertTrue(completed.stderr.startswith("ERROR "))


if __name__ == "__main__":
    unittest.main()

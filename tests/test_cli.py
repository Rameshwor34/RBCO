"""The installed command: help, info and a real grid.

Everything here runs the module as a subprocess, because the point of the
milestone is the entry point, not a Python function that happens to parse
arguments. A test that calls ``main`` directly would pass even if
``python -m rbco`` were broken.
"""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from rbco.experiments import MANIFEST_NAME, RESULTS_NAME, read_results


def run_cli(*arguments: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "rbco", *arguments],
        capture_output=True,
        text=True,
        timeout=300,
    )


class TestInformation(unittest.TestCase):

    def test_help_lists_every_command(self):
        completed = run_cli("--help")

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("info", completed.stdout)
        self.assertIn("run", completed.stdout)

    def test_version_prints_the_package_version(self):
        from rbco import __version__

        completed = run_cli("--version")

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn(__version__, completed.stdout)

    def test_info_json_reports_the_backend_and_commit(self):
        completed = run_cli("info", "--json")

        self.assertEqual(completed.returncode, 0, completed.stderr)
        report = json.loads(completed.stdout)

        self.assertIn("package_version", report)
        self.assertIn("commit", report)
        self.assertEqual(report["runtime_dependencies"], ["numpy"])
        self.assertTrue(report["numeric_backend"].startswith("numpy "))

    def test_info_without_json_prints_key_and_value_lines(self):
        completed = run_cli("info")

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("Package version", completed.stdout)
        self.assertIn("Numeric backend", completed.stdout)

    def test_no_command_prints_help_and_exits_two(self):
        completed = run_cli()

        self.assertEqual(completed.returncode, 2)
        self.assertIn("usage", completed.stdout.lower())

    def test_an_unknown_command_exits_two(self):
        completed = run_cli("frobnicate")

        self.assertEqual(completed.returncode, 2)
        self.assertIn("invalid choice", completed.stderr)


class TestRunCommand(unittest.TestCase):

    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.out = Path(self._temporary.name) / "run"

    def tearDown(self):
        self._temporary.cleanup()

    def test_a_grid_is_run_and_reported(self):
        completed = run_cli(
            "run",
            "--families",
            "chain",
            "--seeds",
            "0",
            "--out",
            str(self.out),
        )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("cells total=1 run=1 skipped=0", completed.stdout)

        rows = read_results(self.out / RESULTS_NAME)
        self.assertEqual(len(rows), 5)
        self.assertTrue((self.out / MANIFEST_NAME).is_file())

        again = run_cli(
            "run",
            "--families",
            "chain",
            "--seeds",
            "0",
            "--out",
            str(self.out),
        )

        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertIn("run=0 skipped=1", again.stdout)
        self.assertEqual(len(read_results(self.out / RESULTS_NAME)), 5)

    def test_an_unknown_family_exits_two_with_one_error_line(self):
        completed = run_cli(
            "run",
            "--families",
            "torus",
            "--out",
            str(self.out),
        )

        self.assertEqual(completed.returncode, 2)
        lines = [line for line in completed.stderr.splitlines() if line]
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith("ERROR "))

    def test_a_bad_tolerance_is_a_usage_error(self):
        completed = run_cli(
            "run",
            "--tolerance",
            "nonsense",
            "--out",
            str(self.out),
        )

        self.assertEqual(completed.returncode, 2)
        self.assertIn("Not a fraction", completed.stderr)


if __name__ == "__main__":
    unittest.main()

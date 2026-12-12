"""The installed command: help, info and a real grid.

Everything here runs the module as a subprocess, because the point of the
milestone is the entry point, not a Python function that happens to parse
arguments. A test that calls ``main`` directly would pass even if
``python -m rbco`` were broken.
"""

from __future__ import annotations

import hashlib
import json
from fractions import Fraction
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from rbco.experiments import (
    GridConfig,
    MANIFEST_NAME,
    RESULTS_NAME,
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


class TestInformation(unittest.TestCase):

    def test_help_lists_every_command(self):
        from rbco.cli import COMMANDS

        completed = run_cli("--help")

        self.assertEqual(completed.returncode, 0, completed.stderr)
        for command in COMMANDS:
            with self.subTest(command=command):
                self.assertIn(command, completed.stdout)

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
        self.assertEqual(len(rows), 7)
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
        self.assertEqual(len(read_results(self.out / RESULTS_NAME)), 7)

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

    def test_a_config_file_runs_the_grid_and_binds_its_digest(self):
        config_path = Path(self._temporary.name) / "grid.json"
        config_bytes = (
            json.dumps(
                {
                    "families": ["chain"],
                    "seeds": [0],
                    "family_parameters": {"chain": {"length": 2}},
                    "absolute_tolerance": "1/64",
                },
                indent=2,
            )
            + "\n"
        ).encode("utf-8")
        config_path.write_bytes(config_bytes)

        completed = run_cli(
            "run", "--config", str(config_path), "--out", str(self.out)
        )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("cells total=1 run=1 skipped=0", completed.stdout)
        digest = hashlib.sha256(config_bytes).hexdigest()
        self.assertIn(f"config sha256 {digest}", completed.stdout)
        manifest = json.loads((self.out / MANIFEST_NAME).read_text(encoding="utf-8"))
        self.assertEqual(manifest["config_file_sha256"], digest)
        validation = run_cli("validate", "--run", str(self.out))
        self.assertEqual(validation.returncode, 0, validation.stderr)
        self.assertIn("manifest cells 1 valid", validation.stdout)

        resumed = run_cli(
            "run", "--config", str(config_path), "--out", str(self.out)
        )
        self.assertEqual(resumed.returncode, 0, resumed.stderr)
        self.assertIn("run=0 skipped=1", resumed.stdout)

        config_path.write_bytes(config_bytes + b" ")
        changed_source = run_cli(
            "run", "--config", str(config_path), "--out", str(self.out)
        )
        self.assertEqual(changed_source.returncode, 2)
        self.assertIn("config_file_sha256", changed_source.stderr)

    def test_a_config_file_rejects_unknown_keys_before_creating_output(self):
        config_path = Path(self._temporary.name) / "invalid.json"
        config_path.write_text(
            '{"families":["chain"],"seeds":[0],"unknown":true}',
            encoding="utf-8",
        )

        completed = run_cli(
            "run", "--config", str(config_path), "--out", str(self.out)
        )

        self.assertEqual(completed.returncode, 2)
        self.assertIn("unknown grid config key", completed.stderr)
        self.assertFalse(self.out.exists())

    def test_a_config_file_cannot_be_combined_with_inline_grid_options(self):
        config_path = Path(self._temporary.name) / "grid.json"
        config_path.write_text(
            '{"families":["chain"],"seeds":[0]}', encoding="utf-8"
        )

        completed = run_cli(
            "run",
            "--config",
            str(config_path),
            "--families",
            "chain",
            "--out",
            str(self.out),
        )

        self.assertEqual(completed.returncode, 2)
        self.assertIn("cannot be combined", completed.stderr)
        self.assertFalse(self.out.exists())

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


class TestReportAndAssetsCommands(unittest.TestCase):

    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.root = Path(self._temporary.name)
        self.results = self.root / "results"
        self.run = self.results / "run-a"
        execute(
            GridConfig(
                families=("chain",),
                seeds=(0,),
                family_parameters={"chain": {"length": 2}},
                absolute_tolerance=Fraction(1, 64),
            ),
            self.run,
        )
        self.scaling = self.root / "scaling.csv"
        self.scaling.write_text(
            "sweep,coordinates,horizon,parameter,seconds,peak_bytes,result\n"
            "exact,4,4,4,0.001,1024,0.5\n",
            encoding="utf-8",
        )

    def tearDown(self):
        self._temporary.cleanup()

    def test_report_command_writes_markdown_into_the_run_by_default(self):
        completed = run_cli("report", "--run", str(self.run))

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("WROTE", completed.stdout)
        report = self.run / "report.md"
        self.assertTrue(report.is_file())
        self.assertTrue(report.read_text(encoding="utf-8").startswith("# Run report: run-a"))

    def test_report_command_accepts_a_custom_destination(self):
        destination = self.root / "reports" / "run.md"

        completed = run_cli(
            "report", "--run", str(self.run), "--out", str(destination)
        )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertTrue(destination.is_file())

    def test_assets_command_rebuilds_the_figure_table_and_budget_curve(self):
        output = self.root / "assets"
        completed = run_cli(
            "assets",
            "--results",
            str(self.results),
            "--assets",
            str(output),
            "--scaling",
            str(self.scaling),
        )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("INFO run run-a", completed.stdout)
        self.assertIn("INFO scaling rows read 1", completed.stdout)
        self.assertTrue((output / "baseline-comparison.svg").is_file())
        self.assertTrue((output / "baseline-comparison.tex").is_file())
        self.assertTrue((output / "budget-curve.svg").is_file())

    def test_bundle_command_creates_and_verifies_a_bundle(self):
        output = self.root / "bundle"
        created = run_cli(
            "bundle", "--run", str(self.run), "--out", str(output)
        )

        self.assertEqual(created.returncode, 0, created.stderr)
        self.assertIn("INFO verified 5 files", created.stdout)
        self.assertTrue((output / "manifest.json").is_file())
        self.assertTrue((output / "checksums.sha256").is_file())

        verified = run_cli(
            "bundle", "--verify", str(output), "--source-run", str(self.run)
        )
        self.assertEqual(verified.returncode, 0, verified.stderr)
        self.assertIn("VERIFIED 5 files", verified.stdout)
        self.assertIn("SOURCE verified", verified.stdout)

    def test_bundle_command_returns_two_for_a_missing_run(self):
        completed = run_cli(
            "bundle",
            "--run",
            str(self.root / "missing-run"),
            "--out",
            str(self.root / "bundle"),
        )

        self.assertEqual(completed.returncode, 2)
        self.assertIn("ERROR", completed.stderr)

    def test_both_commands_return_two_when_results_are_missing(self):
        results_root = self.root / "partial-results"
        run_without_results = results_root / "partial-run"
        run_without_results.mkdir(parents=True)
        (run_without_results / MANIFEST_NAME).write_text("{}", encoding="utf-8")

        report = run_cli("report", "--run", str(run_without_results))
        assets = run_cli(
            "assets",
            "--results",
            str(results_root),
            "--assets",
            str(self.root / "assets"),
            "--scaling",
            str(self.scaling),
        )

        self.assertEqual(report.returncode, 2)
        self.assertTrue(report.stderr.startswith("ERROR "))
        self.assertEqual(assets.returncode, 2)
        self.assertTrue(assets.stderr.startswith("ERROR "))


if __name__ == "__main__":
    unittest.main()

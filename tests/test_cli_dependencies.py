"""The declared dependency range is checked, printed and enforced."""

from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest import mock

from rbco import cli
from rbco.dependencies import (
    DECLARED_REQUIREMENTS,
    DependencyStatus,
    check_requirement,
    dependency_statuses,
)

REPOSITORY = Path(__file__).resolve().parents[1]


def run_cli(*arguments: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "rbco", *arguments],
        capture_output=True,
        text=True,
        timeout=120,
    )


class TestRequirementComparison(unittest.TestCase):
    def test_a_supported_version_is_satisfied(self):
        status = check_requirement("numpy>=2.0,<3", "2.1.0")

        self.assertTrue(status.satisfied)
        self.assertEqual(status.name, "numpy")
        self.assertEqual(status.installed, "2.1.0")

    def test_an_old_version_is_not_satisfied(self):
        self.assertFalse(check_requirement("numpy>=2.0,<3", "1.26.4").satisfied)

    def test_the_upper_bound_is_exclusive(self):
        self.assertFalse(check_requirement("numpy>=2.0,<3", "3.0.0").satisfied)

    def test_a_boundary_version_is_satisfied(self):
        self.assertTrue(check_requirement("numpy>=2.0,<3", "2.0.0").satisfied)

    def test_a_prerelease_suffix_is_compared_by_its_numbers(self):
        self.assertTrue(check_requirement("numpy>=2.0,<3", "2.0.0rc1").satisfied)

    def test_a_missing_install_is_unknown(self):
        status = check_requirement("numpy>=2.0,<3", None)

        self.assertIsNone(status.satisfied)
        self.assertIsNone(status.installed)

    def test_an_unreadable_version_is_unknown(self):
        self.assertIsNone(check_requirement("numpy>=2.0,<3", "dev").satisfied)

    def test_a_requirement_without_a_clause_is_rejected(self):
        with self.assertRaises(ValueError):
            check_requirement("numpy", "2.1.0")


class TestDeclaredRange(unittest.TestCase):
    def test_the_declared_range_matches_pyproject(self):
        payload = tomllib.loads(
            (REPOSITORY / "pyproject.toml").read_text(encoding="utf-8")
        )

        self.assertEqual(
            tuple(payload["project"]["dependencies"]),
            DECLARED_REQUIREMENTS,
        )

    def test_the_installed_backend_satisfies_the_range(self):
        statuses = dependency_statuses()

        self.assertEqual([status.name for status in statuses], ["numpy"])
        self.assertTrue(statuses[0].satisfied)


class TestInfoCommand(unittest.TestCase):
    def test_json_reports_each_dependency(self):
        completed = run_cli("info", "--json")

        self.assertEqual(completed.returncode, 0, completed.stderr)
        report = json.loads(completed.stdout)

        self.assertEqual(report["runtime_dependencies"], ["numpy"])
        self.assertEqual(len(report["dependencies"]), 1)
        entry = report["dependencies"][0]
        self.assertEqual(entry["requirement"], "numpy>=2.0,<3")
        self.assertTrue(entry["satisfied"])

    def test_text_output_prints_the_verdict(self):
        completed = run_cli("info")

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("numpy>=2.0,<3 ok", completed.stdout)

    def test_an_unsatisfied_install_exits_one_and_names_the_range(self):
        status = DependencyStatus("numpy>=2.0,<3", "numpy", "1.26.4", False)
        out = io.StringIO()
        err = io.StringIO()

        with mock.patch(
            "rbco.dependencies.dependency_statuses",
            return_value=(status,),
        ), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(["info", "--json"])

        self.assertEqual(code, 1)
        self.assertIn("1.26.4", out.getvalue())
        self.assertIn("numpy>=2.0,<3", err.getvalue())


if __name__ == "__main__":
    unittest.main()

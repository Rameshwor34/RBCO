"""Manifest validation: the declared grid must agree with itself."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from rbco.experiments import (
    MANIFEST_NAME,
    RESULTS_NAME,
    GridConfig,
    execute,
    validate_manifest,
)
from rbco.experiments.runner import provenance_sha256


def run_cli(*arguments: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "rbco", *arguments],
        capture_output=True,
        text=True,
        timeout=300,
    )


class TestManifestValidation(unittest.TestCase):
    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.run = Path(self._temporary.name) / "run"
        self.manifest = self.run / MANIFEST_NAME
        execute(GridConfig(families=("chain",), seeds=(0, 1)), self.run)

    def tearDown(self):
        self._temporary.cleanup()

    def _payload(self):
        return json.loads(self.manifest.read_text(encoding="utf-8"))

    def _write(self, payload):
        self.manifest.write_text(
            json.dumps(payload, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    def test_a_stored_manifest_is_valid(self):
        report = validate_manifest(self.manifest)

        self.assertTrue(report.ok, report.issues)
        self.assertEqual(report.rows, 2)

    def test_v1_manifest_remains_readable_without_v2_provenance_fields(self):
        payload = self._payload()
        payload["schema_version"] = "rbco-experiment-v1"
        for field in ("config_sha256", "seeds", "solver_versions", "hardware", "provenance_sha256"):
            payload.pop(field, None)
        self._write(payload)

        report = validate_manifest(self.manifest)

        self.assertTrue(report.ok, report.issues)

    def test_v2_manifest_detects_changed_host_metadata(self):
        payload = self._payload()
        payload["hardware"]["processor"] = "edited after run"
        self._write(payload)

        report = validate_manifest(self.manifest)

        self.assertIn("provenance_sha256", {issue.field for issue in report.issues})

    def test_v2_manifest_rejects_non_hex_config_hash(self):
        payload = self._payload()
        payload["config_sha256"] = "g" * 64
        self._write(payload)

        report = validate_manifest(self.manifest)

        self.assertIn("config_sha256", {issue.field for issue in report.issues})

    def test_optional_source_config_digest_is_format_checked_and_provenance_bound(self):
        payload = self._payload()
        payload["config_file_sha256"] = "a" * 64
        payload["provenance_sha256"] = provenance_sha256(payload)
        self._write(payload)

        report = validate_manifest(self.manifest)
        self.assertTrue(report.ok, report.issues)

        payload["config_file_sha256"] = "g" * 64
        payload["provenance_sha256"] = provenance_sha256(payload)
        self._write(payload)
        report = validate_manifest(self.manifest)
        self.assertIn("config_file_sha256", {issue.field for issue in report.issues})

    def test_a_missing_manifest_is_an_error(self):
        with self.assertRaises(FileNotFoundError):
            validate_manifest(self.run / "absent.json")

    def test_a_missing_field_is_reported_by_name(self):
        payload = self._payload()
        del payload["package_version"]
        self._write(payload)
        report = validate_manifest(self.manifest)

        self.assertEqual(len(report.issues), 1)
        self.assertEqual(report.issues[0].field, "package_version")
        self.assertEqual(report.issues[0].location, "manifest")
        self.assertIn("missing field", report.issues[0].message)

    def test_a_cell_count_that_disagrees_is_reported(self):
        payload = self._payload()
        payload["cell_count"] = 5
        self._write(payload)
        report = validate_manifest(self.manifest)

        self.assertEqual(len(report.issues), 1)
        self.assertEqual(report.issues[0].field, "cell_count")
        self.assertIn("does not match 2 cells", report.issues[0].message)

    def test_an_unknown_schema_version_is_reported(self):
        payload = self._payload()
        payload["schema_version"] = "rbco-experiment-v99"
        self._write(payload)
        report = validate_manifest(self.manifest)

        self.assertEqual(len(report.issues), 1)
        self.assertEqual(report.issues[0].field, "schema_version")

    def test_a_config_that_does_not_reproduce_the_cells_is_reported(self):
        payload = self._payload()
        payload["cells"][0]["seed"] = 7
        self._write(payload)
        report = validate_manifest(self.manifest)

        self.assertEqual(len(report.issues), 1)
        self.assertEqual(report.issues[0].field, "config")
        self.assertIn("reproduce", report.issues[0].message)

    def test_a_bad_cell_is_reported_with_its_index(self):
        payload = self._payload()
        payload["cells"][1]["seed"] = "two"
        self._write(payload)
        report = validate_manifest(self.manifest)

        locations = {issue.location for issue in report.issues}
        self.assertIn("manifest cell 2", locations)

    def test_invalid_json_is_reported_not_raised(self):
        self.manifest.write_text("{not json", encoding="utf-8")
        report = validate_manifest(self.manifest)

        self.assertFalse(report.ok)
        self.assertEqual(report.issues[0].field, "json")

    def test_the_command_exits_four_and_names_the_field(self):
        payload = self._payload()
        payload["cell_count"] = 9
        self._write(payload)

        completed = run_cli("validate", "--run", str(self.run))

        self.assertEqual(completed.returncode, 4, completed.stderr)
        self.assertIn("ISSUE manifest: cell_count:", completed.stdout)

    def test_a_valid_run_still_passes(self):
        completed = run_cli("validate", "--run", str(self.run))

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("rows 10 valid", completed.stdout)
        self.assertIn("manifest cells 2 valid", completed.stdout)

    def test_manifest_and_results_issues_are_reported_together(self):
        payload = self._payload()
        payload["cell_count"] = 9
        self._write(payload)

        results = self.run / RESULTS_NAME

        with results.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            fieldnames = list(reader.fieldnames)
            rows = list(reader)

        rows[0]["status"] = "wrong"

        with results.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

        completed = run_cli("validate", "--run", str(self.run))

        self.assertEqual(completed.returncode, 4, completed.stderr)
        self.assertIn("ISSUE manifest: cell_count:", completed.stdout)
        self.assertIn("ISSUE row 1: status:", completed.stdout)

    def test_a_run_without_a_manifest_is_an_error(self):
        directory = Path(self._temporary.name) / "partial"
        shutil.copytree(self.run, directory)
        (directory / MANIFEST_NAME).unlink()

        completed = run_cli("validate", "--run", str(directory))

        self.assertEqual(completed.returncode, 2)
        self.assertTrue(completed.stderr.startswith("ERROR "))


if __name__ == "__main__":
    unittest.main()

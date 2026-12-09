"""The certificate command checks a stored certificate file's encoding."""

from __future__ import annotations

from fractions import Fraction
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from rbco.experiments import problem_for_scenario
from rbco.reallocation import solve_reallocation
from rbco.risk import certificate_sha256, certificate_to_json
from rbco.scenarios import build_scenario


def run_cli(*arguments: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "rbco", *arguments],
        capture_output=True,
        text=True,
        timeout=300,
    )


class TestCertificateCommand(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scenario = build_scenario("chain", seed=0, length=2)
        result = solve_reallocation(
            problem_for_scenario(scenario),
            Fraction(1, 64),
        )
        cls.certificate = result.best.certificate
        cls.text = certificate_to_json(cls.certificate)

    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.path = Path(self._temporary.name) / "certificate.json"

    def tearDown(self):
        self._temporary.cleanup()

    def _write(self, text):
        self.path.write_text(text, encoding="utf-8")
        return self.path

    def test_a_valid_file_exits_zero_and_prints_the_status(self):
        self._write(self.text)
        completed = run_cli("certificate", "--file", str(self.path))

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn(
            f"status={self.certificate.status}",
            completed.stdout,
        )
        self.assertIn(
            f"digest={certificate_sha256(self.certificate)}",
            completed.stdout,
        )
        self.assertIn("does not verify the partition", completed.stdout)

    def test_a_doctored_witness_exits_three_and_names_the_check(self):
        payload = json.loads(self.text)
        payload["witness_deviations"][0] = {
            "numerator": 3,
            "denominator": 2,
        }
        self._write(json.dumps(payload))
        completed = run_cli("certificate", "--file", str(self.path))

        self.assertEqual(completed.returncode, 3, completed.stderr)
        self.assertIn("INVALID encoding", completed.stdout)
        self.assertIn("witness", completed.stdout.lower())

    def test_a_file_that_is_not_json_exits_two(self):
        self._write("{not json")
        completed = run_cli("certificate", "--file", str(self.path))

        self.assertEqual(completed.returncode, 2)
        self.assertIn("not JSON", completed.stderr)

    def test_a_missing_file_exits_two(self):
        completed = run_cli(
            "certificate",
            "--file",
            str(Path(self._temporary.name) / "absent.json"),
        )

        self.assertEqual(completed.returncode, 2)
        self.assertTrue(completed.stderr.startswith("ERROR "))


if __name__ == "__main__":
    unittest.main()

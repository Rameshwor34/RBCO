"""Run the structural repository checks as part of the suite."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_repository.py"


class TestRepositoryChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.completed = subprocess.run(
            [sys.executable, str(SCRIPT)],
            capture_output=True,
            text=True,
            cwd=str(SCRIPT.parents[1]),
        )

    def test_checks_pass(self):
        self.assertEqual(
            self.completed.returncode,
            0,
            self.completed.stdout + self.completed.stderr,
        )

    def test_every_check_reports_a_verdict(self):
        lines = [
            line
            for line in self.completed.stdout.splitlines()
            if line.strip()
        ]
        verdicts = [line for line in lines if line.startswith(("PASS", "FAIL"))]

        self.assertEqual(len(verdicts), 10)
        self.assertTrue(all(line.startswith("PASS") for line in verdicts))
        self.assertTrue(
            any(line.startswith("INFO") and "tracked files" in line for line in lines)
        )


if __name__ == "__main__":
    unittest.main()

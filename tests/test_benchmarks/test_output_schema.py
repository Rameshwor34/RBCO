"""Output-schema regression coverage for the benchmark script."""

from __future__ import annotations

from pathlib import Path
import re
import subprocess
import sys
import unittest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "benchmark_robust_optimizer.py"
RATIONAL = re.compile(r"^-?\d+(?:/\d+)?$")
STATUSES = {"exact_optimum", "epsilon_optimal", "resource_limit"}


def run(*arguments: str) -> list[str]:
    completed = subprocess.run(
        [sys.executable, str(SCRIPT), *arguments],
        capture_output=True,
        text=True,
        check=True,
        cwd=str(SCRIPT.parents[1]),
    )
    return completed.stdout.splitlines()


def header_and_rows(lines: list[str]) -> tuple[list[str], list[list[str]]]:
    header_index = next(
        index for index, line in enumerate(lines) if line.startswith("case_id,")
    )
    header = lines[header_index].split(",")
    rows = [
        line.split(",")
        for line in lines[header_index + 1 :]
        if line and not line.startswith("#")
    ]
    return header, rows


class TestBenchmarkOutputSchema(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.lines = run("--quick")
        cls.header, cls.rows = header_and_rows(cls.lines)

    def test_header_is_present_and_unique(self):
        self.assertEqual(self.header[0], "case_id")
        self.assertEqual(len(self.header), len(set(self.header)))
        self.assertIn("process_rss_bytes", self.header)
        self.assertIn("peak_traced_bytes", self.header)

    def test_every_row_matches_the_header_width(self):
        self.assertEqual(len(self.rows), 2)

        for row in self.rows:
            with self.subTest(case=row[0]):
                self.assertEqual(len(row), len(self.header))

    def test_rational_columns_are_exact_fractions(self):
        index = {name: position for position, name in enumerate(self.header)}

        for row in self.rows:
            with self.subTest(case=row[0]):
                for column in (
                    "analytical_optimum",
                    "root_upper",
                    "initial_lower",
                    "lower_bound",
                    "upper_bound",
                    "gap",
                    "epsilon",
                    "gamma_u",
                    "nominal_probability",
                    "upper_probability",
                ):
                    self.assertRegex(row[index[column]], RATIONAL)

    def test_status_values_are_known_and_certificates_verify(self):
        index = {name: position for position, name in enumerate(self.header)}

        for row in self.rows:
            with self.subTest(case=row[0]):
                self.assertIn(row[index["status"]], STATUSES)
                self.assertEqual(row[index["certificate_verified"]], "True")

    def test_case_identifiers_are_deterministic(self):
        second = [
            line
            for line in run("--quick")
            if not line.startswith("#") and not line.startswith("case_id")
        ]

        first = [
            line
            for line in self.lines
            if not line.startswith("#") and not line.startswith("case_id")
        ]

        self.assertEqual([line.split(",")[0] for line in first], [
            line.split(",")[0] for line in second
        ])

    def test_list_cases_matches_the_header_identifier_format(self):
        identifiers = run("--quick", "--list-cases")

        self.assertEqual(
            identifiers,
            [row[0] for row in self.rows],
        )
        for identifier in identifiers:
            self.assertRegex(
                identifier,
                r"^[a-z]+-n\d+-gamma[0-9_]*(?:/)?[0-9_]*-tol[0-9_]+-nodes\d+$",
            )

    def test_summary_block_is_reported(self):
        summary = {
            line.split("=", 1)[0]: line.split("=", 1)[1]
            for line in self.lines
            if line.startswith("#") and "=" in line
        }

        self.assertEqual(summary["# cases"], "2")
        self.assertEqual(int(summary["# explored_nodes_total"]) > 0, True)
        self.assertIn(":", summary["# statuses"])
        for key in (
            "# subdivisions_total",
            "# terminal_leaves_total",
            "# max_depth",
            "# slowest_optimizer_seconds",
        ):
            self.assertIn(key, summary)

    def test_conflicting_selections_are_rejected(self):
        completed = subprocess.run(
            [sys.executable, str(SCRIPT), "--quick", "--audit-sweep"],
            capture_output=True,
            text=True,
            cwd=str(SCRIPT.parents[1]),
        )

        self.assertNotEqual(completed.returncode, 0)
        self.assertIn("mutually exclusive", completed.stderr)


if __name__ == "__main__":
    unittest.main()

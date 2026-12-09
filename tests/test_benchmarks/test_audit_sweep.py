"""Regression coverage for the benchmark audit sweep.

RBCO-088 pins what section 3 of ``docs/development/RBCO_BENCHMARK_REPORT.md``
claims: five deterministic cases, every certificate verified, every
analytical optimum enclosed, the interior bilinear optimum certified, and
the node-limited case reported as ``resource_limit`` with an honest gap.
The summary aggregates are checked against the emitted rows.
"""

from __future__ import annotations

from fractions import Fraction
from pathlib import Path
import re
import subprocess
import sys
import unittest


SCRIPT = (
    Path(__file__).resolve().parents[2]
    / "scripts"
    / "benchmark_robust_optimizer.py"
)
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


def parse(lines: list[str]) -> tuple[list[str], list[list[str]]]:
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


def summary(lines: list[str]) -> dict[str, str]:
    return {
        line[2:].split("=", 1)[0]: line.split("=", 1)[1]
        for line in lines
        if line.startswith("# ") and "=" in line
    }


class TestAuditSweep(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.lines = run("--audit-sweep")
        cls.header, cls.rows = parse(cls.lines)
        cls.index = {name: position for position, name in enumerate(cls.header)}
        cls.summary = summary(cls.lines)

    def cell(self, row: list[str], column: str) -> str:
        return row[self.index[column]]

    def test_the_audit_sweep_runs_its_five_documented_cases(self):
        self.assertIn("# audit_sweep=True", self.lines)
        self.assertEqual(self.summary["cases"], "5")
        self.assertEqual(len(self.rows), 5)
        self.assertEqual(
            {self.cell(row, "family") for row in self.rows},
            {"chain", "parallel", "mixed"},
        )

    def test_every_row_is_verified_and_encloses_its_analytical_optimum(self):
        for row in self.rows:
            with self.subTest(case=row[0]):
                self.assertEqual(self.cell(row, "certificate_verified"), "True")
                self.assertIn(self.cell(row, "status"), STATUSES)
                for column in (
                    "analytical_optimum",
                    "lower_bound",
                    "upper_bound",
                    "gap",
                ):
                    self.assertRegex(self.cell(row, column), RATIONAL)
                optimum = Fraction(self.cell(row, "analytical_optimum"))
                lower = Fraction(self.cell(row, "lower_bound"))
                upper = Fraction(self.cell(row, "upper_bound"))
                gap = Fraction(self.cell(row, "gap"))
                self.assertLessEqual(lower, optimum)
                self.assertLessEqual(optimum, upper)
                self.assertEqual(gap, upper - lower)

    def test_the_mixed_fixture_certifies_the_interior_optimum(self):
        mixed = next(
            row for row in self.rows if self.cell(row, "family") == "mixed"
        )

        self.assertEqual(
            Fraction(self.cell(mixed, "analytical_optimum")),
            Fraction(1, 2),
        )
        self.assertEqual(Fraction(self.cell(mixed, "lower_bound")), Fraction(1, 2))
        self.assertEqual(self.cell(mixed, "status"), "epsilon_optimal")
        self.assertLessEqual(
            Fraction(self.cell(mixed, "gap")),
            Fraction(self.cell(mixed, "epsilon")),
        )

    def test_the_node_limited_case_reports_resource_limit_honestly(self):
        limited = [
            row
            for row in self.rows
            if self.cell(row, "status") == "resource_limit"
        ]

        self.assertEqual(len(limited), 1)
        row = limited[0]
        self.assertEqual(self.cell(row, "node_limit"), "64")
        self.assertGreater(
            int(self.cell(row, "resource_limited_nodes")),
            0,
        )
        self.assertGreater(
            Fraction(self.cell(row, "gap")),
            Fraction(self.cell(row, "epsilon")),
        )

    def test_summary_aggregates_match_the_emitted_rows(self):
        explored = sum(int(self.cell(row, "explored_nodes")) for row in self.rows)
        subdivisions = sum(int(self.cell(row, "subdivisions")) for row in self.rows)
        terminal_leaves = sum(
            int(self.cell(row, "pruned_infeasible"))
            + int(self.cell(row, "pruned_by_bound"))
            + int(self.cell(row, "resource_limited_nodes"))
            for row in self.rows
        )
        deepest = max(int(self.cell(row, "max_depth")) for row in self.rows)

        self.assertEqual(int(self.summary["explored_nodes_total"]), explored)
        self.assertEqual(int(self.summary["subdivisions_total"]), subdivisions)
        self.assertEqual(
            int(self.summary["terminal_leaves_total"]),
            terminal_leaves,
        )
        self.assertEqual(int(self.summary["max_depth"]), deepest)


if __name__ == "__main__":
    unittest.main()

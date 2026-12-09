"""Regression coverage for the benchmark memory report.

RBCO-089 pins what section 4 of ``docs/development/RBCO_BENCHMARK_REPORT.md``
claims: ``--measure-memory`` is limited to the small coordinate counts,
reports a positive ``tracemalloc`` peak for every row, and reports process
RSS either as a positive byte count or as ``unavailable``, never as zero.
It also pins the helper's contract directly.
"""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import unittest

from rbco.benchmarks import process_rss_bytes


SCRIPT = (
    Path(__file__).resolve().parents[2]
    / "scripts"
    / "benchmark_robust_optimizer.py"
)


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


class TestProcessMemoryHelper(unittest.TestCase):
    def test_helper_returns_a_positive_byte_count_or_none(self):
        value = process_rss_bytes()

        self.assertNotIsInstance(value, bool)

        if value is None:
            return

        self.assertIsInstance(value, int)
        self.assertGreater(value, 0)

    def test_helper_is_stable_across_repeated_calls(self):
        readings = [process_rss_bytes() for _ in range(3)]

        self.assertEqual(
            {reading is None for reading in readings},
            {readings[0] is None},
        )

        if readings[0] is None:
            return

        self.assertTrue(all(reading > 0 for reading in readings))


class TestMemoryMeasurements(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.lines = run("--measure-memory")
        cls.header, cls.rows = parse(cls.lines)
        cls.index = {name: position for position, name in enumerate(cls.header)}

    def test_memory_tracing_covers_the_small_coordinate_counts_only(self):
        self.assertIn("# tracemalloc=True", self.lines)
        self.assertIn(
            "# memory tracing is limited to coordinate counts (2, 3)",
            self.lines,
        )
        self.assertEqual(len(self.rows), 4)
        self.assertEqual(
            {self.rows[index][self.index["coordinates"]] for index in range(4)},
            {"2", "3"},
        )

    def test_every_row_reports_a_positive_traced_peak(self):
        for row in self.rows:
            with self.subTest(case=row[0]):
                peak = row[self.index["peak_traced_bytes"]]
                self.assertTrue(peak.isdigit())
                self.assertGreater(int(peak), 0)

    def test_process_rss_is_a_positive_count_or_explicitly_unavailable(self):
        for row in self.rows:
            with self.subTest(case=row[0]):
                rss = row[self.index["process_rss_bytes"]]
                self.assertNotEqual(rss, "0")
                if rss == "unavailable":
                    continue
                self.assertTrue(rss.isdigit())
                self.assertGreater(int(rss), 0)

    def test_memory_tracing_still_certifies_every_row(self):
        for row in self.rows:
            with self.subTest(case=row[0]):
                self.assertEqual(
                    row[self.index["certificate_verified"]],
                    "True",
                )

    def test_memory_tracing_is_also_reachable_on_the_audit_sweep(self):
        lines = run("--measure-memory", "--audit-sweep")
        header, rows = parse(lines)
        index = {name: position for position, name in enumerate(header)}

        self.assertIn(
            "# memory tracing covers the five deterministic audit-sweep cases",
            lines,
        )
        self.assertEqual(len(rows), 5)
        for row in rows:
            with self.subTest(case=row[0]):
                self.assertTrue(row[index["peak_traced_bytes"]].isdigit())
                self.assertGreater(int(row[index["peak_traced_bytes"]]), 0)


if __name__ == "__main__":
    unittest.main()

"""One-command reproduction: assets are rebuilt, or the run fails loudly."""

from __future__ import annotations

import csv
from fractions import Fraction
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ElementTree

from rbco.experiments import GridConfig, execute
from rbco.figures.reproduction import build_assets, find_run

REPOSITORY = Path(__file__).resolve().parents[2]
SCRIPT = REPOSITORY / "scripts" / "reproduce_all.py"


def write_scaling_csv(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=(
                "sweep",
                "coordinates",
                "horizon",
                "parameter",
                "seconds",
                "peak_bytes",
                "result",
            ),
        )
        writer.writeheader()
        writer.writerow(
            {
                "sweep": "exact",
                "coordinates": 4,
                "horizon": 4,
                "parameter": 4,
                "seconds": 0.001,
                "peak_bytes": 1024,
                "result": "0.5",
            }
        )
    return path


class TestReproduction(unittest.TestCase):

    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.root = Path(self._temporary.name)
        self.results = self.root / "results"
        self.summary = execute(
            GridConfig(
                families=("chain",),
                seeds=(0,),
                family_parameters={"chain": {"length": 2}},
                absolute_tolerance=Fraction(1, 64),
            ),
            self.results / "run-a",
        )
        self.scaling = write_scaling_csv(self.root / "scaling.csv")

    def tearDown(self):
        self._temporary.cleanup()

    def test_the_first_stored_run_is_found(self):
        self.assertEqual(find_run(self.results).name, "run-a")

    def test_every_asset_is_rebuilt_and_reported(self):
        report = build_assets(
            self.results,
            self.root / "assets",
            self.scaling,
        )

        self.assertEqual(report["run"], "run-a")
        self.assertEqual(report["scaling_rows"], 1)
        self.assertEqual(len(report["assets"]), 3)

        for name in report["assets"]:
            path = Path(name)
            with self.subTest(name=path.name):
                self.assertTrue(path.is_file())
                self.assertGreater(path.stat().st_size, 0)

        figure = self.root / "assets" / "baseline-comparison.svg"
        ElementTree.fromstring(figure.read_text(encoding="utf-8"))
        self.assertTrue(
            (self.root / "assets" / "budget-curve.svg").is_file()
        )
        self.assertIn(
            r"\begin{table}",
            (self.root / "assets" / "baseline-comparison.tex").read_text(
                encoding="utf-8"
            ),
        )
        table = (self.root / "assets" / "baseline-comparison.tex").read_text(
            encoding="utf-8"
        )
        figure_text = figure.read_text(encoding="utf-8")
        self.assertIn("n/a", table)
        self.assertIn("CI unavailable", figure_text)
        self.assertIn("finite-sample coverage guarantees", figure_text)

    def test_the_budget_curve_has_one_mark_per_budget(self):
        build_assets(self.results, self.root / "assets", self.scaling)
        root = ElementTree.parse(
            self.root / "assets" / "budget-curve.svg"
        ).getroot()

        self.assertEqual(
            len(list(root.iter("{http://www.w3.org/2000/svg}circle"))),
            5,
        )

    def test_a_missing_results_root_is_an_error(self):
        with self.assertRaises(FileNotFoundError):
            find_run(self.root / "absent")

    def test_a_results_root_without_a_run_is_an_error(self):
        empty = self.root / "empty"
        empty.mkdir()

        with self.assertRaises(FileNotFoundError):
            find_run(empty)

    def test_a_missing_scaling_file_is_an_error(self):
        with self.assertRaises(FileNotFoundError):
            build_assets(
                self.results,
                self.root / "assets",
                self.root / "absent.csv",
            )

    def test_the_command_exits_non_zero_without_results(self):
        import subprocess
        import sys

        completed = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--results",
                str(self.root / "absent"),
                "--assets",
                str(self.root / "assets"),
                "--scaling",
                str(self.scaling),
            ],
            capture_output=True,
            text=True,
            timeout=120,
        )

        self.assertEqual(completed.returncode, 2)
        self.assertIn("ERROR", completed.stderr)

    def test_the_command_succeeds_on_stored_results(self):
        import subprocess
        import sys

        completed = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--results",
                str(self.results),
                "--assets",
                str(self.root / "assets"),
                "--scaling",
                str(self.scaling),
            ],
            capture_output=True,
            text=True,
            timeout=120,
        )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("WROTE", completed.stdout)
        self.assertIn("scaling rows read 1", completed.stdout)


if __name__ == "__main__":
    unittest.main()

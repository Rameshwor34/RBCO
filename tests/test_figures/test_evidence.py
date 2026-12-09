"""Figure drivers: real certificates, and assets from a stored run only."""

from __future__ import annotations

from fractions import Fraction
import tempfile
from pathlib import Path
import unittest
import xml.etree.ElementTree as ElementTree

from rbco.experiments import GridConfig, execute
from rbco.figures import (
    budget_curve,
    scenario_budget_figure,
    write_budget_figure,
    write_run_assets,
)
from rbco.risk.exact import evaluate_fixed_tensor_risk_exact
from rbco.scenarios import chain_scenario


class TestBudgetCurve(unittest.TestCase):

    def setUp(self):
        self.scenario = chain_scenario(length=3, seed=0)

    def curve(self):
        return budget_curve(
            self.scenario,
            (Fraction(0), Fraction(1), Fraction(2), Fraction(3)),
        )

    def test_one_point_per_budget_in_order(self):
        points = self.curve()

        self.assertEqual(
            [point.gamma_u for point in points],
            [Fraction(0), Fraction(1), Fraction(2), Fraction(3)],
        )
        self.assertEqual(
            [point.gamma_u for point in points],
            sorted(point.gamma_u for point in points),
        )

    def test_a_zero_budget_certifies_the_nominal_risk(self):
        points = self.curve()
        nominal = evaluate_fixed_tensor_risk_exact(
            self.scenario.graph,
            self.scenario.schedule,
            self.scenario.protected_node_ids,
            dict(self.scenario.uncertainty.nominal_probabilities),
            self.scenario.initial_compromised_node_ids,
        )

        # With no budget only the nominal point is feasible, so the witness
        # is exact; the box bound is still allowed to be conservative.
        self.assertEqual(points[0].lower_bound, nominal)
        self.assertGreaterEqual(points[0].upper_bound, nominal)

    def test_the_bound_does_not_decrease_with_the_budget(self):
        points = self.curve()

        for earlier, later in zip(points, points[1:]):
            self.assertLessEqual(
                earlier.upper_bound,
                later.upper_bound,
            )
            self.assertLessEqual(
                earlier.lower_bound,
                later.lower_bound,
            )

    def test_every_point_has_lower_at_most_upper(self):
        for point in self.curve():
            self.assertLessEqual(point.lower_bound, point.upper_bound)

    def test_invalid_budgets_are_rejected(self):
        with self.assertRaises(ValueError):
            budget_curve(self.scenario, ())

        with self.assertRaises(ValueError):
            budget_curve(
                self.scenario,
                (Fraction(1), Fraction(1)),
            )

        with self.assertRaises(TypeError):
            budget_curve(self.scenario, (1,))

        with self.assertRaises(ValueError):
            budget_curve(self.scenario, (Fraction(4),))

        with self.assertRaises(TypeError):
            budget_curve({}, (Fraction(0),))

    def test_the_curve_is_drawn_from_the_computed_points(self):
        points = self.curve()

        with tempfile.TemporaryDirectory() as directory:
            path = scenario_budget_figure(
                self.scenario,
                (Fraction(0), Fraction(1), Fraction(2)),
                Path(directory) / "budget.svg",
            )
            root = ElementTree.parse(path).getroot()

        circles = list(root.iter("{http://www.w3.org/2000/svg}circle"))
        self.assertEqual(len(circles), 3)
        self.assertEqual(len(points), 4)

    def test_write_budget_figure_accepts_points(self):
        with tempfile.TemporaryDirectory() as directory:
            path = write_budget_figure(
                self.curve(),
                Path(directory) / "curve.svg",
            )

            self.assertTrue(path.is_file())


class TestRunAssets(unittest.TestCase):

    def test_a_stored_run_writes_a_figure_and_a_table(self):
        with tempfile.TemporaryDirectory() as directory:
            summary = execute(
                GridConfig(
                    families=("chain",),
                    seeds=(0,),
                    family_parameters={"chain": {"length": 2}},
                    absolute_tolerance=Fraction(1, 64),
                ),
                Path(directory) / "run",
            )

            assets = write_run_assets(
                summary.results_path,
                Path(directory) / "assets",
                caption="Methods at 50% budget",
            )

            figure = assets["figure"]
            table = assets["table"]
            figure_text = figure.read_text(encoding="utf-8")
            table_text = table.read_text(encoding="utf-8")

        self.assertEqual(figure.name, "baseline-comparison.svg")
        ElementTree.fromstring(figure_text)
        self.assertIn("static", figure_text)
        self.assertIn("robust", figure_text)
        self.assertIn(r"\begin{table}", table_text)
        self.assertIn("Methods at 50\\% budget", table_text)

    def test_a_missing_results_file_is_an_error(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(FileNotFoundError):
                write_run_assets(
                    Path(directory) / "absent.csv",
                    Path(directory) / "out",
                )


if __name__ == "__main__":
    unittest.main()

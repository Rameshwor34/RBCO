"""Validation diagnostics for uncertainty sets.

Improved messages must not weaken validation: every case here is still
rejected, and the message names the offending field, coordinate, and value
so a caller can locate the defect.
"""

from __future__ import annotations

from fractions import Fraction
import unittest

from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)

FIRST = EdgeTimeCoordinate("first", 0)
SECOND = EdgeTimeCoordinate("second", 1)


class TestBudgetDiagnostics(unittest.TestCase):
    def test_budget_error_reports_the_value_and_dimension(self):
        with self.assertRaises(ValueError) as context:
            BudgetedProbabilityUncertaintySet(
                {FIRST: 0.0},
                {FIRST: 1.0},
                5,
            )

        message = str(context.exception)
        self.assertIn("gamma_u", message)
        self.assertIn("5", message)
        self.assertIn("N=1", message)

    def test_negative_budget_is_rejected_with_context(self):
        with self.assertRaisesRegex(
            ValueError,
            r"gamma_u=Fraction\(-1, 1\)",
        ):
            BudgetedProbabilityUncertaintySet(
                {FIRST: 0.0},
                {FIRST: 1.0},
                -1,
            )


class TestProbabilityDiagnostics(unittest.TestCase):
    def test_upper_below_nominal_reports_both_values(self):
        with self.assertRaises(ValueError) as context:
            BudgetedProbabilityUncertaintySet(
                {FIRST: 0.75},
                {FIRST: 0.25},
                1.0,
            )

        message = str(context.exception)
        self.assertIn("first", message)
        self.assertIn("upper=0.25", message)
        self.assertIn("nominal=0.75", message)

    def test_out_of_range_probability_names_the_coordinate(self):
        with self.assertRaises(ValueError) as context:
            BudgetedProbabilityUncertaintySet(
                {FIRST: 1.5},
                {FIRST: 1.5},
                1.0,
            )

        self.assertIn("first", str(context.exception))

    def test_domain_mismatch_lists_both_directions(self):
        with self.assertRaises(ValueError) as context:
            BudgetedProbabilityUncertaintySet(
                {FIRST: 0.0},
                {SECOND: 1.0},
                1.0,
            )

        message = str(context.exception)
        self.assertIn("Missing upper coordinates", message)
        self.assertIn("unexpected upper coordinates", message)

    def test_deviation_range_error_reports_the_value(self):
        uncertainty = BudgetedProbabilityUncertaintySet(
            {FIRST: 0.0},
            {FIRST: 1.0},
            1.0,
        )

        with self.assertRaisesRegex(ValueError, "got Fraction\\(3, 2\\)"):
            uncertainty.materialize_probabilities(
                {FIRST: Fraction(3, 2)}
            )

    def test_boolean_errors_name_the_field(self):
        with self.assertRaisesRegex(TypeError, "Nominal probability"):
            BudgetedProbabilityUncertaintySet(
                {FIRST: True},
                {FIRST: 1.0},
                1.0,
            )


if __name__ == "__main__":
    unittest.main()

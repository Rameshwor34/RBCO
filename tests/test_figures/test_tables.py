"""LaTeX tables: escaping, structure, and values straight from the rows."""

from __future__ import annotations

import tempfile
from pathlib import Path
import unittest

from rbco.figures import comparison_table, latex_escape, write_table


def summaries():
    return [
        {
            "method": "static",
            "mean": 0.5,
            "lower": 0.45,
            "upper": 0.55,
            "cells": 4,
        },
        {
            "method": "risk_agnostic",
            "mean": 0.25,
            "lower": 0.2,
            "upper": 0.3,
            "cells": 4,
        },
    ]


class TestEscaping(unittest.TestCase):

    def test_special_characters_are_escaped(self):
        cases = {
            "a_b": r"a\_b",
            "50%": r"50\%",
            "a & b": r"a \& b",
            "#1": r"\#1",
            "$x$": r"\$x\$",
            "a~b": r"a\textasciitilde{}b",
            "a^b": r"a\textasciicircum{}b",
            "a{b}": r"a\{b\}",
            r"a\b": r"a\textbackslash{}b",
        }

        for raw, expected in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(latex_escape(raw), expected)

    def test_a_number_becomes_text(self):
        self.assertEqual(latex_escape(7), "7")


class TestComparisonTable(unittest.TestCase):

    def test_structure_and_rows(self):
        text = comparison_table(summaries())

        self.assertIn(r"\begin{tabular}{lrrrr}", text)
        self.assertEqual(text.count(r"\toprule"), 1)
        self.assertEqual(text.count(r"\midrule"), 1)
        self.assertEqual(text.count(r"\bottomrule"), 1)
        self.assertEqual(text.count(r"\\"), len(summaries()) + 1)
        self.assertIn("static & 0.5000 & 0.4500 & 0.5500 & 4", text)
        self.assertIn(r"risk\_agnostic", text)

    def test_caption_and_label_are_escaped(self):
        text = comparison_table(
            summaries(),
            caption="Worst case at 50% budget",
            label="tab:comparison_set",
        )

        self.assertIn(r"\caption{Worst case at 50\% budget}", text)
        self.assertIn(r"\label{tab:comparison\_set}", text)

    def test_digits_control_the_precision(self):
        text = comparison_table(summaries(), digits=2)

        self.assertIn("0.50 & 0.45 & 0.55", text)
        self.assertNotIn("0.5000", text)

    def test_missing_interval_is_reported_as_unavailable(self):
        rows = [
            {
                "method": "single-seed",
                "mean": 0.5,
                "lower": None,
                "upper": None,
                "cells": 1,
            }
        ]

        text = comparison_table(rows)

        self.assertIn("single-seed & 0.5000 & n/a & n/a & 1", text)

    def test_invalid_input_is_rejected(self):
        with self.assertRaises(ValueError):
            comparison_table([])

        with self.assertRaises(ValueError):
            comparison_table(summaries(), digits=9)

        with self.assertRaises(TypeError):
            comparison_table(summaries(), digits=True)

    def test_write_table_creates_the_fragment(self):
        with tempfile.TemporaryDirectory() as directory:
            path = write_table(
                Path(directory) / "tables" / "comparison.tex",
                comparison_table(summaries()),
            )

            self.assertTrue(path.is_file())
            self.assertIn(
                r"\begin{table}",
                path.read_text(encoding="utf-8"),
            )

    def test_write_table_rejects_a_non_table(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                write_table(Path(directory) / "x.tex", "plain text")


if __name__ == "__main__":
    unittest.main()

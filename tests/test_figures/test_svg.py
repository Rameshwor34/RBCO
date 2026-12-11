"""Vector figures: valid SVG, honest geometry, black-and-white safety.

The output is parsed as XML, so a malformed document fails here. Bar
widths are compared with the input values, so a figure cannot silently
disagree with its numbers.
"""

from __future__ import annotations

from fractions import Fraction
import tempfile
from pathlib import Path
import unittest
import xml.etree.ElementTree as ElementTree

from rbco.figures import (
    Bar,
    BudgetPoint,
    bars_from_summaries,
    baseline_comparison_svg,
    risk_budget_svg,
    write_svg,
)

SVG = "{http://www.w3.org/2000/svg}"


def parse(text: str) -> ElementTree.Element:
    return ElementTree.fromstring(text)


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
            "method": "robust-certified",
            "mean": 0.25,
            "lower": 0.2,
            "upper": 0.3,
            "cells": 4,
        },
    ]


class TestBars(unittest.TestCase):

    def test_summary_rows_become_bars(self):
        bars = bars_from_summaries(summaries())

        self.assertEqual(len(bars), 2)
        self.assertEqual(bars[0].label, "static")
        self.assertEqual(bars[0].upper, 0.55)

    def test_an_empty_summary_is_rejected(self):
        with self.assertRaises(ValueError):
            bars_from_summaries([])

    def test_a_bar_must_contain_its_mean(self):
        with self.assertRaises(ValueError):
            Bar("x", 0.5, 0.6, 0.7)

        with self.assertRaises(ValueError):
            Bar("x", -0.1, -0.2, 0.0)

        with self.assertRaises(ValueError):
            Bar("", 0.1, 0.0, 0.2)

    def test_a_missing_interval_is_drawn_as_unavailable(self):
        bar = Bar("single-seed", 0.5, None, None)

        text = baseline_comparison_svg([bar])

        self.assertIn("CI unavailable", text)
        self.assertNotIn("nan", text.lower())


class TestBaselineFigure(unittest.TestCase):

    def setUp(self):
        self.bars = bars_from_summaries(summaries())
        self.text = baseline_comparison_svg(self.bars)
        self.root = parse(self.text)

    def test_the_document_is_svg_with_a_title(self):
        self.assertEqual(self.root.tag, f"{SVG}svg")
        titles = self.root.findall(f"{SVG}title")
        self.assertEqual(len(titles), 1)
        self.assertIn("worst-case risk", titles[0].text or "")

    def test_one_bar_per_method_with_a_hatch(self):
        rects = [
            element
            for element in self.root.iter(f"{SVG}rect")
            if element.get("stroke") is not None
        ]
        patterns = self.root.findall(f".//{SVG}pattern")

        self.assertEqual(len(rects), len(self.bars))
        self.assertEqual(len(patterns), len(self.bars))
        self.assertEqual(
            len({pattern.get("id") for pattern in patterns}),
            len(patterns),
        )

    def test_bar_widths_follow_the_values(self):
        rects = [
            element
            for element in self.root.iter(f"{SVG}rect")
            if element.get("stroke") is not None
        ]
        widths = [float(rect.get("width")) for rect in rects]

        self.assertGreater(widths[0], widths[1])

    def test_the_interval_marks_are_present(self):
        lines = list(self.root.iter(f"{SVG}line"))
        strokes = [
            line for line in lines if line.get("stroke") == "#111111"
        ]

        # Two interval spans plus two caps per bar.
        self.assertGreaterEqual(len(strokes), 3 * len(self.bars))

    def test_the_labels_and_values_are_text(self):
        texts = [element.text or "" for element in self.root.iter(f"{SVG}text")]

        self.assertIn("static", texts)
        self.assertTrue(
            any("0.5000" in text for text in texts),
            texts,
        )

    def test_no_colour_other_than_ink_paper_and_grid(self):
        for element in self.root.iter():
            for attribute in ("fill", "stroke"):
                value = element.get(attribute)

                if value is None or value.startswith("url("):
                    continue

                self.assertIn(
                    value,
                    ("#111111", "#ffffff", "#bbbbbb", "none"),
                    f"{element.tag} {attribute}={value}",
                )

    def test_a_label_is_escaped(self):
        text = baseline_comparison_svg(
            [Bar("a & b <c>", 0.1, 0.0, 0.2)]
        )

        self.assertIn("a &amp; b &lt;c&gt;", text)
        parse(text)

    def test_empty_or_tiny_input_is_rejected(self):
        with self.assertRaises(ValueError):
            baseline_comparison_svg([])

        with self.assertRaises(TypeError):
            baseline_comparison_svg(["static"])

        with self.assertRaises(ValueError):
            baseline_comparison_svg(self.bars, width=100)

    def test_write_svg_creates_the_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = write_svg(
                Path(directory) / "figure.svg",
                self.text,
            )

            self.assertTrue(path.is_file())
            self.assertIn("<svg", path.read_text(encoding="utf-8"))

    def test_write_svg_rejects_a_non_svg(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                write_svg(Path(directory) / "x.svg", "not svg")


class TestBudgetFigure(unittest.TestCase):

    def points(self):
        return [
            BudgetPoint(Fraction(0), Fraction(0), Fraction(1, 4)),
            BudgetPoint(Fraction(1, 2), Fraction(1, 4), Fraction(9, 16)),
            BudgetPoint(Fraction(1), Fraction(1, 2), Fraction(1)),
        ]

    def test_the_document_is_svg_and_has_one_segment_per_point(self):
        text = risk_budget_svg(self.points())
        root = parse(text)

        segments = [
            line
            for line in root.iter(f"{SVG}line")
            if line.get("stroke-width") == "1.2"
        ]
        circles = list(root.iter(f"{SVG}circle"))

        self.assertEqual(len(segments), 3)
        self.assertEqual(len(circles), 3)
        self.assertEqual(root.tag, f"{SVG}svg")

    def test_higher_risk_is_drawn_higher(self):
        root = parse(risk_budget_svg(self.points()))
        circles = list(root.iter(f"{SVG}circle"))
        ys = [float(circle.get("cy")) for circle in circles]

        # SVG y grows downward, so a larger risk gives a smaller y.
        self.assertGreater(ys[0], ys[1])
        self.assertGreater(ys[1], ys[2])

    def test_larger_budget_is_drawn_further_right(self):
        root = parse(risk_budget_svg(self.points()))
        circles = list(root.iter(f"{SVG}circle"))
        xs = [float(circle.get("cx")) for circle in circles]

        self.assertLess(xs[0], xs[1])
        self.assertLess(xs[1], xs[2])

    def test_invalid_points_are_rejected(self):
        with self.assertRaises(ValueError):
            BudgetPoint(Fraction(0), Fraction(3, 4), Fraction(1, 2))

        with self.assertRaises(ValueError):
            BudgetPoint(Fraction(0), Fraction(0), Fraction(3, 2))

        with self.assertRaises(ValueError):
            risk_budget_svg([])

        with self.assertRaises(ValueError):
            risk_budget_svg(
                [
                    BudgetPoint(Fraction(0), Fraction(0), Fraction(1, 2)),
                    BudgetPoint(Fraction(0), Fraction(0), Fraction(1, 4)),
                ]
            )

        with self.assertRaises(TypeError):
            risk_budget_svg([(Fraction(0), Fraction(0), Fraction(1))])


if __name__ == "__main__":
    unittest.main()

"""Scaling figure: one line per sweep, measured points only.

The fixtures use three sweeps with hand-picked values that span four
decades, so the log axis is checkable: each line has strictly increasing
abscissae, the number of marks equals the number of measured points, and
the tick labels are the decade labels the data range needs.
"""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ElementTree

from rbco.figures.scaling import (
    ScaledPoint,
    scaling_points,
    scaling_svg,
    write_scaling_figure,
)

SVG = "{http://www.w3.org/2000/svg}"


def rows() -> list[dict[str, str]]:
    return [
        {
            "sweep": "exact",
            "parameter": "4",
            "seconds": "0.0045",
            "peak_bytes": "1024",
        },
        {
            "sweep": "exact",
            "parameter": "8",
            "seconds": "0.1068",
            "peak_bytes": "2048",
        },
        {
            "sweep": "exact",
            "parameter": "12",
            "seconds": "3.0702",
            "peak_bytes": "4096",
        },
        {
            "sweep": "search",
            "parameter": "3",
            "seconds": "0.424",
            "peak_bytes": "1024",
        },
        {
            "sweep": "search",
            "parameter": "4",
            "seconds": "0.3788",
            "peak_bytes": "1024",
        },
        {
            "sweep": "search",
            "parameter": "5",
            "seconds": "0.5064",
            "peak_bytes": "1024",
        },
        {
            "sweep": "monte_carlo",
            "parameter": "1000",
            "seconds": "0.0088",
            "peak_bytes": "1024",
        },
        {
            "sweep": "monte_carlo",
            "parameter": "1000000",
            "seconds": "0.2678",
            "peak_bytes": "1024",
        },
    ]


class TestRows(unittest.TestCase):

    def test_a_row_becomes_a_point(self):
        points = scaling_points(rows()[:1])

        self.assertEqual(points[0].sweep, "exact")
        self.assertEqual(points[0].parameter, 4.0)
        self.assertEqual(points[0].seconds, 0.0045)
        self.assertEqual(points[0].peak_bytes, 1024)

    def test_the_median_is_preferred_when_present(self):
        repeated = dict(rows()[0], seconds_median="0.0050")
        points = scaling_points([repeated])

        self.assertEqual(points[0].seconds, 0.005)

    def test_empty_rows_are_rejected(self):
        with self.assertRaises(ValueError):
            scaling_points([])

    def test_a_duplicate_point_is_rejected(self):
        with self.assertRaises(ValueError):
            scaling_points([rows()[0], dict(rows()[0])])

    def test_a_missing_sweep_or_seconds_is_rejected(self):
        with self.assertRaises(ValueError):
            scaling_points([{"parameter": "4", "seconds": "1"}])

        with self.assertRaises(ValueError):
            scaling_points([{"sweep": "exact", "parameter": "4"}])

    def test_a_non_positive_value_is_rejected(self):
        with self.assertRaises(ValueError):
            scaling_points(
                [{"sweep": "exact", "parameter": "4", "seconds": "0"}]
            )


class TestFigure(unittest.TestCase):

    def setUp(self):
        self.points = scaling_points(rows())
        self.document = scaling_svg(self.points)
        self.root = ElementTree.fromstring(self.document)

    def test_one_line_per_sweep(self):
        lines = list(self.root.iter(f"{SVG}polyline"))

        self.assertEqual(len(lines), 3)

    def test_each_line_moves_right_as_parameter_grows(self):
        for line in self.root.iter(f"{SVG}polyline"):
            xs = [
                float(pair.split(",")[0])
                for pair in line.attrib["points"].split()
            ]
            with self.subTest(points=line.attrib["points"][:20]):
                self.assertEqual(xs, sorted(xs))
                self.assertEqual(len(set(xs)), len(xs))

    def test_one_mark_per_measured_point(self):
        circles = list(self.root.iter(f"{SVG}circle"))

        self.assertEqual(len(circles), len(self.points))

    def test_the_marks_are_filled_with_a_black_and_white_pattern(self):
        circles = list(self.root.iter(f"{SVG}circle"))

        for circle in circles:
            self.assertTrue(circle.attrib["fill"].startswith("url(#line-"))

    def test_the_decade_labels_cover_the_data(self):
        labels = [
            element.text
            for element in self.root.iter(f"{SVG}text")
            if element.text and _is_number(element.text)
        ]

        self.assertIn("1e-3", labels)
        self.assertIn("1e1", labels)
        self.assertIn("1e6", labels)

    def test_the_legend_names_every_sweep(self):
        texts = {element.text for element in self.root.iter(f"{SVG}text")}

        self.assertTrue({"exact", "search", "monte_carlo"} <= texts)

    def test_the_title_is_escaped(self):
        document = scaling_svg(self.points, title="A < B & C")
        root = ElementTree.fromstring(document)

        self.assertIn(
            "A < B & C",
            root.find(f"{SVG}title").text,
        )

    def test_an_empty_point_list_is_rejected(self):
        with self.assertRaises(ValueError):
            scaling_svg([])

    def test_a_wrong_point_type_is_rejected(self):
        with self.assertRaises(TypeError):
            scaling_svg([(1, 2)])

    def test_the_figure_is_written_and_reparseable(self):
        with tempfile.TemporaryDirectory() as directory:
            path = write_scaling_figure(rows(), Path(directory) / "a.svg")
            parsed = ElementTree.parse(path).getroot()

        self.assertEqual(
            len(list(parsed.iter(f"{SVG}polyline"))),
            3,
        )


def _is_number(text: str) -> bool:
    try:
        float(text)
    except ValueError:
        return False

    return True


class TestPointValidation(unittest.TestCase):

    def test_rejections(self):
        with self.assertRaises(ValueError):
            ScaledPoint("", 1.0, 1.0)

        with self.assertRaises(ValueError):
            ScaledPoint("exact", 0.0, 1.0)

        with self.assertRaises(ValueError):
            ScaledPoint("exact", 1.0, -1.0)

        with self.assertRaises(ValueError):
            ScaledPoint("exact", 1.0, 1.0, peak_bytes=-1)


if __name__ == "__main__":
    unittest.main()

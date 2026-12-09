"""Draw the measured scaling curves as vector SVG.

The scaling CSV records seconds and peak memory against a parameter (the
coordinate count, the horizon or the trial count) for each sweep. On a
linear axis every point but the last collapses into the origin, which is
why the report shows a table and no figure. This module draws the same
numbers on log-log axes, one line per sweep, with decade ticks so a reader
can see whether a curve is flat, linear or exponential.

Input is the stored rows, or the repeated-measurement median when it is
present. Nothing is interpolated: a line joins measured points only.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Mapping, Sequence
from xml.sax.saxutils import escape

from rbco.figures.svg import (
    GRID,
    INK,
    PADDING,
    PAPER,
    _document,
    _number,
    write_svg,
)


@dataclass(frozen=True, slots=True)
class ScaledPoint:
    """One measured point: a parameter value and the seconds it took."""

    sweep: str
    parameter: float
    seconds: float
    peak_bytes: int = 0

    def __post_init__(self) -> None:
        if not isinstance(self.sweep, str) or not self.sweep:
            raise ValueError("sweep must be a nonempty string.")

        if not math.isfinite(self.parameter) or self.parameter <= 0:
            raise ValueError("parameter must be finite and positive.")

        if not math.isfinite(self.seconds) or self.seconds <= 0:
            raise ValueError("seconds must be finite and positive.")

        if type(self.peak_bytes) is not int or self.peak_bytes < 0:
            raise ValueError("peak_bytes must be a nonnegative integer.")


def scaling_points(
    rows: Iterable[Mapping[str, str]],
) -> tuple[ScaledPoint, ...]:
    """Read stored rows into points, one per (sweep, parameter).

    A repeated-measurement row carries ``seconds_median``; a single-run row
    carries ``seconds``. The median is preferred when both are present,
    because it is the value the variance report quotes.
    """

    points: list[ScaledPoint] = []
    seen: set[tuple[str, float]] = set()

    for index, row in enumerate(rows, start=1):
        sweep = row.get("sweep", "")

        if not sweep:
            raise ValueError(f"Row {index} has no sweep name.")

        text = row.get("seconds_median") or row.get("seconds")

        if text is None:
            raise ValueError(f"Row {index} has no seconds column.")

        try:
            parameter = float(row.get("parameter", ""))
            seconds = float(text)
            peak = int(float(row.get("peak_bytes") or 0))
        except (TypeError, ValueError) as error:
            raise ValueError(
                f"Row {index} has a value that is not a number."
            ) from error

        point = ScaledPoint(sweep, parameter, seconds, peak)
        key = (point.sweep, point.parameter)

        if key in seen:
            raise ValueError(
                f"Duplicate point for sweep {point.sweep!r} "
                f"at parameter {point.parameter!r}."
            )

        seen.add(key)
        points.append(point)

    if not points:
        raise ValueError("At least one point is required.")

    return tuple(points)


def _decades(low: float, high: float) -> list[int]:
    """Integer powers of ten that cover a positive range."""

    first = math.floor(math.log10(low))
    last = math.ceil(math.log10(high))

    if first == last:
        last = first + 1

    return list(range(first, last + 1))


def _tick_label(exponent: int) -> str:
    """Label a decade without decimal expansion, e.g. ``1e-3``."""

    return "1" if exponent == 0 else f"1e{exponent}"


def scaling_svg(
    points: Sequence[ScaledPoint],
    *,
    title: str = "Measured cost against the sweep parameter",
    width: int = 560,
    height: int = 360,
) -> str:
    """Draw one polyline per sweep on log-log axes."""

    if not points:
        raise ValueError("points must not be empty.")

    if not all(isinstance(point, ScaledPoint) for point in points):
        raise TypeError("Every point must be a ScaledPoint.")

    sweeps = sorted({point.sweep for point in points})
    parameters = [point.parameter for point in points]
    seconds = [point.seconds for point in points]

    x_exponents = _decades(min(parameters), max(parameters))
    y_exponents = _decades(min(seconds), max(seconds))
    x_low = 10.0 ** x_exponents[0]
    x_high = 10.0 ** x_exponents[-1]
    y_low = 10.0 ** y_exponents[0]
    y_high = 10.0 ** y_exponents[-1]

    plot_left = PADDING + 52
    plot_right = width - PADDING - 24
    plot_top = PADDING + 32
    plot_bottom = height - PADDING - 28

    def x(value: float) -> float:
        fraction = math.log10(value / x_low) / math.log10(x_high / x_low)
        return plot_left + (plot_right - plot_left) * fraction

    def y(value: float) -> float:
        fraction = math.log10(value / y_low) / math.log10(y_high / y_low)
        return plot_bottom - (plot_bottom - plot_top) * fraction

    body = [
        (
            f'<text x="{PADDING}" y="{PADDING}" font-family="serif" '
            f'font-size="14" fill="{INK}">{escape(title)}</text>'
        ),
        (
            f'<line x1="{plot_left}" y1="{plot_top}" x2="{plot_left}" '
            f'y2="{plot_bottom}" stroke="{INK}" stroke-width="0.8"/>'
        ),
        (
            f'<line x1="{plot_left}" y1="{plot_bottom}" x2="{plot_right}" '
            f'y2="{plot_bottom}" stroke="{INK}" stroke-width="0.8"/>'
        ),
    ]

    for exponent in y_exponents:
        value = 10.0 ** exponent
        position = y(value)
        body.append(
            f'<line x1="{plot_left}" y1="{_number(position)}" '
            f'x2="{plot_right}" y2="{_number(position)}" '
            f'stroke="{GRID}" stroke-width="0.5"/>'
        )
        body.append(
            f'<text x="{plot_left - 6}" y="{_number(position + 3)}" '
            'font-family="serif" font-size="9" text-anchor="end" '
            f'fill="{INK}">{_tick_label(exponent)}</text>'
        )

    for exponent in x_exponents:
        value = 10.0 ** exponent
        position = x(value)
        body.append(
            f'<line x1="{_number(position)}" y1="{plot_top}" '
            f'x2="{_number(position)}" y2="{plot_bottom}" '
            f'stroke="{GRID}" stroke-width="0.5"/>'
        )
        body.append(
            f'<text x="{_number(position)}" y="{plot_bottom + 14}" '
            'font-family="serif" font-size="9" text-anchor="middle" '
            f'fill="{INK}">{_tick_label(exponent)}</text>'
        )

    defs = []
    legend = []

    for index, sweep in enumerate(sweeps):
        group = sorted(
            (point for point in points if point.sweep == sweep),
            key=lambda point: point.parameter,
        )
        pattern_id = f"line-{index}"
        dash = "" if index == 0 else f' stroke-dasharray="{"5 3" if index == 1 else "2 2"}"'
        defs.append(
            f'<pattern id="{pattern_id}" width="4" height="4" '
            'patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
            f'<rect width="4" height="4" fill="{PAPER}"/>'
            f'<line x1="0" y1="0" x2="0" y2="4" stroke="{INK}" '
            f'stroke-width="{1 + index}"/></pattern>'
        )
        path = " ".join(
            f"{_number(x(point.parameter))},{_number(y(point.seconds))}"
            for point in group
        )
        body.append(
            f'<polyline points="{path}" fill="none" stroke="{INK}" '
            f'stroke-width="{1.4 - 0.2 * min(index, 2)}"{dash}/>'
        )

        for point in group:
            body.append(
                f'<circle cx="{_number(x(point.parameter))}" '
                f'cy="{_number(y(point.seconds))}" r="2.6" '
                f'fill="url(#{pattern_id})" stroke="{INK}" '
                'stroke-width="0.8"/>'
            )

        legend.append(
            f'<rect x="{PADDING}" y="{plot_top + 10 * index}" '
            f'width="14" height="8" fill="url(#{pattern_id})" '
            f'stroke="{INK}" stroke-width="0.6"/>'
        )
        legend.append(
            f'<text x="{PADDING + 20}" y="{plot_top + 8 + 10 * index}" '
            'font-family="serif" font-size="9" '
            f'fill="{INK}">{escape(sweep)}</text>'
        )

    body.extend(legend)
    body.append(
        f'<text x="{plot_left}" y="{height - 6}" font-family="serif" '
        f'font-size="9" fill="{INK}">parameter (log axis)</text>'
    )
    body.append(
        f'<text x="{plot_left}" y="{plot_top - 10}" font-family="serif" '
        f'font-size="9" fill="{INK}">seconds (log axis)</text>'
    )

    return _document(
        width,
        height,
        title,
        "".join(defs),
        body,
    )


def write_scaling_figure(
    rows: Iterable[Mapping[str, str]],
    path: str | Path,
    **options: object,
) -> Path:
    """Read rows and write the scaling figure in one step."""

    return write_svg(path, scaling_svg(scaling_points(rows), **options))

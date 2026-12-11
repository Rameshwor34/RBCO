"""Vector figures written directly as SVG, from stored results only.

The repository has no plotting dependency, and a paper figure needs to be
vector, deterministic, and readable in black and white. SVG is a text
format, so this module builds figures by writing elements and never needs a
renderer; a test can parse the output as XML.

Black-and-white safety is handled by hatching: each bar gets its own
``<pattern>`` of diagonal lines, so two bars remain distinguishable when
the figure is printed without colour. Values are printed as text next to
each bar, so the figure can be read without measuring a length.

Nothing here invents data. The functions take the summaries that the
statistics layer produced from stored rows, and the budget curve takes the
certified bounds that the search produced for each budget.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Iterable, Mapping, Sequence
from xml.sax.saxutils import escape

PADDING = 24
LABEL_GAP = 8
INK = "#111111"
PAPER = "#ffffff"
GRID = "#bbbbbb"


def _number(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".")


def _document(
    width: int,
    height: int,
    title: str,
    defs: str,
    body: Sequence[str],
    description: str | None = None,
) -> str:
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
            f'height="{height}" viewBox="0 0 {width} {height}" '
            'role="img">'
        ),
        f"<title>{escape(title)}</title>",
        f"<rect width=\"{width}\" height=\"{height}\" fill=\"{PAPER}\"/>",
    ]

    if description:
        lines.insert(3, f"<desc>{escape(description)}</desc>")

    if defs:
        lines.append(f"<defs>{defs}</defs>")

    lines.extend(body)
    lines.append("</svg>")
    return "\n".join(lines) + "\n"


def _hatch(index: int) -> tuple[str, str]:
    """Return a pattern identifier and its ``<pattern>`` element."""

    pattern_id = f"hatch-{index}"
    step = 6 + (index % 3) * 3

    element = (
        f'<pattern id="{pattern_id}" width="{step}" height="{step}" '
        'patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
        f'<rect width="{step}" height="{step}" fill="{PAPER}"/>'
        f'<line x1="0" y1="0" x2="0" y2="{step}" '
        f'stroke="{INK}" stroke-width="{1 + index % 3}"/>'
        "</pattern>"
    )

    return pattern_id, element


def write_svg(path: str | Path, text: str) -> Path:
    """Write one SVG document and return its path."""

    if not isinstance(text, str) or "<svg" not in text:
        raise ValueError("text must be an SVG document.")

    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(text, encoding="utf-8")
    return destination


@dataclass(frozen=True, slots=True)
class Bar:
    """One labelled bar with an interval in the same unit as the value."""

    label: str
    mean: float
    lower: float | None
    upper: float | None

    def __post_init__(self) -> None:
        if not self.label:
            raise ValueError("label must not be empty.")

        if (self.lower is None) != (self.upper is None):
            raise ValueError("lower and upper must both be present or both be absent.")

        if (
            self.lower is not None
            and self.upper is not None
            and not self.lower <= self.mean <= self.upper
        ):
            raise ValueError(
                f"Interval for {self.label!r} does not contain its mean."
            )

        if self.mean < 0 or (self.lower is not None and self.lower < 0):
            raise ValueError("Values must be non-negative.")


def bars_from_summaries(
    summaries: Iterable[Mapping[str, object]],
) -> tuple[Bar, ...]:
    """Convert statistics rows into figure bars."""

    bars = []

    for row in summaries:
        bars.append(
            Bar(
                label=str(row["method"]),
                mean=float(row["mean"]),
                lower=None if row["lower"] is None else float(row["lower"]),
                upper=None if row["upper"] is None else float(row["upper"]),
            )
        )

    if not bars:
        raise ValueError("At least one summary row is required.")

    return tuple(bars)


def baseline_comparison_svg(
    bars: Sequence[Bar],
    *,
    title: str = "Certified worst-case risk by method",
    description: str | None = None,
    width: int = 560,
    bar_height: int = 22,
    gap: int = 14,
) -> str:
    """Draw one horizontal bar per method, with its certified interval."""

    if not bars:
        raise ValueError("bars must not be empty.")

    if not all(isinstance(bar, Bar) for bar in bars):
        raise TypeError("Every bar must be a Bar.")

    if width < 240 or bar_height < 8 or gap < 2:
        raise ValueError("The canvas is too small for a legible figure.")

    label_width = max(90, max(len(bar.label) for bar in bars) * 7 + LABEL_GAP)
    plot_left = PADDING + label_width
    plot_width = width - plot_left - PADDING - 70
    top = PADDING + 28
    height = top + len(bars) * (bar_height + gap) + PADDING

    scale = 1.0
    largest = max(
        bar.upper if bar.upper is not None else bar.mean
        for bar in bars
    )

    if largest > 0:
        scale = plot_width / largest

    def x(value: float) -> float:
        return plot_left + value * scale

    body = [
        (
            f'<text x="{PADDING}" y="{PADDING}" font-family="serif" '
            f'font-size="14" fill="{INK}">{escape(title)}</text>'
        )
    ]

    for tick_index in range(5):
        value = largest * tick_index / 4 if largest > 0 else 0.0
        body.append(
            f'<line x1="{_number(x(value))}" y1="{top - 8}" '
            f'x2="{_number(x(value))}" y2="{height - PADDING}" '
            f'stroke="{GRID}" stroke-width="0.5"/>'
        )
        body.append(
            f'<text x="{_number(x(value))}" y="{height - 8}" '
            'font-family="serif" font-size="9" text-anchor="middle" '
            f'fill="{INK}">{_number(value)}</text>'
        )

    defs = []

    for index, bar in enumerate(bars):
        pattern_id, pattern = _hatch(index)
        defs.append(pattern)

        y = top + index * (bar_height + gap)

        body.append(
            f'<rect x="{plot_left}" y="{y}" '
            f'width="{_number(max(0.0, bar.mean * scale))}" '
            f'height="{bar_height}" fill="url(#{pattern_id})" '
            f'stroke="{INK}" stroke-width="0.8"/>'
        )
        if bar.lower is not None and bar.upper is not None:
            body.append(
                f'<line x1="{_number(x(bar.lower))}" y1="{y + bar_height / 2}" '
                f'x2="{_number(x(bar.upper))}" y2="{y + bar_height / 2}" '
                f'stroke="{INK}" stroke-width="0.8"/>'
            )
            for value in (bar.lower, bar.upper):
                body.append(
                    f'<line x1="{_number(x(value))}" '
                    f'y1="{y + bar_height / 2 - 3}" '
                    f'x2="{_number(x(value))}" '
                    f'y2="{y + bar_height / 2 + 3}" '
                    f'stroke="{INK}" stroke-width="0.8"/>'
                )

        body.append(
            f'<text x="{PADDING}" y="{y + bar_height - 6}" '
            'font-family="serif" font-size="10" '
            f'fill="{INK}">{escape(bar.label)}</text>'
        )
        interval_label = (
            f"[{bar.lower:.4f}, {bar.upper:.4f}]"
            if bar.lower is not None and bar.upper is not None
            else "[CI unavailable]"
        )
        end_value = bar.upper if bar.upper is not None else bar.mean
        body.append(
            f'<text x="{_number(x(end_value) + 20)}" '
            f'y="{y + bar_height - 6}" font-family="serif" font-size="9" '
            f'fill="{INK}">'
            f"{bar.mean:.4f} {escape(interval_label)}</text>"
        )

    return _document(
        width,
        height,
        title,
        "".join(defs),
        body,
        description,
    )


@dataclass(frozen=True, slots=True)
class BudgetPoint:
    """One measured point of the certified bound against the budget."""

    gamma_u: Fraction
    lower_bound: Fraction
    upper_bound: Fraction

    def __post_init__(self) -> None:
        if self.gamma_u < 0:
            raise ValueError("gamma_u must be non-negative.")

        if not 0 <= self.lower_bound <= self.upper_bound <= 1:
            raise ValueError("Bounds must satisfy 0 <= lower <= upper <= 1.")


def risk_budget_svg(
    points: Sequence[BudgetPoint],
    *,
    title: str = "Certified risk bound against the deviation budget",
    width: int = 560,
    height: int = 320,
) -> str:
    """Draw the certified interval per budget as vertical segments.

    Each point contributes a line from its lower bound to its upper bound
    and a mark at the lower bound, so a wide interval is visible as a long
    segment rather than hidden behind a single number.
    """

    if not points:
        raise ValueError("points must not be empty.")

    if not all(isinstance(point, BudgetPoint) for point in points):
        raise TypeError("Every point must be a BudgetPoint.")

    if len({point.gamma_u for point in points}) != len(points):
        raise ValueError("Budget values must be unique.")

    ordered = sorted(points, key=lambda point: point.gamma_u)
    plot_left = PADDING + 46
    plot_right = width - PADDING - 30
    plot_top = PADDING + 28
    plot_bottom = height - PADDING - 24

    max_gamma = max(float(point.gamma_u) for point in ordered)
    max_risk = max(float(point.upper_bound) for point in ordered)
    risk_span = max(max_risk, 0.25)

    def x(gamma: float) -> float:
        if max_gamma == 0:
            return plot_left
        return plot_left + (plot_right - plot_left) * gamma / max_gamma

    def y(risk: float) -> float:
        return plot_bottom - (plot_bottom - plot_top) * risk / risk_span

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

    for step in range(5):
        risk = risk_span * step / 4
        body.append(
            f'<line x1="{plot_left}" y1="{_number(y(risk))}" '
            f'x2="{plot_right}" y2="{_number(y(risk))}" '
            f'stroke="{GRID}" stroke-width="0.5"/>'
        )
        body.append(
            f'<text x="{plot_left - 6}" y="{_number(y(risk) + 3)}" '
            'font-family="serif" font-size="9" text-anchor="end" '
            f'fill="{INK}">{risk:.2f}</text>'
        )

    path = []

    for position, point in enumerate(ordered):
        gamma = float(point.gamma_u)
        body.append(
            f'<line x1="{_number(x(gamma))}" '
            f'y1="{_number(y(float(point.lower_bound)))}" '
            f'x2="{_number(x(gamma))}" '
            f'y2="{_number(y(float(point.upper_bound)))}" '
            f'stroke="{INK}" stroke-width="1.2"/>'
        )
        body.append(
            f'<circle cx="{_number(x(gamma))}" '
            f'cy="{_number(y(float(point.lower_bound)))}" r="2.4" '
            f'fill="{INK}"/>'
        )
        body.append(
            f'<text x="{_number(x(gamma))}" y="{plot_bottom + 14}" '
            'font-family="serif" font-size="9" text-anchor="middle" '
            f'fill="{INK}">{_number(gamma)}</text>'
        )
        path.append(
            f"{_number(x(gamma))},{_number(y(float(point.upper_bound)))}"
        )
        del position

    body.append(
        f'<polyline points="{" ".join(path)}" fill="none" '
        f'stroke="{INK}" stroke-width="0.8" stroke-dasharray="3 2"/>'
    )
    body.append(
        f'<text x="{plot_left}" y="{height - 6}" font-family="serif" '
        f'font-size="9" fill="{INK}">deviation budget gamma</text>'
    )

    return _document(width, height, title, "", body)

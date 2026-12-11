"""LaTeX tables written from stored experiment rows.

A paper table must reproduce from the stored results, so this module takes
the same summary rows the figures take and writes a ``booktabs`` table.
The only interesting work is escaping: LaTeX treats ``_``, ``%``, ``&``,
``#``, ``$``, ``{``, ``}``, ``~`` and ``^`` specially, and a method named
``risk-agnostic`` or a caption with a percent sign must not break the build.

Nothing is rounded to a number that was not stored: every value is printed
from the float that the statistics layer computed, at four decimals.
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, Mapping

_LATEX_ESCAPES = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}


def latex_escape(text: object) -> str:
    """Escape one value for LaTeX text mode."""

    return "".join(
        _LATEX_ESCAPES.get(character, character)
        for character in str(text)
    )


def comparison_table(
    summaries: Iterable[Mapping[str, object]],
    *,
    caption: str | None = None,
    label: str | None = None,
    digits: int = 4,
) -> str:
    """Return a ``booktabs`` table of per-method means and intervals."""

    if isinstance(digits, bool) or not isinstance(digits, int):
        raise TypeError("digits must be an integer.")

    if not 0 <= digits <= 8:
        raise ValueError("digits must be between 0 and 8.")

    rows = list(summaries)

    if not rows:
        raise ValueError("At least one summary row is required.")

    lines = [
        r"\begin{table}[t]",
        r"\centering",
        r"\begin{tabular}{lrrrr}",
        r"\toprule",
        r"Method & Mean & Lower & Upper & Cells \\",
        r"\midrule",
    ]

    for row in rows:
        low = "n/a" if row["lower"] is None else f"{float(row['lower']):.{digits}f}"
        high = "n/a" if row["upper"] is None else f"{float(row['upper']):.{digits}f}"
        lines.append(
            "{} & {:.{digits}f} & {} & {} & {} \\\\".format(
                latex_escape(row["method"]),
                float(row["mean"]),
                low,
                high,
                int(row["cells"]),
                digits=digits,
            )
        )

    lines.extend(
        [
            r"\bottomrule",
            r"\end{tabular}",
        ]
    )

    if caption:
        lines.append(
            r"\caption{" + latex_escape(caption) + "}"
        )

    if label:
        lines.append(r"\label{" + latex_escape(label) + "}")

    lines.append(r"\end{table}")
    return "\n".join(lines) + "\n"


def write_table(path: str | Path, text: str) -> Path:
    """Write one table fragment and return its path."""

    if not isinstance(text, str) or r"\begin{table}" not in text:
        raise ValueError("text must be a LaTeX table environment.")

    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(text, encoding="utf-8")
    return destination

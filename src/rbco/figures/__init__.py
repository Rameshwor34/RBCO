"""Vector figures built from stored results, with no plotting dependency.

The figures are SVG text: deterministic, diffable, and testable by parsing.
Hatching keeps them readable in black and white.
"""

from rbco.figures.tables import (
    comparison_table,
    latex_escape,
    write_table,
)
from rbco.figures.svg import (
    Bar,
    BudgetPoint,
    bars_from_summaries,
    baseline_comparison_svg,
    risk_budget_svg,
    write_svg,
)

__all__ = [
    "Bar",
    "BudgetPoint",
    "bars_from_summaries",
    "baseline_comparison_svg",
    "risk_budget_svg",
    "write_svg",
    "comparison_table",
    "latex_escape",
    "write_table",
]

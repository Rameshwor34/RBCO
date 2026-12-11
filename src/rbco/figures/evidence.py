"""Figure and table drivers that run the model, not a spreadsheet.

Two producers turn live computation and stored rows into paper assets:

- :func:`budget_curve` rebuilds the polynomial with a different global
  budget at each requested value, certifies the worst case, and returns the
  points a budget figure draws. The curve is therefore as real as any other
  certificate, and each point carries the exact bound the search proved.
- :func:`write_run_assets` reads one stored run, summarises its methods and
  writes the baseline figure and the LaTeX table from those summaries.

The second function deliberately refuses to invent a run: a missing results
file is an error, not an empty figure.
"""

from __future__ import annotations

from fractions import Fraction
from pathlib import Path
from typing import Iterable, Mapping

from rbco.experiments.runner import read_results
from rbco.experiments.statistics import summarize_methods
from rbco.figures.svg import (
    BudgetPoint,
    bars_from_summaries,
    baseline_comparison_svg,
    risk_budget_svg,
    write_svg,
)
from rbco.figures.tables import comparison_table, write_table
from rbco.risk.robust_objective import build_robust_risk_polynomial
from rbco.risk.robust_optimizer import maximize_robust_risk
from rbco.scenarios.generators import Scenario
from rbco.uncertainty.types import BudgetedProbabilityUncertaintySet


def budget_curve(
    scenario: Scenario,
    budgets: Iterable[Fraction],
    *,
    tolerance: Fraction = Fraction(1, 64),
    max_nodes: int = 4_096,
) -> tuple[BudgetPoint, ...]:
    """Certify the worst case at each budget, keeping every bound exact.

    The budget changes the uncertainty set, so the polynomial is rebuilt for
    each point; the nominal and upper probabilities are unchanged. A budget
    outside ``0..N`` is rejected by the uncertainty-set constructor.
    """

    if not isinstance(scenario, Scenario):
        raise TypeError("scenario must be a Scenario.")

    requested = list(budgets)

    if not requested:
        raise ValueError("budgets must contain at least one value.")

    if len(set(requested)) != len(requested):
        raise ValueError("budgets must be unique.")

    nominal = dict(scenario.uncertainty.nominal_probabilities)
    upper = dict(scenario.uncertainty.upper_probabilities)
    points = []

    for budget in requested:
        if not isinstance(budget, Fraction):
            raise TypeError("Every budget must be a Fraction.")

        uncertainty = BudgetedProbabilityUncertaintySet(
            nominal,
            upper,
            budget,
        )
        polynomial = build_robust_risk_polynomial(
            scenario.graph,
            scenario.schedule,
            scenario.protected_node_ids,
            uncertainty,
            scenario.initial_compromised_node_ids,
        )
        certificate = maximize_robust_risk(
            polynomial,
            tolerance,
            max_nodes=max_nodes,
        )
        points.append(
            BudgetPoint(
                gamma_u=budget,
                lower_bound=certificate.lower_bound,
                upper_bound=certificate.upper_bound,
            )
        )

    return tuple(points)


def write_run_assets(
    results_path: str | Path,
    output_directory: str | Path,
    *,
    caption: str | None = None,
    confidence: float = 0.95,
    bootstrap_resamples: int = 2000,
    bootstrap_seed: int = 0,
) -> Mapping[str, Path]:
    """Write assets with reproducible, nominal percentile-bootstrap intervals."""

    source = Path(results_path)

    if not source.is_file():
        raise FileNotFoundError(
            f"No stored results at {source}; run an experiment first."
        )

    rows = read_results(source)
    summaries = summarize_methods(
        rows,
        "upper_bound",
        confidence,
        interval_method="percentile_bootstrap",
        resamples=bootstrap_resamples,
        seed=bootstrap_seed,
    )
    directory = Path(output_directory)

    figure = write_svg(
        directory / "baseline-comparison.svg",
        baseline_comparison_svg(
            bars_from_summaries(summaries),
            title=(
                f"Certified upper risk; nominal {confidence:.0%} "
                "percentile-bootstrap intervals"
            ),
            description=(
                f"Mean certified upper risk; pooled across stored cells. "
                f"Nominal {confidence:.0%} percentile bootstrap, "
                f"{bootstrap_resamples} resamples, seed {bootstrap_seed}. "
                "Pooled multi-stratum intervals are descriptive and are not "
                "finite-sample coverage guarantees."
            ),
        ),
    )
    table = write_table(
        directory / "baseline-comparison.tex",
        comparison_table(
            summaries,
            caption=(caption.rstrip(" .") + "; " if caption else "") + (
                f"Mean certified upper risk; nominal {confidence:.0%} "
                f"percentile-bootstrap intervals, {bootstrap_resamples} "
                f"resamples, seed {bootstrap_seed}; pooled across stored "
                "cells; not finite-sample coverage guarantees."
            ),
            label="tab:baseline-comparison",
        ),
    )

    return {"figure": figure, "table": table}


def write_budget_figure(
    points: Iterable[BudgetPoint],
    path: str | Path,
) -> Path:
    """Write the budget curve for already-certified points."""

    return write_svg(path, risk_budget_svg(tuple(points)))


def scenario_budget_figure(
    scenario: Scenario,
    budgets: Iterable[Fraction],
    path: str | Path,
    *,
    tolerance: Fraction = Fraction(1, 64),
) -> Path:
    """Compute a budget curve from the model, then write it as one figure."""

    return write_budget_figure(
        budget_curve(scenario, budgets, tolerance=tolerance),
        path,
    )

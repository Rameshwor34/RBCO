"""One command that rebuilds every stored asset from stored results.

The rule is simple: a figure or table is built only from a result file that
exists, and a missing file stops the run with a clear message. Nothing is
defaulted, substituted, or left blank, because a blank figure in a paper is
worse than a failed build.

What is rebuilt:

- the baseline figure and the LaTeX table for the first stored run;
- the budget curve for the reference chain scenario, computed live;
- a row count for the stored scaling CSV, which the scaling script writes.

The assets go to a directory outside git by default. The command prints one
line per written file, so a reader can see exactly what was produced.
"""

from __future__ import annotations

import csv
from fractions import Fraction
from pathlib import Path
from typing import Any, Mapping

from rbco.experiments.runner import MANIFEST_NAME, RESULTS_NAME
from rbco.figures.evidence import (
    scenario_budget_figure,
    write_run_assets,
)
from rbco.scenarios import chain_scenario

DEFAULT_RESULTS_ROOT = Path("experiments/results")
DEFAULT_ASSETS_ROOT = Path("reports/assets")
DEFAULT_SCALING_CSV = Path("experiments/results/scaling/scaling.csv")
BUDGETS = tuple(Fraction(value) for value in (0, 1, 2, 3, 4))


def find_run(results_root: str | Path) -> Path:
    """Return the first run directory that holds a manifest and results."""

    root = Path(results_root)

    if not root.is_dir():
        raise FileNotFoundError(
            f"No results root at {root}; run scripts/run_experiments.py first."
        )

    for directory in sorted(root.iterdir()):
        if (
            directory.is_dir()
            and (directory / MANIFEST_NAME).is_file()
            and (directory / RESULTS_NAME).is_file()
        ):
            return directory

    raise FileNotFoundError(
        f"No stored run under {root}; run scripts/run_experiments.py first."
    )


def build_assets(
    results_root: str | Path,
    assets_root: str | Path,
    scaling_csv: str | Path = DEFAULT_SCALING_CSV,
) -> Mapping[str, Any]:
    """Rebuild every asset and return what was written."""

    run = find_run(results_root)
    scaling_path = Path(scaling_csv)

    if not scaling_path.is_file():
        raise FileNotFoundError(
            f"No scaling results at {scaling_path}; run "
            "scripts/scaling_benchmark.py first."
        )

    with scaling_path.open("r", encoding="utf-8", newline="") as handle:
        scaling_rows = [
            row
            for row in csv.DictReader(
                (line for line in handle if not line.startswith("#"))
            )
        ]

    if not scaling_rows:
        raise ValueError(f"The scaling file at {scaling_path} has no rows.")

    output = Path(assets_root)
    assets = write_run_assets(run / RESULTS_NAME, output)
    budget_figure = scenario_budget_figure(
        chain_scenario(length=4, seed=0),
        BUDGETS,
        output / "budget-curve.svg",
    )

    written = (
        assets["figure"],
        assets["table"],
        budget_figure,
    )

    for path in written:
        if not path.is_file():
            raise RuntimeError(f"Expected asset was not written: {path}.")

    return {
        "run": run.name,
        "assets": [str(path) for path in written],
        "scaling_rows": len(scaling_rows),
    }

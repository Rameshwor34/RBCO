"""Write a Markdown report for one stored run.

The LaTeX table and the SVG figures are for the paper. A run also needs a
short human-readable record that says what was run, against which commit,
on how many cells, with what means and with which certificate statuses.
This module writes that record from the stored manifest and results only.

The report is Markdown because it reads in a terminal, in an editor and on
the repository host. A pipe in a method name is escaped, so a table stays a
table. Nothing is recomputed beyond the summary that the statistics layer
already provides.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Mapping

from rbco.experiments.runner import MANIFEST_NAME
from rbco.experiments.statistics import (
    paired_comparison,
    paired_nonparametric_tests,
    summarize_methods,
)
from rbco.experiments.runner import read_results

DEFAULT_TREATMENT = "robust-certified"
DEFAULT_CONTROL = "static"


def _escape(text: str) -> str:
    """Make a value safe inside a Markdown table cell."""

    return text.replace("|", "\\|").replace("\n", " ")


def _manifest(directory: Path) -> dict[str, object]:
    path = directory / MANIFEST_NAME

    if not path.is_file():
        raise FileNotFoundError(
            f"No manifest at {path}; a report needs the run record."
        )

    return json.loads(path.read_text(encoding="utf-8"))


def _status_tally(
    rows: tuple[Mapping[str, str], ...],
    method: str,
) -> str:
    counts: dict[str, int] = {}

    for row in rows:
        if row["method"] != method:
            continue

        counts[row["status"]] = counts.get(row["status"], 0) + 1

    return ", ".join(
        f"{name} {count}" for name, count in sorted(counts.items())
    )


def run_report_markdown(
    results_path: str | Path,
    *,
    treatment: str = DEFAULT_TREATMENT,
    control: str = DEFAULT_CONTROL,
    confidence: float = 0.95,
    bootstrap_resamples: int = 2000,
    bootstrap_seed: int = 0,
) -> str:
    """Return a Markdown report for the run that holds this results file."""

    path = Path(results_path)
    rows = read_results(path)
    manifest = _manifest(path.parent)
    config = manifest.get("config", {})

    methods = summarize_methods(
        rows,
        "upper_bound",
        confidence,
        interval_method="percentile_bootstrap",
        resamples=bootstrap_resamples,
        seed=bootstrap_seed,
    )
    fingerprints = {row["cell_fingerprint"] for row in rows}
    lines = [
        f"# Run report: {_escape(path.parent.name)}",
        "",
        (
            f"- Cells: {len(fingerprints)} "
            f"(declared {manifest.get('cell_count', 'unknown')})"
        ),
        f"- Rows: {len(rows)}",
        f"- Commit: {_escape(str(manifest.get('commit', 'unknown')))}",
        f"- Created: {_escape(str(manifest.get('created_at', 'unknown')))}",
        (
            f"- Interval: nominal {confidence:.0%} percentile bootstrap; "
            f"{bootstrap_resamples} resamples; base seed {bootstrap_seed}"
        ),
        "- Interval scope: pooled stored cells; not a finite-sample coverage guarantee. "
        "Runs spanning multiple topology/parameter strata are descriptive when pooled.",
        (
            f"- Families: {_escape(', '.join(config.get('families', [])))}"
            if isinstance(config, Mapping)
            else "- Families: unknown"
        ),
        (
            f"- Seeds: {_escape(', '.join(str(seed) for seed in config.get('seeds', [])))}"
            if isinstance(config, Mapping)
            else "- Seeds: unknown"
        ),
        "",
        "## Methods",
        "",
        "| Method | Cells | Mean upper bound | Lower | Upper | Statuses |",
        "|---|---:|---:|---:|---:|---|",
    ]

    for summary in methods:
        method = str(summary["method"])
        low = (
            "n/a"
            if summary["lower"] is None
            else f"{float(summary['lower']):.6f}"
        )
        high = (
            "n/a"
            if summary["upper"] is None
            else f"{float(summary['upper']):.6f}"
        )
        lines.append(
            "| {name} | {cells} | {mean:.6f} | {low} | {high} | {status} |".format(
                name=_escape(method),
                cells=summary["cells"],
                mean=float(summary["mean"]),
                low=low,
                high=high,
                status=_escape(_status_tally(rows, method)),
            )
        )

    try:
        paired = paired_comparison(
            rows,
            treatment,
            control,
            "upper_bound",
            confidence,
            interval_method="percentile_bootstrap",
            resamples=bootstrap_resamples,
            seed=bootstrap_seed,
        )
    except ValueError:
        lines.extend(
            [
                "",
                f"No paired comparison: the run does not hold both "
                f"{_escape(treatment)} and {_escape(control)} for one cell.",
            ]
        )
    else:
        paired_interval = (
            f"[{paired.lower:.6f}, {paired.upper:.6f}]"
            if paired.lower is not None and paired.upper is not None
            else "unavailable (fewer than two pairs)"
        )
        lines.extend(
            [
                "",
                "## Paired comparison",
                "",
                (
                    f"{_escape(treatment)} against {_escape(control)} on "
                    f"upper bound over {paired.cells} cells: mean difference "
                    f"{paired.mean_difference:.6f} {paired_interval}, "
                    f"d_z {paired.effect_size:.3f}, "
                    f"better {paired.treatment_better}, "
                    f"worse {paired.treatment_worse}, "
                    f"tied {paired.tied}."
                ),
            ]
        )

    nonparametric_tests = paired_nonparametric_tests(rows, "upper_bound")
    lines.extend(
        [
            "",
            "## Paired nonparametric comparisons",
            "",
            (
                "Tie-corrected Wilcoxon signed-rank tests use the normal "
                "approximation; zero differences are discarded. Holm "
                "adjustment is applied across available method pairs for "
                "upper_bound. Values are asymptotic p-value estimates, not "
                "exact results or finite-sample error guarantees. Positive "
                "rank-biserial values favor Method A."
            ),
            "",
            "| Method A | Method B | Paired cells | Nonzero pairs | p (approx.) | Holm adjusted | Rank-biserial | Status |",
            "|---|---|---:|---:|---:|---:|---:|---|",
        ]
    )
    if nonparametric_tests:
        for result in nonparametric_tests:
            lines.append(
                "| {a} | {b} | {cells} | {nonzero} | {p:.6g} | {holm:.6g} | {effect:.4f} | {status} |".format(
                    a=_escape(result.method_a),
                    b=_escape(result.method_b),
                    cells=result.paired_cells,
                    nonzero=result.nonzero_pairs,
                    p=result.p_value,
                    holm=result.holm_adjusted_p_value,
                    effect=result.rank_biserial,
                    status=_escape(result.status),
                )
            )
    else:
        lines.append("| — | — | 0 | 0 | n/a | n/a | n/a | no paired methods |")

    lines.extend(["", f"Source: `{_escape(str(path.as_posix()))}`", ""])
    return "\n".join(lines)


def write_run_report(
    results_path: str | Path,
    destination: str | Path,
    **options: object,
) -> Path:
    """Write the Markdown report and return its path."""

    text = run_report_markdown(results_path, **options)
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path
